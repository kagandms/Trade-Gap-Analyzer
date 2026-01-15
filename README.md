# Trade Gap Analyzer

A robust ETL and Analysis pipeline to detect "Trade Gaps" (Discrepancies) between reported exports and mirror imports, primarily focusing on trade with Russia. This tool is useful for identifying potential grey trade or statistical anomalies.

## 🚀 Features

- **Mirror Statistics**: Fetches both "Direct" (Reporter -> Partner) and "Reverse" (Partner -> Reporter) trade flows.
- **Idempotency**: Uses a "Delete-Write" pattern to ensure data integrity and prevent duplicates when re-running pipelines.
- **Data Validation**: Implements `Pydantic` schemas to strictly validate incoming API data.
- **Automated Analysis**: Calculates trade gaps in USD and percentage terms.
- **Visualization**: Generates bar charts of top exporters.

## 🛠️ Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/kagandms/trade_gap_analyzer.git
    cd trade_gap_analyzer
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Setup**:
    Create a `.env` file (see `.env.example`):
    ```ini
    COMTRADE_API_KEY=your_api_key
    DATABASE_URL=postgresql://user:pass@localhost:5432/trade_db
    ```

## 📊 Usage

1.  **Run ETL Pipeline**:
    Fetches data from UN Comtrade and loads it into the database.
    ```bash
    python etl.py
    ```

2.  **Run Analysis**:
    Generates CSV reports in `analizciktilari/`.
    ```bash
    python analysis.py
    ```

3.  **Visualize**:
    Generates charts in `analizciktilari/`.
    ```bash
    python visualize.py
    ```

## ✅ Recent Improvements

- **Test Coverage**: Added robust unit tests (`test_etl.py`) covering the ETL pipeline and Data Validation logic.
- **Data Integrity**: Enforced `UNIQUE` constraints in `schema.sql` to prevent duplicate trade records at the database level.

## 🧪 Running Tests

```bash
python -m unittest test_etl.py
```
