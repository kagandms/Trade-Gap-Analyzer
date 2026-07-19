import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

def main():
    load_dotenv()
    db_url = os.getenv("DATABASE_URL")
    
    if not db_url:
        print("Error: DATABASE_URL environment variable is missing.")
        sys.exit(1)

    print("Attempting to ping Supabase database to prevent pause...")
    try:
        # 5 saniyelik timeout ile motoru oluştur
        engine = create_engine(db_url, connect_args={'connect_timeout': 5})
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            
        if result == 1:
            print("SUCCESS: Database pinged successfully! Supabase pause timer reset.")
        else:
            print("WARNING: Connected but unexpected result.")
            
    except Exception as e:
        print(f"FAILED to connect to database: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
