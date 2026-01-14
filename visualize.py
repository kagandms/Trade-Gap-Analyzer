import os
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

def visualize_trade_data():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        logger.error("DATABASE_URL not set.")
        return

    try:
        engine = create_engine(db_url)
        
        # Query: Top 15 Countries Exporting to Russia (Based on their own reports)
        query = """
        SELECT 
            reporter_iso as country,
            SUM(primary_value_usd) as export_value_usd
        FROM trade_flows
        WHERE flow_code = 'X' AND partner_iso = 'RUS'
        GROUP BY reporter_iso
        ORDER BY export_value_usd DESC
        LIMIT 15;
        """
        
        df = pd.read_sql(query, engine)
        
        if df.empty:
            logger.warning("No data to visualize.")
            return

        # Prepare Data for Plotting
        # Convert to Billions for readability
        df['export_value_billion'] = df['export_value_usd'] / 1e9

        # Visualization
        plt.figure(figsize=(14, 8))
        sns.set_theme(style="whitegrid")
        
        # Bar Chart
        ax = sns.barplot(
            x="export_value_billion", 
            y="country", 
            data=df, 
            palette="viridis",
            hue="country",
            legend=False
        )

        # Labels & Title
        plt.title("Top 15 Countries Exporting to Russia (2023)\n(Source: Reporting Countries' Mirror Data)", fontsize=16, pad=20)
        plt.xlabel("Reported Exports (Billions USD)", fontsize=12)
        plt.ylabel("Country", fontsize=12)
        
        # Add Value Labels to Bars
        for i in ax.containers:
            ax.bar_label(i, fmt='%.2f B$', padding=3)

        plt.tight_layout()
        
        # Ensure output directory exists
        output_dir = "analizciktilari"
        os.makedirs(output_dir, exist_ok=True)
        
        # Save Plot
        output_file = os.path.join(output_dir, "top_exporters_to_russia_2023.png")
        plt.savefig(output_file, dpi=300)
        logger.info(f"Visualization saved to: {output_file}")
        
    except Exception as e:
        logger.error(f"Visualization Failed: {e}")

if __name__ == "__main__":
    visualize_trade_data()
