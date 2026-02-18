import os
import argparse
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv
import logging

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger("TradeGapAnalysis")

# Load Environment Variables
load_dotenv()


def get_trade_gap_query(year: str) -> str:
    """Generate trade gap query for a specific year."""
    return f"""
    WITH export_view AS (
        SELECT 
            reporter_iso, 
            SUM(primary_value_usd) as reported_export_val
        FROM trade_flows
        WHERE flow_code = 'X' 
          AND partner_iso = 'RUS'
          AND EXTRACT(YEAR FROM period) = {year}
        GROUP BY reporter_iso
    ),
    import_view AS (
        SELECT 
            partner_iso, 
            SUM(primary_value_usd) as russia_import_val
        FROM trade_flows
        WHERE flow_code = 'M' 
          AND reporter_iso = 'RUS'
          AND EXTRACT(YEAR FROM period) = {year}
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


def analyze_single_year(engine, year: str, output_dir: str) -> pd.DataFrame:
    """Analyze trade gap for a single year."""
    logger.info(f"\n{'='*80}")
    logger.info(f"TRADE GAP ANALYSIS REPORT ({year})")
    logger.info("Positive Gap = Potential 'Grey Trade' (Country reports more than Russia)")
    logger.info("="*80)
    
    query = get_trade_gap_query(year)
    df = pd.read_sql(query, engine)
    
    if df.empty:
        logger.warning(f"No data found for {year}.")
        return df
    
    # Add year column for merging later
    df['year'] = int(year)
    
    # Display Top 20
    pd.options.display.float_format = '{:,.2f}'.format
    print(df.head(20).to_string(index=False))
    
    # Save to CSV
    output_file = os.path.join(output_dir, f"trade_gap_analysis_{year}.csv")
    df.to_csv(output_file, index=False)
    logger.info(f"Report saved: {output_file}")
    
    return df


def analyze_multi_period(engine, years: list, output_dir: str):
    """Analyze and compare trade gaps across multiple years."""
    all_data = {}
    
    # Get data for each year
    for year in years:
        df = analyze_single_year(engine, year, output_dir)
        if not df.empty:
            all_data[year] = df
    
    if len(all_data) < 2:
        logger.warning("Not enough years for comparison.")
        return
    
    # Create comparison report (e.g., 2023 vs 2024)
    logger.info(f"\n{'='*80}")
    logger.info(f"YEAR-OVER-YEAR COMPARISON ({years[0]} vs {years[1]})")
    logger.info("="*80)
    
    df_old = all_data[years[0]][['country_code', 'world_export_to_russia', 'gap_usd']].copy()
    df_old.columns = ['country_code', f'export_{years[0]}', f'gap_{years[0]}']
    
    df_new = all_data[years[1]][['country_code', 'world_export_to_russia', 'gap_usd']].copy()
    df_new.columns = ['country_code', f'export_{years[1]}', f'gap_{years[1]}']
    
    # Merge years
    comparison = pd.merge(df_old, df_new, on='country_code', how='outer').fillna(0)
    
    # Calculate YoY changes
    comparison['export_change_usd'] = comparison[f'export_{years[1]}'] - comparison[f'export_{years[0]}']
    comparison['export_change_pct'] = (
        (comparison[f'export_{years[1]}'] - comparison[f'export_{years[0]}']) / 
        comparison[f'export_{years[0]}'].replace(0, 1) * 100
    )
    comparison['gap_change_usd'] = comparison[f'gap_{years[1]}'] - comparison[f'gap_{years[0]}']
    
    # Sort by export change
    comparison = comparison.sort_values('export_change_usd', ascending=False)
    
    # Display
    print("\nTop 15 Countries with INCREASED Exports to Russia:")
    print(comparison.head(15)[['country_code', f'export_{years[0]}', f'export_{years[1]}', 
                               'export_change_usd', 'export_change_pct']].to_string(index=False))
    
    print("\nTop 15 Countries with DECREASED Exports to Russia:")
    print(comparison.tail(15)[['country_code', f'export_{years[0]}', f'export_{years[1]}', 
                                'export_change_usd', 'export_change_pct']].to_string(index=False))
    
    # Save comparison
    output_file = os.path.join(output_dir, f"trade_gap_comparison_{years[0]}_vs_{years[1]}.csv")
    comparison.to_csv(output_file, index=False)
    logger.info(f"\nComparison report saved: {output_file}")
    
    # Summary statistics
    logger.info(f"\n{'='*80}")
    logger.info("SUMMARY STATISTICS")
    logger.info("="*80)
    
    total_old = comparison[f'export_{years[0]}'].sum()
    total_new = comparison[f'export_{years[1]}'].sum()
    total_change = total_new - total_old
    pct_change = (total_change / total_old * 100) if total_old > 0 else 0
    
    logger.info(f"Total World Exports to Russia ({years[0]}): ${total_old:,.2f}")
    logger.info(f"Total World Exports to Russia ({years[1]}): ${total_new:,.2f}")
    logger.info(f"Year-over-Year Change: ${total_change:,.2f} ({pct_change:+.1f}%)")
    logger.info(f"Countries with Increased Trade: {(comparison['export_change_usd'] > 0).sum()}")
    logger.info(f"Countries with Decreased Trade: {(comparison['export_change_usd'] < 0).sum()}")


def main():
    parser = argparse.ArgumentParser(description="Trade Gap Analysis")
    parser.add_argument('--years', nargs='+', default=['2023', '2024'],
                        help='Years to analyze (default: 2023 2024)')
    parser.add_argument('--compare', action='store_true', default=True,
                        help='Compare multiple years (default: True)')
    args = parser.parse_args()
    
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        logger.error("DATABASE_URL not set in .env")
        return

    try:
        engine = create_engine(db_url)
        
        # Ensure output directory exists
        output_dir = "analizciktilari"
        os.makedirs(output_dir, exist_ok=True)
        
        if args.compare and len(args.years) >= 2:
            analyze_multi_period(engine, args.years, output_dir)
        else:
            for year in args.years:
                analyze_single_year(engine, year, output_dir)
        
    except Exception as e:
        logger.error(f"Analysis Failed: {e}")


if __name__ == "__main__":
    main()

