# Installation

## Prerequisites

- Python 3.11+
- PostgreSQL 15+
- UN Comtrade API key (optional but recommended)

## Standard Installation

```bash
# Clone repository
git clone https://github.com/kagandms/trade_gap_analyzer.git
cd trade_gap_analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Environment Setup

Create a `.env` file:

```ini
COMTRADE_API_KEY=your_api_key_here
DATABASE_URL=postgresql://user:password@localhost:5432/trade_db
```

## Database Setup

```bash
# Using psql
psql -U postgres -d trade_db -f schema.sql
```

## Docker Installation

See [Docker Setup](docker.md) for containerized deployment.
