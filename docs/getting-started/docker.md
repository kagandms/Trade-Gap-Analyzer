# Docker Setup

## Quick Start

```bash
# Start PostgreSQL
docker-compose up -d db

# Run ETL
docker-compose up etl

# Run analysis
docker-compose --profile analysis up analysis
```

## Services

| Service | Description | Port |
|---------|-------------|------|
| `db` | PostgreSQL database | 5432 |
| `etl` | ETL pipeline | - |
| `analysis` | Gap analysis | - |
| `visualize` | Chart generation | - |

## Environment Variables

Set in `.env` file or pass directly:

```bash
POSTGRES_USER=tradegap
POSTGRES_PASSWORD=secret
POSTGRES_DB=trade_db
COMTRADE_API_KEY=your_key
```
