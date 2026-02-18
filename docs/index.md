# Trade Gap Analyzer

Welcome to the Trade Gap Analyzer documentation!

## Overview

Trade Gap Analyzer is a robust ETL and Analysis pipeline to detect **Trade Gaps** (discrepancies) between reported exports and mirror imports, primarily focusing on trade with Russia.

## Features

- **Mirror Statistics**: Fetches bilateral trade flows
- **Idempotency**: Delete-Write pattern for data integrity  
- **Data Validation**: Pydantic schemas for type checking
- **Exponential Backoff**: Smart retry for API rate limits
- **Checkpoint/Resume**: Continue interrupted pipelines
- **Multi-Period Analysis**: Year-over-year comparison
- **Interactive Dashboard**: Streamlit-based visualizations

## Quick Links

- [Installation Guide](getting-started/installation.md)
- [Quick Start](getting-started/quickstart.md)
- [API Reference](api/etl.md)

## Architecture

```mermaid
flowchart LR
    API[UN Comtrade API] --> ETL[etl.py]
    ETL --> DB[(PostgreSQL)]
    DB --> Analysis[analysis.py]
    DB --> Viz[visualize.py]
    DB --> Dashboard[dashboard.py]
```
