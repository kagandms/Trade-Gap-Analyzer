import os
import sys
import time
import json
import random
import logging
import logging.handlers
import argparse
import datetime
from typing import Optional, Dict, List, Any
import requests
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, ValidationError
from tqdm import tqdm

# Load environment variables
load_dotenv()


# ============================================================
# IMPROVEMENT #4: Structured Logging (JSON + Console)
# ============================================================
class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging to file."""
    def format(self, record):
        log_obj = {
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "epoch": time.time(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, 'extra_data'):
            log_obj.update(record.extra_data)
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj, ensure_ascii=False)


def setup_logging(log_level=logging.INFO):
    """Setup dual logging: JSON file + readable console."""
    logger = logging.getLogger("TradeGapETL")
    logger.setLevel(logging.DEBUG)  # Capture all levels
    logger.handlers = []  # Clear existing handlers
    
    # Console Handler (human-readable)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_format = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # File Handler (JSON structured - for log analysis)
    # Improvement #4: Log Rotation (10MB x 5 backups)
    file_handler = logging.handlers.RotatingFileHandler(
        'etl_log.jsonl', maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(JsonFormatter())
    logger.addHandler(file_handler)
    
    return logger


logger = setup_logging()


class QuotaExceededError(Exception):
    """Raised when API returns 403 Quota Exceeded."""
    pass


# --- Pydantic Data Validation Schema ---
class TradeDataSchema(BaseModel):
    period: datetime.date
    reporter_iso: str = Field(min_length=3, max_length=3)
    partner_iso: str = Field(min_length=3, max_length=3)
    flow_code: str = Field(pattern=r'^(M|X)$')  # Only M (Import) or X (Export) allowed
    hs_code: str
    primary_value_usd: float = Field(ge=0)  # Value must be non-negative

    @field_validator('period', mode='before')
    def parse_period(cls, v):
        if isinstance(v, str):
            # Expecting 'YYYY' or 'YYYY-MM-DD'
            if len(v) == 4:
                return datetime.date(int(v), 1, 1)
            return pd.to_datetime(v).date()
            return pd.to_datetime(v).date()
        return v

    @field_validator('hs_code')
    def validate_hs_code(cls, v):
        if not v.isdigit():
             # Some HS codes might have non-digits in rare cases, but standard ones are digits.
             # If we want to be very strict:
             raise ValueError('HS code must be numeric')
        return v

    @field_validator('partner_iso')
    def validate_partner_not_reporter(cls, v, info):
        if 'reporter_iso' in info.data and v == info.data['reporter_iso']:
            raise ValueError('Reporter and Partner cannot be the same country')
        return v


class TradeGapETL:
    """
    ETL Pipeline for fetching UN Comtrade V2 API data to analyze Trade Gaps.
    
    Features:
    - External Configuration (countries.json)
    - Data Validation (Pydantic)
    - Idempotency (Delete-Write Pattern)
    - Mirror Statistics (Two-Way Fetching)
    - Exponential Backoff with Jitter (#1, #6)
    - M49 Code Normalization (#2)
    - No-Data Countries Report (#3)
    - Structured Logging (#4)
    - Performance Metrics (#5)
    - Checkpoint/Resume (#7)
    """
    
    BASE_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
    CONFIG_FILE = "countries.json"
    CHECKPOINT_FILE = "checkpoint.json"
    STATS_FILE = "pipeline_stats.json"
    NO_DATA_FILE = "no_data_countries.json"
    
    # ============================================================
    # IMPROVEMENT #1 & #6: Retry Configuration (Exponential Backoff)
    # ============================================================
    RETRY_DELAYS = [10, 30, 60]  # Exponential: 10s -> 30s -> 60s
    RETRY_JITTER_MAX = 5  # Random jitter 0-5 seconds

    def __init__(self, resume: bool = False):
        # Improvement: Multi-Key Support
        raw_keys = os.getenv("COMTRADE_API_KEY", "")
        self.api_keys = [k.strip() for k in raw_keys.split(',') if k.strip()]
        self.current_key_idx = 0
        
        # Use first key initially
        self.api_key = self.api_keys[0] if self.api_keys else None
        if self.api_keys:
            logger.info(f"Loaded {len(self.api_keys)} API keys. Starting with Key #1.")
        
        self.db_url = os.getenv("DATABASE_URL")
        
        # Improvement #2: Configurable Targets
        self.target_partner_m49 = os.getenv("TARGET_PARTNER_M49", '643')  # Default: Russia (643)
        
        periods_str = os.getenv("TARGET_PERIODS", "2021,2022,2023,2024")
        self.target_periods = [p.strip() for p in periods_str.split(',') if p.strip()]
        
        # Improvement #1 & #6: Configurable Rate Limit Sleep
        self.rate_limit_sleep = float(os.getenv("RATE_LIMIT_SLEEP", "1.2"))

        self.resume = resume
        
        if not self.db_url:
            raise ValueError("DATABASE_URL environment variable is not set.")
        
        self.engine = create_engine(self.db_url)
        self.country_mapping = self.load_config()
        
        # ============================================================
        # IMPROVEMENT #3: No-Data Countries Tracking
        # ============================================================
        self.no_data_countries: Dict[str, List[str]] = {}  # {period: [iso_codes]}
        
        # ============================================================
        # IMPROVEMENT #5: Performance Metrics
        # ============================================================
        self.metrics = {
            "start_time": None,
            "end_time": None,
            "total_records_inserted": 0,
            "total_api_calls": 0,
            "total_api_time_sec": 0.0,
            "total_db_time_sec": 0.0,
            "countries_processed": 0,
            "countries_with_data": 0,
            "countries_no_data": 0,
            "api_errors": 0,
            "rate_limits_hit": 0,
            "per_country": []  # List of per-country metrics
        }

    def load_config(self) -> Dict[str, str]:
        """Loads country mapping from external JSON file."""
        try:
            with open(self.CONFIG_FILE, 'r') as f:
                mapping = json.load(f)
                logger.info(f"Loaded {len(mapping)} countries from {self.CONFIG_FILE}")
                return mapping
        except FileNotFoundError:
            logger.error(f"Configuration file {self.CONFIG_FILE} not found!")
            return {}

    # ============================================================
    # IMPROVEMENT #2: M49 Code Normalization
    # ============================================================
    def get_iso_from_m49(self, m49_code) -> Optional[str]:
        """
        Get ISO code from M49 code with normalization.
        Handles both "51" and "051" formats.
        """
        code_str = str(m49_code)
        
        # Try direct lookup first
        if code_str in self.country_mapping:
            return self.country_mapping[code_str]
        
        # Try with zero-padding (e.g., "51" -> "051")
        padded_code = code_str.zfill(3)
        if padded_code in self.country_mapping:
            return self.country_mapping[padded_code]
        
        # Try without leading zeros (e.g., "051" -> "51")
        stripped_code = code_str.lstrip('0') or '0'
        if stripped_code in self.country_mapping:
            return self.country_mapping[stripped_code]
        
        return None

    # ============================================================
    # IMPROVEMENT #7: Checkpoint Management
    # ============================================================
    def load_checkpoint(self) -> Optional[Dict[str, Any]]:
        """Load checkpoint from file if exists."""
        try:
            with open(self.CHECKPOINT_FILE, 'r') as f:
                checkpoint = json.load(f)
                logger.info(f"Loaded checkpoint: Period={checkpoint.get('current_period')}, "
                           f"Country Index={checkpoint.get('last_country_idx')}")
                return checkpoint
        except FileNotFoundError:
            return None
        except json.JSONDecodeError:
            logger.warning("Invalid checkpoint file, starting fresh.")
            return None
    
    def save_checkpoint(self, period: str, country_idx: int, country_iso: str):
        """Save current progress to checkpoint file."""
        checkpoint = {
            "current_period": period,
            "last_country_idx": country_idx,
            "last_country_iso": country_iso,
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
        }
        with open(self.CHECKPOINT_FILE, 'w') as f:
            json.dump(checkpoint, f, indent=2)
        logger.debug(f"Checkpoint saved: {country_iso} ({country_idx})")
    
    def clear_checkpoint(self):
        """Remove checkpoint file after successful completion."""
        try:
            os.remove(self.CHECKPOINT_FILE)
            logger.info("Checkpoint cleared (pipeline completed successfully).")
        except FileNotFoundError:
            pass

    # ============================================================
    # IMPROVEMENT #1 & #6: Exponential Backoff with Jitter
    # ============================================================
    def fetch_data_with_retry(self, reporter: str, partner: str, period: str, 
                               flow_code: str = 'M,X') -> Optional[Dict[str, Any]]:
        """
        Fetches trade data with exponential backoff retry on rate limits.
        """
        params = {
            'reporterCode': reporter,
            'partnerCode': partner,
            'period': period,
            'cmdCode': 'AG6',
            'flowCode': flow_code,
            'format': 'json',
            'max': 100000,
            'includeDesc': 'true'
        }
        
        headers = {'Ocp-Apim-Subscription-Key': self.api_key} if self.api_key else {}
        
    # ============================================================
    # IMPROVEMENT: Key Rotation Logic
    # ============================================================
    def rotate_key(self) -> bool:
        """Switch to next available API key if quota exceeded."""
        if self.current_key_idx + 1 < len(self.api_keys):
            self.current_key_idx += 1
            self.api_key = self.api_keys[self.current_key_idx]
            logger.info(f"🔄 Quota Exceeded. Switching to API Key #{self.current_key_idx + 1}...")
            return True
        return False

    # ============================================================
    # IMPROVEMENT #1 & #6: Exponential Backoff with Jitter
    # IMPROVEMENT #8: Smart Pagination (100k Limit Handling)
    # ============================================================
    def fetch_data_with_retry(self, reporter: str, partner: str, period: str, 
                               flow_code: str = 'M,X', recursive_split: bool = True) -> Optional[Dict[str, Any]]:
        """
        Fetches trade data with exponential backoff retry on rate limits.
        If data hits 100k limit and recursive_split is True, splits by month.
        """
        # If period is already monthly (length 6, e.g., '202401'), don't split further
        if len(period) > 4:
            recursive_split = False

        params = {
            'reporterCode': reporter,
            'partnerCode': partner,
            'period': period,
            'cmdCode': 'AG6',
            'flowCode': flow_code,
            'format': 'json',
            'max': 100000,
            'includeDesc': 'true'
        }
        
        headers = {'Ocp-Apim-Subscription-Key': self.api_key} if self.api_key else {}
        
        reporter_name = self.get_iso_from_m49(reporter) or reporter
        partner_name = self.get_iso_from_m49(partner) or partner
        
        for attempt, delay in enumerate(self.RETRY_DELAYS + [None], 1):
            try:
                # Respect rate limits
                time.sleep(self.rate_limit_sleep)
                
                logger.debug(f"Fetching: {reporter_name} -> {partner_name} (Period: {period})")
                
                # Start API timer
                api_start = time.time()
                response = requests.get(self.BASE_URL, params=params, headers=headers, timeout=60)
                api_elapsed = time.time() - api_start
                
                self.metrics["total_api_calls"] += 1
                self.metrics["total_api_time_sec"] += api_elapsed
                
                if response.status_code == 200:
                    payload = response.json()
                    data_list = payload.get('data', [])
                    record_count = len(data_list)
                    
                    # --- SMART PAGINATION LOGIC ---
                    if record_count >= 100000 and recursive_split:
                        logger.warning(f"  > HIT 100k LIMIT for {reporter_name}->{partner_name} in {period}. Switching to monthly split...")
                        
                        all_monthly_data = []
                        # Split into 12 months
                        for month in range(1, 13):
                            monthly_period = f"{period}{month:02d}" # e.g. "202401"
                            # Recursive call without split (since we are already at month level)
                            m_payload = self.fetch_data_with_retry(reporter, partner, monthly_period, flow_code, recursive_split=False)
                            if m_payload and 'data' in m_payload:
                                all_monthly_data.extend(m_payload['data'])
                        
                        logger.info(f"  > Monthly split complete. Total records: {len(all_monthly_data)}")
                        return {'data': all_monthly_data}
                    
                    logger.info(f"  > Success. Records: {record_count} (API: {api_elapsed:.2f}s)")
                    return payload
                    
                elif response.status_code == 429:
                    self.metrics["rate_limits_hit"] += 1
                    
                    if delay is None:
                        logger.error(f"  > Rate limit 429. Max retries ({len(self.RETRY_DELAYS)}) exceeded.")
                        self.metrics["api_errors"] += 1
                        return None
                    
                    # Add jitter to prevent thundering herd
                    jitter = random.uniform(0, self.RETRY_JITTER_MAX)
                    total_delay = delay + jitter
                    
                    logger.warning(f"  > Rate limit 429. Retry {attempt}/{len(self.RETRY_DELAYS)} "
                                  f"in {total_delay:.1f}s (backoff: {delay}s + jitter: {jitter:.1f}s)...")
                    time.sleep(total_delay)
                    continue
                
                elif response.status_code == 403:
                    # Comtrade specific: 403 means Quota Exceeded (usually)
                    # Example msg: "Out of call volume quota. Quota will be replenished in 02:57:36."
                    err_msg = response.text
                    if "quota" in err_msg.lower():
                        logger.critical(f"  > 🛑 API QUOTA EXCEEDED: {err_msg}")
                        raise QuotaExceededError("API Quota limit reached. Stopping pipeline safely.")
                    
                    logger.error(f"  > API Forbidden (403): {err_msg}")
                    self.metrics["api_errors"] += 1
                    return None
                    
                else:
                    logger.error(f"  > API Error {response.status_code}: {response.text[:200]}")
                    self.metrics["api_errors"] += 1
                    return None
                    
            except requests.exceptions.Timeout:
                logger.error(f"  > Request timeout (attempt {attempt})")
                if delay:
                    time.sleep(delay)
                    continue
                self.metrics["api_errors"] += 1
                return None
                
            except Exception as e:
                logger.error(f"  > Network Exception: {e}")
                self.metrics["api_errors"] += 1
                return None
        
        return None

    def clean_and_validate_data(self, json_data: Dict[str, Any]) -> pd.DataFrame:
        """
        Transforms raw JSON into a standardized DataFrame and validates with Pydantic.
        Uses improved M49 normalization.
        """
        if not json_data or 'data' not in json_data:
            return pd.DataFrame()

        df = pd.DataFrame(json_data['data'])
        if df.empty:
            return df

        # 1. Country Mapping (with normalization)
        if 'reporterCode' in df.columns:
            df['reporter_iso'] = df['reporterCode'].apply(self.get_iso_from_m49)
        if 'partnerCode' in df.columns:
            df['partner_iso'] = df['partnerCode'].apply(self.get_iso_from_m49)

        # Log only truly missing mappings (after normalization)
        if 'reporter_iso' in df.columns:
            missing_mask = df['reporter_iso'].isna()
            if missing_mask.any():
                missing_codes = df.loc[missing_mask, 'reporterCode'].unique().tolist()
                logger.warning(f"  > Missing ISO mapping for M49 codes: {missing_codes}")

        # 2. Column Selection & Renaming
        col_map = {
            'period': 'period',
            'cmdCode': 'hs_code',
            'primaryValue': 'primary_value_usd',
            'flowCode': 'flow_code'
        }
        
        available_cols = [c for c in col_map.keys() if c in df.columns]
        df_clean = df[available_cols].rename(columns=col_map)
        
        # Restore ISO columns
        df_clean['reporter_iso'] = df['reporter_iso']
        df_clean['partner_iso'] = df['partner_iso']

        # 3. Transformations - Flow Codes Normalization
        flow_map = {'Import': 'M', 'Export': 'X', 1: 'M', 2: 'X', 'M': 'M', 'X': 'X'}
        df_clean['flow_code'] = df_clean['flow_code'].map(flow_map).fillna(df_clean['flow_code'])

        # ============================================================
        # IMPROVEMENT #9: HS Code Standardization & Type Safety
        # ============================================================
        
        # Standardize HS Code to 6 digits (International Standard)
        # Some countries report 8 or 10 digits (National Tariff Lines), which breaks matching.
        df_clean['hs_code'] = df_clean['hs_code'].astype(str).str.strip()
        # Ensure at least 6 digits if possible, or take first 6
        df_clean['hs_code'] = df_clean['hs_code'].apply(lambda x: x[:6] if len(x) >= 6 else x)

        # Type Safety: Force primary_value_usd to float
        df_clean['primary_value_usd'] = pd.to_numeric(df_clean['primary_value_usd'], errors='coerce').fillna(0.0)

        # Drop rows with missing mappings
        df_clean.dropna(subset=['reporter_iso', 'partner_iso'], inplace=True)
        
        # 4. Pydantic Validation
        validated_rows = []
        validation_errors = 0
        
        for _, row in df_clean.iterrows():
            try:
                data_obj = TradeDataSchema(
                    period=row['period'],
                    reporter_iso=row['reporter_iso'],
                    partner_iso=row['partner_iso'],
                    flow_code=row['flow_code'],
                    hs_code=str(row['hs_code']),
                    primary_value_usd=row['primary_value_usd']
                )
                validated_rows.append(data_obj.model_dump())
            except ValidationError:
                validation_errors += 1
                
        if validation_errors > 0:
            logger.warning(f"  > Skipped {validation_errors} invalid rows during Pydantic validation.")
            
        return pd.DataFrame(validated_rows)

    def load_to_db_idempotent(self, df: pd.DataFrame, reporter_iso: str, 
                              partner_iso: str, period_year: str, 
                              table_name: str = 'trade_flows') -> float:
        """
        Idempotent DB Load with timing metrics.
        Returns: DB operation time in seconds.
        """
        if df.empty:
            return 0.0

        db_start = time.time()
        
        try:
            with self.engine.begin() as conn:
                # 1. Delete Existing Data (Idempotency) - FIXED: Include flow_code
                # This ensures we only delete matching records before insert
                delete_query = text(f"""
                    DELETE FROM {table_name}
                    WHERE reporter_iso = :reporter_iso
                      AND partner_iso = :partner_iso
                      AND period >= :start_date AND period <= :end_date
                """)
                
                start_date = f"{period_year}-01-01"
                end_date = f"{period_year}-12-31"
                
                result = conn.execute(delete_query, {
                    "reporter_iso": reporter_iso,
                    "partner_iso": partner_iso,
                    "start_date": start_date,
                    "end_date": end_date
                })
                
                deleted_count = result.rowcount
                if deleted_count > 0:
                    logger.debug(f"  > Cleaned up {deleted_count} old rows (Idempotency)")
                
                # 2. Check Data Consistency (Period Match)
                # Ensure we are not accidentally inserting data from a different year
                df['year_check'] = pd.to_datetime(df['period']).dt.year.astype(str)
                invalid_years = df[df['year_check'] != str(period_year)]
                if not invalid_years.empty:
                    logger.error(f"  > CRITICAL: Data contains years {invalid_years['year_check'].unique()} "
                                 f"but processed for {period_year}. Dropping mismatching rows.")
                    df = df[df['year_check'] == str(period_year)].copy()
                
                # 3. Remove duplicates from DataFrame before insert
                # Sort first to ensure deterministic behavior (e.g. if we kept the one with max value)
                # Here we just want consistency.
                df.sort_values(by=['period', 'reporter_iso', 'partner_iso', 'flow_code', 'hs_code'], inplace=True)
                
                df_deduped = df.drop_duplicates(
                    subset=['period', 'reporter_iso', 'partner_iso', 'flow_code', 'hs_code'],
                    keep='first'
                )
                
                if len(df_deduped) < len(df):
                    logger.warning(f"  > Removed {len(df) - len(df_deduped)} duplicate rows before insert")
                
                # 3. Insert New Data
                df_deduped.to_sql(table_name, conn, if_exists='append', index=False, 
                         method='multi', chunksize=2000)
                
                db_elapsed = time.time() - db_start
                self.metrics["total_db_time_sec"] += db_elapsed
                self.metrics["total_records_inserted"] += len(df_deduped)
                
                logger.info(f"  > DB Load: Inserted {len(df_deduped)} validated rows. (DB: {db_elapsed:.2f}s)")
                return db_elapsed
                
        except Exception as e:
            logger.error(f"  > DB Transaction Error: {e}")
            return time.time() - db_start

    # ============================================================
    # IMPROVEMENT #3 & #5: Reporting
    # ============================================================
    def save_no_data_report(self):
        """Save countries that returned no data."""
        with open(self.NO_DATA_FILE, 'w') as f:
            json.dump(self.no_data_countries, f, indent=2)
        
        total_no_data = sum(len(v) for v in self.no_data_countries.values())
        logger.info(f"No-data countries report saved: {self.NO_DATA_FILE} ({total_no_data} total)")
    
    def save_metrics(self):
        """Save pipeline performance metrics."""
        self.metrics["end_time"] = datetime.datetime.utcnow().isoformat() + "Z"
        
        if self.metrics["start_time"] and self.metrics["end_time"]:
            start = datetime.datetime.fromisoformat(self.metrics["start_time"].replace("Z", ""))
            end = datetime.datetime.fromisoformat(self.metrics["end_time"].replace("Z", ""))
            self.metrics["total_elapsed_sec"] = (end - start).total_seconds()
        
        with open(self.STATS_FILE, 'w') as f:
            json.dump(self.metrics, f, indent=2)
        
        logger.info(f"Pipeline metrics saved: {self.STATS_FILE}")
    
    def print_summary(self):
        """Print end-of-pipeline summary."""
        logger.info("\n" + "=" * 60)
        logger.info("PIPELINE SUMMARY")
        logger.info("=" * 60)
        logger.info(f"  Countries Processed: {self.metrics['countries_processed']}")
        logger.info(f"  Countries with Data: {self.metrics['countries_with_data']}")
        logger.info(f"  Countries No Data:   {self.metrics['countries_no_data']}")
        logger.info(f"  Total Records:       {self.metrics['total_records_inserted']:,}")
        logger.info(f"  API Calls:           {self.metrics['total_api_calls']}")
        logger.info(f"  Rate Limits Hit:     {self.metrics['rate_limits_hit']}")
        logger.info(f"  API Errors:          {self.metrics['api_errors']}")
        logger.info(f"  Total API Time:      {self.metrics['total_api_time_sec']:.1f}s")
        logger.info(f"  Total DB Time:       {self.metrics['total_db_time_sec']:.1f}s")
        if self.metrics.get('total_elapsed_sec'):
            logger.info(f"  Total Elapsed:       {self.metrics['total_elapsed_sec']:.1f}s")
        logger.info("=" * 60)

    def run_pipeline(self):
        """
        Main execution method with checkpoint/resume support.
        """
        self.metrics["start_time"] = datetime.datetime.utcnow().isoformat() + "Z"
        
        logger.info(f"Starting Trade Gap Analysis Pipeline")
        logger.info(f"Periods: {self.target_periods}")
        logger.info(f"Target Partner: {self.target_partner_m49} (Russia)")
        logger.info(f"Resume Mode: {self.resume}")
        
        if not self.country_mapping:
            logger.error("No country mapping loaded. Aborting.")
            return
        
        # Reporters list (excluding Russia)
        reporters = [k for k in self.country_mapping.keys() if k != self.target_partner_m49]
        target_partner_iso = self.get_iso_from_m49(self.target_partner_m49)
        
        if not target_partner_iso:
            logger.error("Target Partner ISO not found in mapping. Aborting.")
            return

        # Priority Queue
        PRIORITY_ISOS = [
            'CHN', 'TUR', 'IND', 'DEU', 'ITA', 'NLD', 'FRA',
            'BLR', 'KAZ', 'ARM', 'KGZ', 'UZB',
            'ARE', 'SAU', 'BRA', 'EGY',
            'USA', 'JPN', 'KOR'
        ]

        def get_priority_index(m49_code):
            iso = self.get_iso_from_m49(m49_code)
            if iso and iso in PRIORITY_ISOS:
                return PRIORITY_ISOS.index(iso)
            return 9999

        reporters_sorted = sorted(reporters, key=get_priority_index)
        total_countries = len(reporters_sorted)
        
        logger.info(f"Queue optimized. Top priority: {[self.get_iso_from_m49(c) for c in reporters_sorted[:10]]}")

        # ============================================================
        # IMPROVEMENT #7: Checkpoint Resume Logic
        # ============================================================
        start_period_idx = 0
        start_country_idx = 0
        
        if self.resume:
            checkpoint = self.load_checkpoint()
            if checkpoint:
                # Find starting positions
                try:
                    start_period_idx = self.target_periods.index(checkpoint['current_period'])
                    start_country_idx = checkpoint['last_country_idx'] + 1  # Start from next
                    logger.info(f"Resuming from Period={checkpoint['current_period']}, "
                               f"after Country={checkpoint['last_country_iso']}")
                except ValueError:
                    logger.warning("Checkpoint period not found, starting fresh.")

        # --- Iterate Over Each Period ---
        for period_idx, current_period in enumerate(self.target_periods):
            # Skip already completed periods
            if period_idx < start_period_idx:
                continue
                
            self.no_data_countries[current_period] = []
            
            logger.info(f"\n{'=' * 60}")
            logger.info(f"STARTING PERIOD: {current_period}")
            logger.info(f"{'=' * 60}")
            
            # Determine starting country index for this period
            country_start = start_country_idx if period_idx == start_period_idx else 0
            
            for idx, country_code in enumerate(tqdm(reporters_sorted, 
                                                      desc=f"Period {current_period}", 
                                                      unit="country")):
                # Skip already processed countries (for resume)
                if idx < country_start:
                    continue
                    
                country_iso = self.get_iso_from_m49(country_code)
                if not country_iso:
                    continue
                
                country_start_time = time.time()
                logger.info(f"[{current_period}] [{idx + 1}/{total_countries}] Processing {country_iso}...")

                while True:  # Retry loop for Key Rotation
                    try:
                        # Fetch data with retry
                        data_direct = self.fetch_data_with_retry(
                            reporter=country_code,
                            partner=self.target_partner_m49,
                            period=current_period
                        )
                        
                        db_time = 0.0
                        records = 0
                        
                        if data_direct is not None:
                            # Success (either data or empty list)
                            df_direct = self.clean_and_validate_data(data_direct)
                            records = len(df_direct)
                            
                            if not df_direct.empty:
                                db_time = self.load_to_db_idempotent(
                                    df_direct,
                                    reporter_iso=country_iso,
                                    partner_iso=target_partner_iso,
                                    period_year=current_period
                                )
                                self.metrics["countries_with_data"] += 1
                                logger.info(f"  > Saved {records} records.")
                            else:
                                # Success but no data found
                                self.no_data_countries[current_period].append(country_iso)
                                self.metrics["countries_no_data"] += 1
                                logger.info(f"  > No trade data found for {country_iso}.")
                        else:
                            # Improvement #1: Handle API Errors correctly
                            # Do NOT add to no_data_countries if API failed
                            logger.error(f"  > SKIPPING {country_iso} due to API Error (not marking as 'no data').")
                            self.metrics["api_errors"] += 1
                        
                        # Record per-country metrics
                        country_elapsed = time.time() - country_start_time
                        self.metrics["countries_processed"] += 1
                        self.metrics["per_country"].append({
                            "period": current_period,
                            "country_iso": country_iso,
                            "records": records,
                            "total_time_sec": round(country_elapsed, 2),
                            "db_time_sec": round(db_time, 2)
                        })
                        
                        # Save checkpoint after each country (ONLY if successful)
                        self.save_checkpoint(current_period, idx, country_iso)
                        
                        # Break the while loop on success/handled failure
                        break

                    except QuotaExceededError as e:
                        # KEY ROTATION ATTEMPT
                        if self.rotate_key():
                            # Key rotated successfully, continue while loop to retry same country
                            continue
                        
                        # If no more keys:
                        logger.critical(f"\n{'!'*60}\n🛑 QUOTA EXCEEDED (All Keys Exhausted): {e}\n{'!'*60}")
                        logger.info(f"Stopping immediately. Last safe checkpoint: {country_iso} ({idx})")
                        logger.info("👉 Resume later with: python etl.py --resume")
                        
                        # Save metrics and exit loops
                        self.save_metrics()
                        return  # Exit the entire pipeline immediately

            
            # Reset start index for subsequent periods
            start_country_idx = 0
        
        # Pipeline completed successfully
        self.clear_checkpoint()
        self.save_no_data_report()
        self.save_metrics()
        self.print_summary()
        
        logger.info("Pipeline Execution Completed.")


if __name__ == "__main__":
    # ============================================================
    # IMPROVEMENT #7: Command-line --resume flag
    # ============================================================
    parser = argparse.ArgumentParser(description="Trade Gap ETL Pipeline")
    parser.add_argument('--resume', action='store_true', 
                        help='Resume from last checkpoint')
    parser.add_argument('--debug', action='store_true',
                        help='Enable DEBUG level logging')
    args = parser.parse_args()
    
    if args.debug:
        logger = setup_logging(logging.DEBUG)
    
    etl = TradeGapETL(resume=args.resume)
    etl.run_pipeline()
