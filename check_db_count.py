
import os
import sqlalchemy
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

db_url = os.getenv("DATABASE_URL")
if not db_url:
    print("❌ DATABASE_URL not set in .env")
    exit(1)

print(f"Connecting to database...")

try:
    engine = create_engine(db_url)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM trade_flows"))
        count = result.scalar()
        print(f"✅ Connection Successful!")
        print(f"📊 Total Rows in 'trade_flows': {count}")
        
        # Check a sample
        result = conn.execute(text("SELECT * FROM trade_flows LIMIT 1"))
        row = result.fetchone()
        if row:
            print(f"🔎 Sample Row: {row}")
        else:
            print("⚠️ Table exists but is empty.")

except Exception as e:
    print(f"❌ Connection Failed: {e}")
