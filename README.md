# 🌍 Trade Gap Analyzer (Elite Edition)

**Advanced ETL & Analysis Pipeline for UN Comtrade Data**
*Detecting hidden capital flights and trade discrepancies through Mirror Statistics.*

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Docker](https://img.shields.io/badge/Docker-Secured-green)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue)
![AsyncIO](https://img.shields.io/badge/AsyncIO-Powered-orange)

## 🚀 Key Features (v2.0 - Elite)

*   **⚡ High-Performance Async ETL:** Built with `aiohttp` & `asyncio` for concurrent API data fetching (5x-10x faster than synchronous pipelines).
*   **🛡️ Enterprise Security:** Docker container runs as non-root (`appuser`), secrets managed via `.env`, and strict input validation.
*   **💾 Atomic Idempotency:** Uses PostgreSQL `ON CONFLICT DO UPDATE` (Upsert) to ensure data integrity without downtime or locking issues.
*   **🧠 Smart Resilience:** Handles API rate limits (429) with exponential backoff and automatically rotates API keys on quota exhaustion.
*   **📊 Advanced Analytics:** Materialized views for instant "Trade Gap" reporting (Reporter vs Partner discrepancies).

## 🏗️ Architecture

1.  **Ingestion (Async):** Fetches trade data from UN Comtrade API (concurrently).
2.  **Validation:** `Pydantic` V2 enforces strict schema and type safety.
3.  **Storage:** PostgreSQL with optimized composite indexes and materialized views.
4.  **Analysis:** Pandas & SQL for calculating the "Gap" (e.g., Turkey says Export $1B -> Russia says Import $500M = $500M Gap).
py] --> DB
    end
    
    subgraph Output
        A --> CSV[CSV Reports]
        V --> PNG[Charts]
        V --> MAP[Choropleth Data]
    end
```

## 🚀 Features

| Feature | Description |
|---------|-------------|
| **Mirror Statistics** | Fetches bilateral trade flows (Country → Russia) |
| **Idempotency** | Delete-Write pattern ensures data integrity |
| **Data Validation** | Pydantic schemas for strict type checking |
| **Exponential Backoff** | Smart retry for API rate limits (10s→30s→60s) |
| **Checkpoint/Resume** | Continue interrupted pipelines with `--resume` |
| **Multi-Period Analysis** | Compare 2023 vs 2024 year-over-year |
| **Sectoral Breakdown** | HS-2 code analysis for product categories |
| **Structured Logging** | JSON logs + human-readable console |

## 🛠️ Installation

### Option 1: Docker (Recommended)

```bash
# Clone and run
git clone https://github.com/kagandms/trade_gap_analyzer.git
cd trade_gap_analyzer

# Configure environment
cp .env.example .env
# Edit .env with your API key

# Start services
docker-compose up -d db      # Start PostgreSQL
docker-compose up etl        # Run ETL pipeline
docker-compose --profile analysis up analysis  # Run analysis
```

### Option 2: Local Install

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies (Modern way with pyproject.toml)
pip install .

# Or if you want to edit code while running:
pip install -e .

# Configure environment
cp .env.example .env
```

## 📊 Usage

### ETL Pipeline

```bash
# Full run
python etl.py

# Resume from checkpoint
python etl.py --resume

# Debug logging
python etl.py --debug
```

### Analysis

```bash
# Multi-period comparison (default: 2023 vs 2024)
python analysis.py

# Specific years
python analysis.py --years 2022 2023 2024

# Single year only
python analysis.py --years 2023 --compare false
```

### Visualization

```bash
# Generate all visualizations
python visualize.py --all

# Specific chart
python visualize.py --viz hs     # HS-2 sectoral
python visualize.py --viz time   # Time-series trends
python visualize.py --viz pie    # Export share donut
```

## 📁 Output Files

| File | Description |
|------|-------------|
| `trade_gap_analysis_YYYY.csv` | Per-year trade gap report |
| `trade_gap_comparison_*.csv` | Year-over-year comparison |
| `top_exporters_to_russia_*.png` | Top 15 exporters bar chart |
| `hs_sectoral_breakdown_*.png` | Product category breakdown |
| `time_series_exports.png` | Multi-year trend lines |
| `export_share_pie_*.png` | Country share donut chart |
| `pipeline_stats.json` | ETL performance metrics |
| `no_data_countries.json` | Countries with zero data |

## 🧪 Running Tests

```bash
# Run all tests
python -m unittest test_etl -v

# With coverage (requires pytest-cov)
pytest test_etl.py --cov=etl --cov-report=term-missing
```

## 📈 Performance

- **228 countries** processed per period
- **~500,000 records** per full run
- **~20 minutes** for complete 2023+2024 fetch
- **Checkpoint every country** for resumability

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

## 📄 License

MIT License - See LICENSE file for details.
