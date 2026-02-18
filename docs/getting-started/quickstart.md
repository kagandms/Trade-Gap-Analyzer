# Quick Start

## Run ETL Pipeline

```bash
# Full pipeline run
python etl.py

# Resume from checkpoint
python etl.py --resume

# Debug mode
python etl.py --debug
```

## Run Analysis

```bash
# Multi-period comparison
python analysis.py

# Specific years
python analysis.py --years 2022 2023 2024
```

## Generate Visualizations

```bash
# All charts
python visualize.py --all

# Specific chart
python visualize.py --viz hs  # Sectoral breakdown
```

## Start Dashboard

```bash
streamlit run dashboard.py
```

Open http://localhost:8501 in your browser.
