import os
import argparse
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
from dotenv import load_dotenv
import logging

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger("TradeGapViz")

# Load Environment Variables
load_dotenv()

# Output directory
OUTPUT_DIR = "analizciktilari"


def get_engine():
    """Create database engine."""
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL not set.")
    return create_engine(db_url)


# ============================================================
# VISUALIZATION #1: Top Exporters Bar Chart
# ============================================================
def viz_top_exporters(engine, year: str = "2023"):
    """Bar chart of top 15 countries exporting to Russia."""
    query = f"""
    SELECT 
        reporter_iso as country,
        SUM(primary_value_usd) as export_value_usd
    FROM trade_flows
    WHERE flow_code = 'X' 
      AND partner_iso = 'RUS'
      AND EXTRACT(YEAR FROM period) = {year}
    GROUP BY reporter_iso
    ORDER BY export_value_usd DESC
    LIMIT 15;
    """
    
    df = pd.read_sql(query, engine)
    if df.empty:
        logger.warning("No data for top exporters visualization.")
        return
    
    df['export_value_billion'] = df['export_value_usd'] / 1e9
    
    plt.figure(figsize=(14, 8))
    sns.set_theme(style="whitegrid")
    
    ax = sns.barplot(
        x="export_value_billion", y="country", data=df,
        palette="viridis", hue="country", legend=False
    )
    
    plt.title(f"Top 15 Countries Exporting to Russia ({year})\n(Source: Reporting Countries' Data)", 
              fontsize=16, pad=20)
    plt.xlabel("Reported Exports (Billions USD)", fontsize=12)
    plt.ylabel("Country", fontsize=12)
    
    for i in ax.containers:
        ax.bar_label(i, fmt='%.2f B$', padding=3)
    
    plt.tight_layout()
    output_file = os.path.join(OUTPUT_DIR, f"top_exporters_to_russia_{year}.png")
    plt.savefig(output_file, dpi=300)
    plt.close()
    logger.info(f"Saved: {output_file}")


# ============================================================
# VISUALIZATION #2: HS-6 Sectoral Breakdown (Item #6)
# ============================================================
def viz_hs_sectoral(engine, year: str = "2023"):
    """Bar chart of top product categories (HS-2 level) exported to Russia."""
    query = f"""
    SELECT 
        SUBSTRING(hs_code, 1, 2) as hs2_code,
        SUM(primary_value_usd) as export_value_usd
    FROM trade_flows
    WHERE flow_code = 'X' 
      AND partner_iso = 'RUS'
      AND EXTRACT(YEAR FROM period) = {year}
    GROUP BY hs2_code
    ORDER BY export_value_usd DESC
    LIMIT 15;
    """
    
    df = pd.read_sql(query, engine)
    if df.empty:
        logger.warning("No data for HS sectoral visualization.")
        return
    
    # HS-2 Code descriptions (top categories)
    hs2_names = {
        '84': 'Machinery', '85': 'Electronics', '87': 'Vehicles',
        '39': 'Plastics', '29': 'Organic Chemicals', '30': 'Pharmaceuticals',
        '73': 'Iron/Steel Products', '90': 'Precision Instruments',
        '38': 'Misc. Chemicals', '27': 'Mineral Fuels', '72': 'Iron & Steel',
        '40': 'Rubber', '48': 'Paper', '71': 'Precious Metals', '62': 'Apparel'
    }
    
    df['sector_name'] = df['hs2_code'].map(hs2_names).fillna(df['hs2_code'])
    df['export_value_billion'] = df['export_value_usd'] / 1e9
    
    plt.figure(figsize=(14, 8))
    sns.set_theme(style="whitegrid")
    
    colors = sns.color_palette("coolwarm", len(df))
    ax = sns.barplot(
        x="export_value_billion", y="sector_name", data=df,
        palette=colors, hue="sector_name", legend=False
    )
    
    plt.title(f"Top Export Sectors to Russia by HS-2 Code ({year})", fontsize=16, pad=20)
    plt.xlabel("Total Exports (Billions USD)", fontsize=12)
    plt.ylabel("Product Category (HS-2)", fontsize=12)
    
    for i in ax.containers:
        ax.bar_label(i, fmt='%.2f B$', padding=3)
    
    plt.tight_layout()
    output_file = os.path.join(OUTPUT_DIR, f"hs_sectoral_breakdown_{year}.png")
    plt.savefig(output_file, dpi=300)
    plt.close()
    logger.info(f"Saved: {output_file}")


# ============================================================
# VISUALIZATION #3: Time-Series Multi-Year Comparison (Item #7)
# ============================================================
def viz_time_series(engine, countries: list = None):
    """Line chart comparing export trends over years for top countries."""
    if countries is None:
        countries = ['CHN', 'TUR', 'DEU', 'ITA', 'KAZ', 'BLR']
    
    country_list = "', '".join(countries)
    query = f"""
    SELECT 
        EXTRACT(YEAR FROM period) as year,
        reporter_iso as country,
        SUM(primary_value_usd) as export_value_usd
    FROM trade_flows
    WHERE flow_code = 'X' 
      AND partner_iso = 'RUS'
      AND reporter_iso IN ('{country_list}')
    GROUP BY year, reporter_iso
    ORDER BY year, reporter_iso;
    """
    
    df = pd.read_sql(query, engine)
    if df.empty:
        logger.warning("No data for time-series visualization.")
        return
    
    df['export_value_billion'] = df['export_value_usd'] / 1e9
    
    plt.figure(figsize=(12, 7))
    sns.set_theme(style="whitegrid")
    
    for country in countries:
        country_data = df[df['country'] == country]
        if not country_data.empty:
            plt.plot(country_data['year'], country_data['export_value_billion'], 
                    marker='o', linewidth=2, markersize=8, label=country)
    
    plt.title("Export Trends to Russia by Major Partners (Year-over-Year)", fontsize=16, pad=20)
    plt.xlabel("Year", fontsize=12)
    plt.ylabel("Exports (Billions USD)", fontsize=12)
    plt.legend(title="Country", bbox_to_anchor=(1.02, 1), loc='upper left')
    plt.xticks(df['year'].unique())
    
    plt.tight_layout()
    output_file = os.path.join(OUTPUT_DIR, "time_series_exports.png")
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()
    logger.info(f"Saved: {output_file}")


# ============================================================
# VISUALIZATION #4: Export Share Pie Chart
# ============================================================
def viz_export_share(engine, year: str = "2023"):
    """Pie chart showing export share by country."""
    query = f"""
    SELECT 
        reporter_iso as country,
        SUM(primary_value_usd) as export_value_usd
    FROM trade_flows
    WHERE flow_code = 'X' 
      AND partner_iso = 'RUS'
      AND EXTRACT(YEAR FROM period) = {year}
    GROUP BY reporter_iso
    ORDER BY export_value_usd DESC;
    """
    
    df = pd.read_sql(query, engine)
    if df.empty:
        logger.warning("No data for export share visualization.")
        return
    
    # Group small countries as "Others"
    top_n = 10
    df_top = df.head(top_n).copy()
    others_sum = df.iloc[top_n:]['export_value_usd'].sum()
    
    if others_sum > 0:
        others_row = pd.DataFrame({'country': ['Others'], 'export_value_usd': [others_sum]})
        df_top = pd.concat([df_top, others_row], ignore_index=True)
    
    plt.figure(figsize=(12, 8))
    colors = sns.color_palette("tab20", len(df_top))
    
    plt.pie(df_top['export_value_usd'], labels=df_top['country'], autopct='%1.1f%%',
            colors=colors, startangle=90, pctdistance=0.85)
    
    # Draw center circle for donut chart
    centre_circle = plt.Circle((0, 0), 0.60, fc='white')
    plt.gca().add_artist(centre_circle)
    
    plt.title(f"Export Share to Russia by Country ({year})", fontsize=16, pad=20)
    plt.tight_layout()
    
    output_file = os.path.join(OUTPUT_DIR, f"export_share_pie_{year}.png")
    plt.savefig(output_file, dpi=300)
    plt.close()
    logger.info(f"Saved: {output_file}")


# ============================================================
# EXPORT: Choropleth-Ready Data (Item #9 prep)
# ============================================================
def export_choropleth_data(engine, year: str = "2023"):
    """Export data in format ready for choropleth map tools."""
    query = f"""
    SELECT 
        reporter_iso as country_iso,
        SUM(primary_value_usd) as export_value_usd
    FROM trade_flows
    WHERE flow_code = 'X' 
      AND partner_iso = 'RUS'
      AND EXTRACT(YEAR FROM period) = {year}
    GROUP BY reporter_iso;
    """
    
    df = pd.read_sql(query, engine)
    output_file = os.path.join(OUTPUT_DIR, f"choropleth_data_{year}.csv")
    df.to_csv(output_file, index=False)
    logger.info(f"Choropleth data exported: {output_file}")


def main():
    parser = argparse.ArgumentParser(description="Trade Gap Visualizations")
    parser.add_argument('--year', default='2023', help='Year to visualize')
    parser.add_argument('--all', action='store_true', help='Generate all visualizations')
    parser.add_argument('--viz', choices=['top', 'hs', 'time', 'pie', 'choropleth'],
                        help='Specific visualization to generate')
    args = parser.parse_args()
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    try:
        engine = get_engine()
        
        if args.all or args.viz is None:
            # Generate all visualizations
            logger.info("Generating all visualizations...")
            viz_top_exporters(engine, args.year)
            viz_hs_sectoral(engine, args.year)
            viz_time_series(engine)
            viz_export_share(engine, args.year)
            export_choropleth_data(engine, args.year)
            logger.info("\nAll visualizations complete!")
        else:
            # Generate specific visualization
            viz_map = {
                'top': lambda: viz_top_exporters(engine, args.year),
                'hs': lambda: viz_hs_sectoral(engine, args.year),
                'time': lambda: viz_time_series(engine),
                'pie': lambda: viz_export_share(engine, args.year),
                'choropleth': lambda: export_choropleth_data(engine, args.year)
            }
            viz_map[args.viz]()
        
    except Exception as e:
        logger.error(f"Visualization Failed: {e}")


if __name__ == "__main__":
    main()

