import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load credentials from .env
load_dotenv()

PROJECT_ID = os.getenv("SUPABASE_PROJECT_ID", "your_project_id")
PASSWORD = os.getenv("POSTGRES_PASSWORD", "your_password")
REGION_HOST = os.getenv("SUPABASE_REGION_HOST", "aws-0-eu-central-1.pooler.supabase.com")

# Connection Strings to Test
variants = [
    {
        "name": "Current (Transaction Pooler - 6543)",
        "url": f"postgresql://postgres.{PROJECT_ID}:{PASSWORD}@{REGION_HOST}:6543/postgres"
    },
    {
        "name": "Session Pooler (5432)",
        "url": f"postgresql://postgres.{PROJECT_ID}:{PASSWORD}@{REGION_HOST}:5432/postgres"
    },
    {
        "name": "Direct Connection (Standard)",
        "url": f"postgresql://postgres:{PASSWORD}@db.{PROJECT_ID}.supabase.co:5432/postgres"
    }
]

print(f"🔍 Testing {len(variants)} connection variants for project '{PROJECT_ID}'...\n")

success_url = None

for v in variants:
    print(f"👉 Testing: {v['name']}...")
    try:
        # Create engine with shorter timeout
        engine = create_engine(v['url'], connect_args={'connect_timeout': 5})
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            print(f"   ✅ SUCCESS! Connected successfully.")
            success_url = v['url']
            break # Stop at first success
    except Exception as e:
        err = str(e).split('\n')[0]
        print(f"   ❌ FAILED: {err}")

if success_url:
    print(f"\n✨ FOUND WORKING TEHNOLOGY: {success_url}")
else:
    print("\n💀 ALL ATTEMPTS FAILED. Check if Project is PAUSED or Password is changed.")
