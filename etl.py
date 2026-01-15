import os
import time
import json
import logging
import datetime
from typing import Optional, Dict, List, Any
import requests
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, ValidationError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("TradeGapETL")

# Load environment variables
load_dotenv()

# --- Pydantic Data Validation Schema ---
class TradeDataSchema(BaseModel):
    period: datetime.date
    reporter_iso: str = Field(min_length=3, max_length=3)
    partner_iso: str = Field(min_length=3, max_length=3)
    flow_code: str = Field(pattern=r'^(M|X)$') # Only M (Import) or X (Export) allowed
    hs_code: str
    primary_value_usd: float = Field(ge=0) # Value must be non-negative

    @field_validator('period', mode='before')
    def parse_period(cls, v):
        if isinstance(v, str):
             # Expecting 'YYYY' or 'YYYY-MM-DD'
             if len(v) == 4:
                 return datetime.date(int(v), 1, 1)
             return pd.to_datetime(v).date()
        return v

class TradeGapETL:
    """
    ETL Pipeline for fetching UN Comtrade V2 API data to analyze Trade Gaps.
    Features:
    - External Configuration (countries.json)
    - Data Validation (Pydantic)
    - Idempotency (Delete-Write Pattern)
    - Mirror Statistics (Two-Way Fetching)
    """
    
    BASE_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
    CONFIG_FILE = "countries.json"

    def __init__(self):
        self.api_key = os.getenv("COMTRADE_API_KEY")
        self.db_url = os.getenv("DATABASE_URL")
        self.target_partner_m49 = '643' # Russia
        self.target_periods = ['2023', '2024'] # Multi-period support
        
        if not self.db_url:
            raise ValueError("DATABASE_URL environment variable is not set.")
        
        self.engine = create_engine(self.db_url)
        self.country_mapping = self.load_config()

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

    def get_iso_from_m49(self, m49_code: str) -> Optional[str]:
        return self.country_mapping.get(str(m49_code))

    def fetch_data(self, reporter: str, partner: str, period: str, flow_code: str = 'M,X') -> Optional[Dict[str, Any]]:
        """
        Fetches trade data for a specific reporter-partner pair and period.
        """
        params = {
            'reporterCode': reporter,
            'partnerCode': partner,
            'period': period,
            'cmdCode': 'AG6',          # All HS-6 codes
            'flowCode': flow_code,     # M=Import, X=Export
            'format': 'json',
            'max': 100000,             # Max per request
            'includeDesc': 'true'
        }
        
        headers = {'Ocp-Apim-Subscription-Key': self.api_key} if self.api_key else {}

        try:
            # Respect rate limits (1 request/sec for free tier usually)
            time.sleep(1.2) 
            
            reporter_name = self.country_mapping.get(reporter, reporter)
            partner_name = self.country_mapping.get(partner, partner)
            logger.info(f"Fetching: {reporter_name} -> {partner_name}")
            
            response = requests.get(self.BASE_URL, params=params, headers=headers, timeout=60)
            
            if response.status_code == 200:
                payload = response.json()
                record_count = len(payload.get('data', [])) if payload else 0
                logger.info(f"  > Success. Records: {record_count}")
                return payload
            elif response.status_code == 429:
                logger.warning("  > Rate limit 429. Sleeping 10s...")
                time.sleep(10)
                return self.fetch_data(reporter, partner, flow_code) # Simple recursive retry
            else:
                logger.error(f"  > API Error {response.status_code}: {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"  > Network Exception: {e}")
            return None

    def clean_and_validate_data(self, json_data: Dict[str, Any]) -> pd.DataFrame:
        """
        Transforms raw JSON into a standardized DataFrame and validates with Pydantic.
        """
        if not json_data or 'data' not in json_data:
            return pd.DataFrame()

        df = pd.DataFrame(json_data['data'])
        if df.empty:
            return df

        # 1. Country Mapping
        if 'reporterCode' in df.columns:
            df['reporter_iso'] = df['reporterCode'].astype(str).apply(self.get_iso_from_m49)
        if 'partnerCode' in df.columns:
            df['partner_iso'] = df['partnerCode'].astype(str).apply(self.get_iso_from_m49)

        # Log missing mappings
        missing_reporters = df[df['reporter_iso'].isna()]['reporterCode'].unique() if 'reporter_iso' in df.columns else []
        if len(missing_reporters) > 0:
            logger.warning(f"  > Missing ISO mapping for Reporters: {missing_reporters}")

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

        # 3. Transformations
        # Flow Codes Normalization
        flow_map = {'Import': 'M', 'Export': 'X', 1: 'M', 2: 'X', 'M': 'M', 'X': 'X'}
        df_clean['flow_code'] = df_clean['flow_code'].map(flow_map).fillna(df_clean['flow_code'])

        # Drop initial NaN (missing mappings)
        df_clean.dropna(subset=['reporter_iso', 'partner_iso'], inplace=True)
        
        # 4. Pydantic Validation
        validated_rows = []
        validation_errors = 0
        
        for _, row in df_clean.iterrows():
            try:
                # Convert row to dict and validate
                data_obj = TradeDataSchema(
                    period=row['period'], # Pydantic parser handles '2023' string
                    reporter_iso=row['reporter_iso'],
                    partner_iso=row['partner_iso'],
                    flow_code=row['flow_code'],
                    hs_code=str(row['hs_code']),
                    primary_value_usd=row['primary_value_usd']
                )
                validated_rows.append(data_obj.model_dump())
            except ValidationError as e:
                validation_errors += 1
                # logger.debug(f"Validation Error for row: {row.to_dict()} -> {e}")
                
        if validation_errors > 0:
            logger.warning(f"  > Skipped {validation_errors} invalid rows during Pydantic validation.")
            
        return pd.DataFrame(validated_rows)

    def load_to_db_idempotent(self, df: pd.DataFrame, reporter_iso: str, partner_iso: str, period_year: str, table_name: str = 'trade_flows'):
        """
        Idempotent DB Load:
        1. Deletes existing records for the given (Period, Reporter, Partner).
        2. Inserts new records.
        Using a transaction to ensure atomicity.
        """
        if df.empty:
            return

        try:
            with self.engine.begin() as conn: # 'begin' starts a transaction
                # 1. Delete Existing Data (Idempotency Step)
                # Note: Assuming period in DB is stored as DATE (YYYY-01-01)
                delete_query = text(f"""
                    DELETE FROM {table_name}
                    WHERE reporter_iso = :reporter_iso
                      AND partner_iso = :partner_iso
                      AND period >= :start_date AND period <= :end_date
                """)
                
                # Construct date range for the year
                start_date = f"{period_year}-01-01"
                end_date = f"{period_year}-12-31"
                
                result = conn.execute(delete_query, {
                    "reporter_iso": reporter_iso,
                    "partner_iso": partner_iso,
                    "start_date": start_date,
                    "end_date": end_date
                })
                # logger.info(f"  > Cleaned up {result.rowcount} old rows (Idempotency).")
                
                # 2. Insert New Data
                df.to_sql(table_name, conn, if_exists='append', index=False, method='multi', chunksize=2000)
                logger.info(f"  > DB Load: Inserted {len(df)} validated rows.")
                
        except Exception as e:
            logger.error(f"  > DB Transaction Error: {e}")

    def run_pipeline(self):
        """
        Main execution method.
        Iterates through all mapped countries to fetch Mirror Statistics (Bilateral).
        Supports multiple periods (e.g., 2023, 2024).
        """
        logger.info(f"Starting Trade Gap Analysis Pipeline")
        logger.info(f"Periods: {self.target_periods}")
        logger.info(f"Target Partner: {self.target_partner_m49} (Russia)")
        
        if not self.country_mapping:
            logger.error("No country mapping loaded. Aborting.")
            return
        
        # Reporters list (excluding Russia itself from the list)
        reporters = [k for k in self.country_mapping.keys() if k != self.target_partner_m49]
        
        target_partner_iso = self.get_iso_from_m49(self.target_partner_m49)
        if not target_partner_iso:
             logger.error("Target Partner ISO not found in mapping. Aborting.")
             return

        # --- Priority Queue: Fetch Major Partners First ---
        # Ordering based on approximate trade volume importance to Russia
        PRIORITY_ISOS = [
            'CHN', # China (Top Partner)
            'TUR', # Turkey (Major Hub)
            'IND', # India (Major Energy Buyer)
            'DEU', 'ITA', 'NLD', 'FRA', # Major EU Economies
            'BLR', 'KAZ', 'ARM', 'KGZ', 'UZB', # EAEU / CIS Neighbors
            'ARE', 'SAU', 'BRA', 'EGY', # Global South / BRICS+
            'USA', 'JPN', 'KOR' # G7 (Sanctions impact analysis)
        ]

        def get_priority_index(m49_code):
            iso = self.get_iso_from_m49(m49_code)
            if iso and iso in PRIORITY_ISOS:
                return PRIORITY_ISOS.index(iso)
            return 9999 # Non-priority countries last

        # Sort reporters: Priority countries first (by index), then others
        reporters_sorted = sorted(reporters, key=get_priority_index)
        
        total_countries = len(reporters_sorted)
        logger.info(f"Queue optimized. Top priority: {[self.get_iso_from_m49(c) for c in reporters_sorted[:10]]}")

        # --- Iterate Over Each Period ---
        for current_period in self.target_periods:
            logger.info(f"\n{'='*60}")
            logger.info(f"STARTING PERIOD: {current_period}")
            logger.info(f"{'='*60}")
            
            for idx, country_code in enumerate(reporters_sorted):
                country_iso = self.get_iso_from_m49(country_code)
                if not country_iso:
                    continue
                
                logger.info(f"[{current_period}] [{idx+1}/{total_countries}] Processing {country_iso}...")

                # ---------------------------------------------------------
                # Direct Flow: Country -> Russia (Reported Export)
                # ---------------------------------------------------------
                # NOTE: We only fetch Country -> Russia flows.
                # Russia does not report detailed trade data to UN Comtrade,
                # so "Russia -> Country" queries return empty/minimal data.
                # Skipping them halves API calls with zero data loss.
                # ---------------------------------------------------------
                data_direct = self.fetch_data(reporter=country_code, partner=self.target_partner_m49, period=current_period)
                if data_direct:
                    df_direct = self.clean_and_validate_data(data_direct)
                    if not df_direct.empty:
                        # Idempotent Load: Scope is (Reporter=Country, Partner=Russia, Period)
                        self.load_to_db_idempotent(df_direct, reporter_iso=country_iso, partner_iso=target_partner_iso, period_year=current_period)
                    
        logger.info("Pipeline Execution Completed.")

if __name__ == "__main__":
    etl = TradeGapETL()
    etl.run_pipeline()
