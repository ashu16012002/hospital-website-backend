
from sqlalchemy import create_engine, text
import urllib.parse
raw_password = "Laxmikant@123"
safe_password = urllib.parse.quote_plus(raw_password)
url = f"postgresql+psycopg2://postgres:{safe_password}@localhost:5432/fastapi_db"
engine = create_engine(url)
with engine.connect() as conn:
    conn.execute(text("ALTER TABLE admissions ALTER COLUMN nurse_id DROP NOT NULL"))
    conn.commit()
print("SCHEMA_FIXED")
