"""
Trade Gap Analyzer - Interactive Streamlit Dashboard
Item #8: Streamlit interaktif dashboard

Run with: streamlit run dashboard.py
"""

import os
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Page config
st.set_page_config(
    page_title="Trade Gap Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS - Kurumsal Beyaz Tema
st.markdown("""
<style>
    :root {
        --app-bg: #ffffff; /* Saf Beyaz - Kurumsal */
        --sidebar-bg: #fafafa; /* Açık Gri Beyaz */
        --text-primary: #1a1a2e; /* Koyu Lacivert */
        --text-secondary: #4a4a68; /* Gri Lacivert */
        --accent-blue: #0066cc; /* Kurumsal Mavi */
        --border-color: #e8e8e8; /* Açık Gri Border */
    }
    
    /* Ana Arka Plan */
    body, .stApp, [data-testid="stAppViewContainer"] {
        background-color: var(--app-bg) !important;
    }
    
    /* Header */
    [data-testid="stHeader"] {
        background-color: var(--app-bg) !important;
        border-bottom: 1px solid var(--border-color);
    }
    
    /* Sidebar */
    [data-testid="stSidebar"] > div:first-child {
        background-color: var(--sidebar-bg) !important;
        border-right: 1px solid var(--border-color);
    }
    
    /* Sidebar Yazıları */
    [data-testid="stSidebar"] * {
        color: var(--text-primary) !important;
    }
    
    /* Ana İçerik Yazıları */
    .stMarkdown, .stText, p, span, label {
        color: var(--text-primary) !important;
    }
    
    /* Başlıklar */
    h1, h2, h3, h4, h5, h6 {
        color: var(--text-primary) !important;
    }
    
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: var(--accent-blue) !important;
        text-align: center;
        margin-bottom: 1rem;
    }
    
    /* Metric Kartları - Kurumsal Beyaz Stil */
    [data-testid="stMetric"] {
        background: #ffffff !important;
        padding: 1.2rem;
        border-radius: 12px;
        border: 1px solid var(--border-color);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
    }
    [data-testid="stMetric"] label {
        color: var(--text-secondary) !important;
        font-weight: 500 !important;
        font-size: 0.9rem !important;
    }
    [data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: var(--accent-blue) !important;
        font-size: 1.8rem !important;
        font-weight: 700 !important;
    }
    [data-testid="stMetric"] [data-testid="stMetricLabel"] {
        color: var(--text-secondary) !important;
    }
    
    /* Expander */
    [data-testid="stExpander"] {
        background-color: #ffffff !important;
        border: 1px solid var(--border-color) !important;
        border-radius: 8px;
    }
    
    /* Selectbox ve Inputlar */
    [data-testid="stSelectbox"] > div,
    .stSelectbox > div > div {
        background-color: #ffffff !important;
        border-color: var(--border-color) !important;
    }
    
    /* Divider */
    hr {
        border-color: var(--border-color) !important;
    }
    
    /* Info ve Warning Kutuları */
    [data-testid="stAlert"] {
        background-color: #f8f9fa !important;
        border-left: 4px solid var(--accent-blue) !important;
    }
</style>
""", unsafe_allow_html=True)




# HS-2 Code Descriptions (Comprehensive)
HS2_NAMES = {
    '01': 'Live Animals', '02': 'Meat', '03': 'Fish & Seafood', '04': 'Dairy Products',
    '05': 'Animal Products', '06': 'Live Trees & Plants', '07': 'Vegetables', '08': 'Fruits & Nuts',
    '09': 'Coffee, Tea, Spices', '10': 'Cereals', '11': 'Milling Products', '12': 'Oil Seeds',
    '13': 'Lac, Gums, Resins', '14': 'Vegetable Plaiting', '15': 'Animal/Veg Fats & Oils',
    '16': 'Prep. of Meat/Fish', '17': 'Sugars', '18': 'Cocoa', '19': 'Cereal Preps',
    '20': 'Veg/Fruit Preps', '21': 'Misc. Edible Preps', '22': 'Beverages & Spirits',
    '23': 'Food Residues', '24': 'Tobacco', '25': 'Salt, Sulphur, Earths', '26': 'Ores, Slag, Ash',
    '27': 'Mineral Fuels & Oils', '28': 'Inorganic Chemicals', '29': 'Organic Chemicals',
    '30': 'Pharmaceuticals', '31': 'Fertilizers', '32': 'Tanning/Dyeing Extracts',
    '33': 'Essential Oils', '34': 'Soaps & Lubricants', '35': 'Albuminoids, Glues',
    '36': 'Explosives', '37': 'Photo Goods', '38': 'Misc. Chemical Products',
    '39': 'Plastics', '40': 'Rubber', '41': 'Raw Hides & Skins', '42': 'Leather Goods',
    '43': 'Furskins', '44': 'Wood', '45': 'Cork', '46': 'Manufactures of Straw',
    '47': 'Pulp of Wood', '48': 'Paper & Paperboard', '49': 'Books, Newspapers',
    '50': 'Silk', '51': 'Wool', '52': 'Cotton', '53': 'Vegetable Textile Fibers',
    '54': 'Man-made Filaments', '55': 'Man-made Staple Fibers', '56': 'Wadding & Felt',
    '57': 'Carpets', '58': 'Special Woven Fabrics', '59': 'Impregnated Fabrics',
    '60': 'Knitted Fabrics', '61': 'Apparel (Knitted)', '62': 'Apparel (Not Knitted)',
    '63': 'Made-up Textiles', '64': 'Footwear', '65': 'Headgear', '66': 'Umbrellas',
    '67': 'Feathers & Flowers', '68': 'Stone/Plaster Articles', '69': 'Ceramic Products',
    '70': 'Glass & Glassware', '71': 'Pearls, Stones, Metals', '72': 'Iron & Steel',
    '73': 'Articles of Iron/Steel', '74': 'Copper', '75': 'Nickel', '76': 'Aluminum',
    '78': 'Lead', '79': 'Zinc', '80': 'Tin', '81': 'Other Base Metals',
    '82': 'Tools & Cutlery', '83': 'Misc. Base Metal Arts', '84': 'Machinery & Mech. Appliances',
    '85': 'Electrical Machinery', '86': 'Railway/Tramway Locos', '87': 'Vehicles',
    '88': 'Aircraft', '89': 'Ships & Boats', '90': 'Optical/Precision Inst.',
    '91': 'Clocks & Watches', '92': 'Musical Instruments', '93': 'Arms & Ammunition',
    '94': 'Furniture & Bedding', '95': 'Toys & Games', '96': 'Misc. Manufactured Arts',
    '97': 'Works of Art'
}

def get_hs_desc(hs_code: str) -> str:
    """Get description for an HS code (using first 2 digits)."""
    if not hs_code:
        return "Unknown"
    
    # Extract chapter (first 2 digits)
    chapter = str(hs_code)[:2]
    
    # Get description
    desc = HS2_NAMES.get(chapter, f"Chapter {chapter}")
    
    # Return formatted string (e.g., "Nuclear Reactors (8401)")
    # For now, just return Chapter Name + Code to be specific but readable
    return f"{desc} ({hs_code})"


@st.cache_resource

def get_engine():
    """Create cached database connection."""
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        st.error("DATABASE_URL not set in environment")
        st.stop()
    return create_engine(db_url)


@st.cache_data(ttl=300)
def load_data(year: int):
    """Load trade data for a specific year."""
    engine = get_engine()
    query = f"""
    SELECT 
        reporter_iso,
        partner_iso,
        flow_code,
        SUBSTRING(hs_code, 1, 2) as hs2_code,
        SUM(primary_value_usd) as total_value
    FROM trade_flows
    WHERE EXTRACT(YEAR FROM period) = {year}
    GROUP BY reporter_iso, partner_iso, flow_code, SUBSTRING(hs_code, 1, 2)
    """
    return pd.read_sql(query, engine)


@st.cache_data(ttl=300)
def load_summary():
    """Load summary statistics."""
    engine = get_engine()
    query = """
    SELECT 
        EXTRACT(YEAR FROM period) as year,
        COUNT(*) as record_count,
        SUM(primary_value_usd) as total_value,
        COUNT(DISTINCT reporter_iso) as country_count
    FROM trade_flows
    GROUP BY EXTRACT(YEAR FROM period)
    ORDER BY year
    """
    return pd.read_sql(query, engine)


def main():
    # Header
    st.markdown('<h1 class="main-header">📊 Trade Gap Analyzer Dashboard</h1>', unsafe_allow_html=True)
    
    # Sidebar
    st.sidebar.title("🔧 Controls")
    
    try:
        summary = load_summary()
        available_years = sorted(summary['year'].unique().astype(int).tolist())
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        st.info("Make sure DATABASE_URL is set and the database is running.")
        return
    
    if not available_years:
        st.warning("No data available in database. Run ETL pipeline first.")
        return
    
    selected_year = st.sidebar.selectbox("Select Year", available_years, index=len(available_years)-1)
    
    # Load data
    with st.spinner("Loading data..."):
        df = load_data(selected_year)
    
    # === TOP METRICS ===
    st.subheader(f"📈 Overview ({selected_year})")
    
    col1, col2, col3, col4 = st.columns(4)
    
    exports_to_russia = df[(df['partner_iso'] == 'RUS') & (df['flow_code'] == 'X')]['total_value'].sum()
    # Mirror stat: Other countries' imports FROM Russia = Russia's exports TO world
    russia_exports = df[(df['partner_iso'] == 'RUS') & (df['flow_code'] == 'M')]['total_value'].sum()
    countries = df['reporter_iso'].nunique()
    records = len(df)
    
    col1.metric("World → Russia Exports", f"${exports_to_russia/1e9:.2f}B")
    col2.metric("Russia → World Exports", f"${russia_exports/1e9:.2f}B")
    col3.metric("Countries", countries)
    col4.metric("Records", f"{records:,}")
    
    st.divider()
    
    # === TWO COLUMNS ===
    left_col, right_col = st.columns(2)
    
    # --- LEFT: Top Exporters ---
    with left_col:
        st.subheader("🌍 Top Exporters to Russia")
        
        top_exporters = df[(df['partner_iso'] == 'RUS') & (df['flow_code'] == 'X')]\
            .groupby('reporter_iso')['total_value'].sum()\
            .sort_values(ascending=False).head(15)
        
        fig = px.bar(
            x=top_exporters.values / 1e9,
            y=top_exporters.index,
            orientation='h',
            labels={'x': 'Exports (Billion USD)', 'y': 'Country'},
            color=top_exporters.values,
            color_continuous_scale='Viridis'
        )
        fig.update_layout(height=400, showlegend=False, coloraxis_showscale=False)
        st.plotly_chart(fig, use_container_width=True)
    
    # --- RIGHT: Sectoral Breakdown ---
    with right_col:
        st.subheader("🏭 Sectoral Breakdown (HS-2)")
        
        sectors = df[(df['partner_iso'] == 'RUS') & (df['flow_code'] == 'X')]\
            .groupby('hs2_code')['total_value'].sum()\
            .sort_values(ascending=False).head(10)
        
        sectors.index = sectors.index.map(lambda x: HS2_NAMES.get(x, x))
        
        fig = px.pie(
            values=sectors.values,
            names=sectors.index,
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    
    st.divider()
    
    # === YEAR COMPARISON ===
    if len(available_years) >= 2:
        st.subheader("📅 Year-over-Year Comparison")
        
        yoy_data = []
        for year in available_years:
            year_df = load_data(year)
            total = year_df[(year_df['partner_iso'] == 'RUS') & (year_df['flow_code'] == 'X')]['total_value'].sum()
            yoy_data.append({'year': year, 'exports': total / 1e9})
        
        yoy_df = pd.DataFrame(yoy_data)
        
        fig = px.line(
            yoy_df, x='year', y='exports',
            markers=True,
            labels={'year': 'Year', 'exports': 'Exports to Russia (Billion USD)'}
        )
        fig.update_traces(line_width=3, marker_size=10)
        fig.update_layout(height=300)
    # === THE FATE OF TOP 10 PRODUCTS ===
    st.divider()
    st.subheader("🔮 The Fate of Top 10 Products (2021-2024)")
    st.info("Tracking the volume of the top 10 products (by 2021 Import volume) across the war years.")
    
    try:
        @st.cache_data(ttl=300)
        def load_top10_fate():
            engine = get_engine()
            query = """
            WITH top_2021 AS (
                SELECT hs_code
                FROM trade_flows
                WHERE partner_iso = 'RUS' 
                AND flow_code = 'X'
                AND period >= '2021-01-01' AND period <= '2021-12-31'
                GROUP BY hs_code
                ORDER BY SUM(primary_value_usd) DESC
                LIMIT 10
            )
            SELECT 
                EXTRACT(YEAR FROM period) as year,
                hs_code,
                SUM(primary_value_usd) as total_value
            FROM trade_flows
            WHERE hs_code IN (SELECT hs_code FROM top_2021)
            AND partner_iso = 'RUS'
            AND flow_code = 'X'
            GROUP BY 1, 2
            ORDER BY 1, 3 DESC
            """
            return pd.read_sql(query, engine)

        fate_df = load_top10_fate()
        
        if not fate_df.empty:
            # Enriched Label
            fate_df['label'] = fate_df['hs_code'].apply(get_hs_desc)
            
            # Create Stacked Area Chart
            fig_fate = px.area(
                fate_df, 
                x="year", 
                y="total_value", 
                color="label",
                title="Volume Change of 2021's Top 10 Products",
                labels={"total_value": "Trade Value (USD)", "year": "Year", "label": "Product Group"},
                groupnorm=None
            )
            fig_fate.update_layout(xaxis=dict(tickmode='linear', tick0=2021, dtick=1))
            st.plotly_chart(fig_fate, use_container_width=True)
        else:
            st.warning("No data available for Top 10 analysis.")
            
    except Exception as e:
        st.error(f"Could not load Top 10 analysis: {e}")

    # === THE NEW GEOGRAPHY OF TRADE ===
    st.divider()
    st.subheader("🌐 The New Geography of Trade (West vs. Global South)")
    st.info("Comparing trade volumes of 'Sanctioning West' vs. 'Global South/East' partners.")

    try:
        @st.cache_data(ttl=300)
        def load_geography_shift():
            engine = get_engine()
            query = """
            SELECT 
                EXTRACT(YEAR FROM period) as year,
                CASE 
                    WHEN reporter_iso IN ('USA', 'GBR', 'DEU', 'FRA', 'ITA', 'CAN', 'JPN', 'AUS', 'KOR', 'POL', 'NLD') THEN 'West (Sanctioning)'
                    ELSE 'Global South / East'
                END as bloc,
                SUM(primary_value_usd) as total_value
            FROM trade_flows
            WHERE partner_iso = 'RUS' AND flow_code = 'X'
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
            return pd.read_sql(query, engine)

        geo_df = load_geography_shift()

        if not geo_df.empty:
            fig_geo = px.bar(
                geo_df, 
                x="year", 
                y="total_value", 
                color="bloc", 
                barmode="group",
                title="Trade Shift: West vs. Global South",
                labels={"total_value": "Export Volume ($)", "bloc": "Economic Bloc"},
                color_discrete_map={"West (Sanctioning)": "#EF553B", "Global South / East": "#00CC96"}
            )
            st.plotly_chart(fig_geo, use_container_width=True)
        else:
            st.warning("No data available for Geography analysis.")
            
    except Exception as e:
        st.error(f"Could not load Geography analysis: {e}")

    # === THE INFLECTION POINT (MONTHLY TREND) ===
    st.divider()
    st.subheader("📉 The Inflection Point (Monthly Trend)")
    st.info("Visualizing the timeline of trade: specifically limiting the impact of Feb 2022.")

    try:
        @st.cache_data(ttl=300)
        def load_monthly_trend():
            engine = get_engine()
            query = """
            SELECT 
                period,
                SUM(primary_value_usd) as total_value
            FROM trade_flows
            WHERE partner_iso = 'RUS' AND flow_code = 'X'
            GROUP BY 1
            ORDER BY 1
            """
            return pd.read_sql(query, engine)

        trend_df = load_monthly_trend()
        
        if not trend_df.empty:
            # Convert to billion USD for readability
            trend_df['value_billion'] = trend_df['total_value'] / 1e9
            
            fig_trend = px.line(
                trend_df, 
                x="period", 
                y="value_billion", 
                title="Global Exports to Russia: The War Effect (Monthly)",
                labels={"value_billion": "Exports ($ Billion)", "period": "Date"},
                markers=True
            )
            
            # Highlight Feb 2022
            fig_trend.add_vline(x="2022-02-01", line_width=2, line_dash="dash", line_color="red")
            fig_trend.add_annotation(
                x="2022-02-01", y=trend_df['value_billion'].max(),
                text="Invasion Started",
                showarrow=True,
                arrowhead=1
            )
            
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.warning("No data available for Trend analysis.")
            
    except Exception as e:
        st.error(f"Could not load Trend analysis: {e}")
    
    # === DATA TABLE ===
    st.subheader("📋 Raw Data Explorer")
    
    with st.expander("Show raw data"):
        st.dataframe(df.head(1000), use_container_width=True)
        
        csv = df.to_csv(index=False)
        st.download_button(
            label="Download CSV",
            data=csv,
            file_name=f"trade_data_{selected_year}.csv",
            mime="text/csv"
        )
    
    # Footer
    st.divider()
    st.caption("Data source: UN Comtrade API | Dashboard powered by Streamlit")


if __name__ == "__main__":
    main()
