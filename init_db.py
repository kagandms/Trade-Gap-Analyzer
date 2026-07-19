import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
db_url = os.getenv("DATABASE_URL")

variants = [
    {"name": "Direct", "url": db_url},
    {"name": "Pooler IPv4 (eu-west-1)", "url": db_url.replace("db.aoeheixnglhvjevcwqrr.supabase.co", "aws-0-eu-west-1.pooler.supabase.com").replace("postgres:Kagan", "postgres.aoeheixnglhvjevcwqrr:Kagan")},
    {"name": "Pooler IPv4 Port 6543", "url": db_url.replace("db.aoeheixnglhvjevcwqrr.supabase.co:5432", "aws-0-eu-west-1.pooler.supabase.com:6543").replace("postgres:Kagan", "postgres.aoeheixnglhvjevcwqrr:Kagan")}
]

conn = None
working_url = None

for v in variants:
    print(f"Trying {v['name']}...")
    try:
        tmp_conn = psycopg2.connect(v["url"], connect_timeout=5)
        with tmp_conn.cursor() as cur:
            cur.execute("SELECT 1")
        print(f"SUCCESS with {v['name']}!")
        conn = tmp_conn
        working_url = v["url"]
        break
    except Exception as e:
        print(f"Failed: {e}")

if not conn:
    print("Could not connect with any variant.")
    exit(1)

print("Applying schema...")
with open("schema.sql", "r") as f:
    sql = f.read()

with conn.cursor() as cur:
    cur.execute(sql)
conn.commit()
conn.close()
print("Schema successfully applied!")

# Update .env if a different URL worked
if working_url != db_url:
    with open(".env", "r") as f:
        env_content = f.read()
    env_content = env_content.replace(db_url, working_url)
    with open(".env", "w") as f:
        f.write(env_content)
    print("Updated .env with the working Pooler URL.")
