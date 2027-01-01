"""One-time destructive reset for a dedicated ContractorFlow PostgreSQL database.

WARNING: drops EVERYTHING in PostgreSQL schema public, including tables, data,
views, sequences and functions. Do not use on a shared database.
"""
import os
from pathlib import Path
from sqlalchemy import create_engine, text

EXPECTED = "ERASE ALL RAILWAY DATA"
url = os.getenv("DATABASE_URL", "").strip()
if not url:
    raise SystemExit("DATABASE_URL is missing; refusing to reset anything.")
if url.startswith("postgres://"):
    url = url.replace("postgres://", "postgresql+psycopg://", 1)
elif url.startswith("postgresql://") and "+psycopg" not in url:
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)
if not url.startswith("postgresql+psycopg://"):
    raise SystemExit("This reset is only for Railway PostgreSQL. SQLite/local databases are refused.")
if os.getenv("ALLOW_DESTRUCTIVE_DB_RESET", "").lower() != "true" or os.getenv("RESET_DATABASE_CONFIRM", "") != EXPECTED:
    raise SystemExit("Reset blocked. Set ALLOW_DESTRUCTIVE_DB_RESET=true and RESET_DATABASE_CONFIRM exactly to: " + EXPECTED)

engine = create_engine(url, pool_pre_ping=True)
schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
with engine.begin() as conn:
    conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
    conn.execute(text("CREATE SCHEMA public"))
    # Restore standard public-schema access for the Railway database owner.
    conn.execute(text("GRANT ALL ON SCHEMA public TO CURRENT_USER"))
    for statement in schema.split(";"):
        statement = statement.strip()
        if statement and not statement.startswith("--"):
            conn.execute(text(statement))
engine.dispose()
print("RESET COMPLETE: public schema erased and ContractorFlow tables recreated.")
print("Remove ALLOW_DESTRUCTIVE_DB_RESET and RESET_DATABASE_CONFIRM from Railway immediately.")
