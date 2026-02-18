
import os
import pandas as pd
import streamlit as st
import plotly.express as px
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Page config
st.set_page_config(
    page_title="Russia Trade Story (2021-2024)",
    page_icon="📉",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    :root {
        --app-bg: #ffffff; /* Clean White (Kurumsal Beyaz) */
        --sidebar-bg: #f5f5f5; /* Platinum Grey */
    }
    body, .stApp, [data-testid="stAppViewContainer"] {
        background-color: var(--app-bg);
    }
    [data-testid="stHeader"] {
        background-color: var(--app-bg);
    }
    [data-testid="stSidebar"] > div:first-child {
        background-color: var(--sidebar-bg);
    }
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #e74c3c;
        text-align: center;
        margin-bottom: 2rem;
    }
    .sub-header {
        font-size: 1.5rem;
        color: #333;
        text-align: center;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_engine():
    db_url = os.getenv("DATABASE_URL")
    return create_engine(db_url)

# Helper: HS Chapter Map
HS_CHAPTERS = {
    '27': 'Mineral Fuels & Oils', '71': 'Pearls & Precious Stones', '72': 'Iron & Steel',
    '84': 'Machinery & Reactors', '85': 'Electrical Machinery', '87': 'Vehicles',
    '10': 'Cereals', '31': 'Fertilizers', '44': 'Wood & Articles', '29': 'Organic Chemicals',
    '30': 'Pharmaceuticals', '39': 'Plastics', '76': 'Aluminum'
}
def get_hs_label(code):
    return HS_CHAPTERS.get(code, f"Chapter {code}")

def main():
    st.markdown('<h1 class="main-header">📉 Russia Trade Shift: The 4-Year Story</h1>', unsafe_allow_html=True)
    engine = get_engine()

    # ==============================================================================
    # 1. TOP 10 PARTNERS (2021 vs 2024)
    # ==============================================================================
    st.header("1. The Partner Shift: 2021 vs 2024")
    st.info("Comparison of Russia's Top 10 Trading Partners (Total Trade Volume) before and after.")

    col1, col2 = st.columns(2)

    def get_top_partners(year):
        # Total Trade = Exports to RUS (X) + Imports from RUS (M)
        # Note: In Mirror Data...
        # Rep's X to RUS = RUS Import
        # Rep's M from RUS = RUS Export
        # So sum(primary_value_usd) covers total interaction volume.
        query = f"""
        SELECT 
            reporter_iso,
            SUM(primary_value_usd) as total_vol
        FROM trade_flows
        WHERE EXTRACT(YEAR FROM period) = {year} 
          AND partner_iso = 'RUS'
        GROUP BY 1
        ORDER BY 2 DESC
        LIMIT 10
        """
        return pd.read_sql(query, engine)

    with col1:
        st.subheader("2021 (Pre-War)")
        df_2021 = get_top_partners(2021)
        if not df_2021.empty:
            df_2021['vol_bn'] = df_2021['total_vol'] / 1e9
            fig1 = px.bar(df_2021, x='vol_bn', y='reporter_iso', orientation='h', 
                          title="Top 10 Partners (2021)", 
                          color_discrete_sequence=['#3498db'],
                          text_auto='.1f') 
            fig1.update_traces(texttemplate='%{value:.1f}B') 
            fig1.update_layout(
                yaxis=dict(autorange="reversed"), 
                xaxis_title="Trade Volume (Billion USD)",
                xaxis=dict(showgrid=False),
                plot_bgcolor='rgba(0,0,0,0)'
            )
            st.plotly_chart(fig1, use_container_width=True)

    with col2:
        st.subheader("2024 (Current)")
        df_2024 = get_top_partners(2024)
        if not df_2024.empty:
            df_2024['vol_bn'] = df_2024['total_vol'] / 1e9
            fig2 = px.bar(df_2024, x='vol_bn', y='reporter_iso', orientation='h',
                          title="Top 10 Partners (2024)", 
                          color_discrete_sequence=['#e74c3c'],
                          text_auto='.1f')
            fig2.update_traces(texttemplate='%{value:.1f}B')
            fig2.update_layout(
                yaxis=dict(autorange="reversed"), 
                xaxis_title="Trade Volume (Billion USD)",
                xaxis=dict(showgrid=False),
                plot_bgcolor='rgba(0,0,0,0)'
            )
            st.plotly_chart(fig2, use_container_width=True)

    st.divider()

    # ==============================================================================
    # 2. PRODUCT TRENDS (IMPORTS & EXPORTS)
    # ==============================================================================
    st.header("2. What Russia Buys & Sells (Trends)")
    
    # Query for Sectoral Breakdown Over Time
    # Top 5 Sectors for clarity
    def get_sector_trend(flow_code):
        query = f"""
        WITH top_sectors AS (
            SELECT SUBSTRING(hs_code, 1, 2) as chapter
            FROM trade_flows
            WHERE partner_iso = 'RUS' AND flow_code = '{flow_code}'
            GROUP BY 1
            ORDER BY SUM(primary_value_usd) DESC
            LIMIT 5
        )
        SELECT 
            EXTRACT(YEAR FROM period) as year,
            SUBSTRING(hs_code, 1, 2) as chapter,
            SUM(primary_value_usd) as total_val
        FROM trade_flows
        WHERE partner_iso = 'RUS' AND flow_code = '{flow_code}'
          AND SUBSTRING(hs_code, 1, 2) IN (SELECT chapter FROM top_sectors)
        GROUP BY 1, 2
        ORDER BY 1, 3 DESC
        """
        return pd.read_sql(query, engine)

    tab1, tab2 = st.tabs(["🇷🇺 Russia's Imports (From World)", "🇷🇺 Russia's Exports (To World)"])

    with tab1:
        # Flow X (World exports TO Russia = Russia Imports)
        df_imp = get_sector_trend('X')
        if not df_imp.empty:
            df_imp['label'] = df_imp['chapter'].apply(get_hs_label)
            fig_imp = px.area(df_imp, x='year', y='total_val', color='label',
                              title="Russia's Import Structure Changes (Top 5 Sectors)",
                              labels={'total_val': 'Value (USD)', 'label': 'Product'})
            fig_imp.update_layout(xaxis=dict(tickmode='linear', dtick=1))
            st.plotly_chart(fig_imp, use_container_width=True)

    with tab2:
        # Flow M (World imports FROM Russia = Russia Exports)
        df_exp = get_sector_trend('M')
        if not df_exp.empty:
            df_exp['label'] = df_exp['chapter'].apply(get_hs_label)
            fig_exp = px.area(df_exp, x='year', y='total_val', color='label',
                              title="Russia's Export Structure Changes (Top 5 Sectors)",
                              labels={'total_val': 'Value (USD)', 'label': 'Product'})
            fig_exp.update_layout(xaxis=dict(tickmode='linear', dtick=1))
            st.plotly_chart(fig_exp, use_container_width=True)

    st.divider()

    # ==============================================================================
    # 3. WEST (EU+USA) vs RUSSIA TRADE
    # ==============================================================================
    st.header("3. Western Decoupling: EU & USA Focus")
    st.info("Total Trade Volume (Imports + Exports) between Russia and [USA + EU Member States] over 4 years.")

    # EU 27 + USA List
    WEST_ISO = (
        'USA', 'AUT', 'BEL', 'BGR', 'HRV', 'CYP', 'CZE', 'DNK', 'EST', 'FIN', 
        'FRA', 'DEU', 'GRC', 'HUN', 'IRL', 'ITA', 'LVA', 'LTU', 'LUX', 'MLT', 
        'NLD', 'POL', 'PRT', 'ROU', 'SVK', 'SVN', 'ESP', 'SWE'
    )
    west_tuple = str(WEST_ISO)

    query_west = f"""
    SELECT 
        EXTRACT(YEAR FROM period) as year,
        flow_code,
        SUM(primary_value_usd) as total_val
    FROM trade_flows
    WHERE partner_iso = 'RUS'
      AND reporter_iso IN {west_tuple}
    GROUP BY 1, 2
    ORDER BY 1
    """
    df_west = pd.read_sql(query_west, engine)

    if not df_west.empty:
        # Map flow codes to understandable names
        # Flow X (World Exp to Rus) -> Russia Imports
        # Flow M (World Imp from Rus) -> Russia Exports
        df_west['Type'] = df_west['flow_code'].map({'X': 'Russia Buys from West', 'M': 'Russia Sells to West'})
        
        fig_west = px.line(df_west, x='year', y='total_val', color='Type', markers=True,
                           title="Trade Volume: Russia vs (EU + USA)",
                           labels={'total_val': 'Volume ($)', 'year': 'Year'},
                           line_shape='spline')
        fig_west.update_layout(xaxis=dict(tickmode='linear', dtick=1))
        st.plotly_chart(fig_west, use_container_width=True)
    else:
        st.warning("No data found for Western trade analysis.")

if __name__ == "__main__":
    main()
