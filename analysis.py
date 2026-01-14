import os
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv
import logging

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger("TradeGapAnalysis")

# Load Environment Variables
load_dotenv()

def analyze_trade_gap():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        logger.error("DATABASE_URL not set in .env")
        return

    try:
        engine = create_engine(db_url)
        
        # SQL Query to Calculate Trade Gap
        # Note: 
        # 'Reported Export' = What the World says they sent to Russia (Flow 'X', Partner 'RUS')
        # 'Mirror Import'   = What Russia says they received from World (Flow 'M', Reporter 'RUS')
        query = """
        WITH export_view AS (
            SELECT 
                reporter_iso, 
                SUM(primary_value_usd) as reported_export_val
            FROM trade_flows
            WHERE flow_code = 'X' AND partner_iso = 'RUS'
            GROUP BY reporter_iso
        ),
        import_view AS (
            SELECT 
                partner_iso, 
                SUM(primary_value_usd) as russia_import_val
            FROM trade_flows
            WHERE flow_code = 'M' AND reporter_iso = 'RUS'
            GROUP BY partner_iso
        )
        SELECT 
            e.reporter_iso as country_code,
            COALESCE(e.reported_export_val, 0) as world_export_to_russia,
            COALESCE(i.russia_import_val, 0) as russia_import_from_world,
            (COALESCE(e.reported_export_val, 0) - COALESCE(i.russia_import_val, 0)) as gap_usd,
            CASE 
                WHEN COALESCE(i.russia_import_val, 0) = 0 THEN 100.0
                ELSE ((COALESCE(e.reported_export_val, 0) - COALESCE(i.russia_import_val, 0)) / i.russia_import_val) * 100 
            END as gap_percentage
        FROM export_view e
        FULL OUTER JOIN import_view i ON e.reporter_iso = i.partner_iso
        ORDER BY gap_usd DESC;
        """
        
        logger.info("Executing Trade Gap Analysis Query...")
        df = pd.read_sql(query, engine)
        
        if df.empty:
            logger.warning("No data found for analysis.")
            return

        # Formatting for Report
        pd.options.display.float_format = '{:,.2f}'.format
        
        print("\n" + "="*80)
        print("TRADE GAP ANALYSIS REPORT (2023)")
        print("Positive Gap = Potential 'Grey Trade' (Country reports sending more than Russia reports receiving)")
        print("="*80)
        
        # Display Top 20 Discrepancies
        print(df.head(20).to_string(index=False))
        
        print("\n" + "="*80)
        
        # Save to CSV
        output_dir = "analizciktilari"
        os.makedirs(output_dir, exist_ok=True)
        
        output_file = os.path.join(output_dir, "trade_gap_analysis_2023.csv")
        df.to_csv(output_file, index=False)
        logger.info(f"Full report saved to: {output_file}")
        
    except Exception as e:
        logger.error(f"Analysis Failed: {e}")

if __name__ == "__main__":
    analyze_trade_gap()
