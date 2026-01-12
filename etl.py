import os
import time
import requests
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Constants
COMTRADE_API_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS" # V1/V2 endpoint structure may vary; adjusting for standard access
API_KEY = os.getenv("COMTRADE_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

def fetch_trade_data(reporter_code, partner_code, period, flow_code='X,M', retry_attempts=3):
    """
    Fetches trade data from the UN Comtrade API v2.

    Args:
        reporter_code (str): ISO 3-digit numeric code or M49 code for the reporting country (e.g., '792' for Turkey).
                             Note: Comtrade often uses numeric codes. ISO alpha-3 conversion might be needed if API demands it.
        partner_code (str): ISO 3-digit numeric code or M49 code for the partner country (e.g., '643' for Russia).
        period (str): Year or period to fetch (e.g., '2023' or '2023,2022').
        flow_code (str, optional): Trade flow code. 'X' for Export, 'M' for Import. Defaults to 'X,M'.
        retry_attempts (int, optional): Number of retries for failed API calls. Defaults to 3.

    Returns:
        dict: The JSON response dictionary from the API, or None if failed.
    """
    # For Comtrade v2/v1, parameters often include: 
    # r (reporter), p (partner), freq (frequency: A=Annual, M=Monthly), ps (period), px (classification: HS),
    # cc (classification code: TOTAL or specific HS codes), type (C=Commodities)
    
    # Note: Using standard parameters for public API. subscription-key header is required for V2 if using standard limits.
    params = {
        'r': reporter_code,   # Reporter
        'p': partner_code,    # Partner
        'ps': period,         # Period
        'pc': 'C',            # Product Classification (C for Commodities is implicit in endpoint usually, but check docs)
        'px': 'HS',           # Classification (HS)
        'cc': 'TOTAL',        # Commodity Code (TOTAL for total trade, or specific codes)
        'freq': 'A',          # Frequency (A for Annual)
        'fmt': 'json'         # Format
    }
    
    # If using flow specific
    # In some endpoints flow is 'rg' (1=Import, 2=Export)
    # Mapping might be required: X -> 2, M -> 1. 
    # Let's assume the user might pass 'X' or 'M' and we map it, or we fetch all.
    # For now, let's fetch all flows to catch both sides.
    
    headers = {
        'Ocp-Apim-Subscription-Key': API_KEY
    } if API_KEY else {}

    for attempt in range(retry_attempts):
        try:
            logger.info(f"Fetching data for Reporter: {reporter_code}, Partner: {partner_code}, Period: {period} (Attempt {attempt + 1})")
            response = requests.get(COMTRADE_API_URL, params=params, headers=headers, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                # API V2 usually returns data under a 'data' key
                if 'data' not in data or not data['data']:
                     logger.warning("API returned 200 but no data found.")
                return data
            elif response.status_code == 429:
                logger.warning("Rate limit exceeded. Waiting 10 seconds...")
                time.sleep(10)
            else:
                logger.error(f"API Error: {response.status_code} - {response.text}")
                time.sleep(5) # Wait a bit before retry
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error: {e}")
            time.sleep(5)
            
    logger.error("Max retries reached. Failed to fetch data.")
    return None

def clean_data(json_data):
    """
    Cleans and standardizes the fetched raw JSON data.

    Args:
        json_data (dict): Raw JSON response from the API.

    Returns:
        pd.DataFrame: A processed DataFrame ready for database insertion.
                      Columns: period, reporter_iso, partner_iso, flow_code, hs_code, primary_value_usd
    """
    if not json_data or 'data' not in json_data:
        return pd.DataFrame()

    df = pd.DataFrame(json_data['data'])

    if df.empty:
        return df

    # Map Comtrade columns to our schema
    # Note: Comtrade column names can vary slightly between V1 and V2. 
    # Common keys: 'period', 'reporterCode', 'partnerCode', 'cmdCode' (hs_code), 'primaryValue', 'flowCode'
    # We might need to map reporterCode (numeric) to ISO3 (char) if the API doesn't return ISO.
    # For this example, assuming we get ISOs or can handle the ID. 
    # Let's standardise assuming we receive ISOs or need to keep what we have for now.
    
    # Expected columns from API -> Target Table Columns
    # period -> period (needs date conversion)
    # reporterISO -> reporter_iso
    # partnerISO -> partner_iso
    # flowCode -> flow_code (M/X mapping)
    # cmdCode -> hs_code
    # primaryValue -> primary_value_usd
    
    # Rename columns (adjust based on actual API response structure)
    column_mapping = {
        'period': 'period',
        'reporterISO': 'reporter_iso',
        'partnerISO': 'partner_iso',
        'flowCode': 'flow_code',
        'cmdCode': 'hs_code',
        'primaryValue': 'primary_value_usd'
    }
    
    # Filter only existing columns
    existing_cols = [c for c in column_mapping.keys() if c in df.columns]
    df = df[existing_cols].rename(columns=column_mapping)
    
    # Tranformations
    
    # 1. Convert period (e.g., 2023) to Date (2023-01-01)
    if 'period' in df.columns:
        df['period'] = pd.to_datetime(df['period'].astype(str) + '-01-01').dt.date
    
    # 2. Map Flow Code if numeric. 
    # Often M=Import, X=Export. Comtrade might return 'M' or 'X' directly or numeric (1, 2)
    # If numeric: 1 -> Import (M), 2 -> Export (X)
    if 'flow_code' in df.columns:
        flow_map = {1: 'M', 2: 'X', 'M': 'M', 'X': 'X'}
        df['flow_code'] = df['flow_code'].map(flow_map).fillna(df['flow_code'])

    # 3. Clean numeric values
    if 'primary_value_usd' in df.columns:
        df['primary_value_usd'] = pd.to_numeric(df['primary_value_usd'], errors='coerce').fillna(0)

    # 4. Fill missing ISO codes if they are None (critical for DB constraints)
    # If the API returns None for global (World), we might want to skip or label 'WLD'.
    df.dropna(subset=['reporter_iso', 'partner_iso'], inplace=True)

    logger.info(f"Data cleaned. Rows: {len(df)}")
    return df

def load_to_db(df, table_name='trade_flows'):
    """
    Loads the processed DataFrame into the Supabase (PostgreSQL) database.

    Args:
        df (pd.DataFrame): The DataFrame to load.
        table_name (str, optional): Target table name. Defaults to 'trade_flows'.
    """
    if df.empty:
        logger.warning("No data to load into database.")
        return

    if not DATABASE_URL:
        logger.error("DATABASE_URL is not set. Cannot load to database.")
        return

    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as connection:
            logger.info("Connected to database. Writing data...")
            # 'append' mode adds to existing data. index=False avoids writing the pandas index.
            df.to_sql(table_name, connection, if_exists='append', index=False, method='multi', chunksize=1000)
            logger.info(f"Successfully loaded {len(df)} rows into '{table_name}'.")
    except Exception as e:
        logger.error(f"Database insertion failed: {e}")

def main():
    """
    Main execution flow.
    """
    # Configuration
    # Example: Turkey (792) to Russia (643)
    # Note: Using numeric codes here as placeholders, but the API expects ISO3 usually for headers/params depending on version
    # If V2 public, it often takes M49 codes. 
    REPORTER = '792' # Turkey
    PARTNER = '643'  # Russia
    PERIOD = '2023'  # Year
    
    logger.info("Starting ETL Process...")
    
    # 1. Fetch
    raw_data = fetch_trade_data(REPORTER, PARTNER, PERIOD)
    
    if raw_data:
        # 2. Clean
        clean_df = clean_data(raw_data)
        
        # 3. Load
        if not clean_df.empty:
            load_to_db(clean_df)
        else:
            logger.info("DataFrame is empty after cleaning.")
    else:
        logger.error("ETL Process failed at fetch stage.")

if __name__ == "__main__":
    main()
