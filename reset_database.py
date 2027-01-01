"""DESTRUCTIVE: reset only ContractorFlow-owned tables in the configured PostgreSQL database."""
import os
from pathlib import Path
from sqlalchemy import create_engine, text

CONFIRM = "I UNDERSTAND THIS DELETES ALL CONTRACTORFLOW DATA"
if os.getenv("ALLOW_DESTRUCTIVE_DB_RESET", "").lower() != "true" or os.getenv("RESET_DATABASE_CONFIRM", "") != CONFIRM:
    raise SystemExit("Reset refused. Set ALLOW_DESTRUCTIVE_DB_RESET=true and RESET_DATABASE_CONFIRM exactly to: " + CONFIRM)
url=os.getenv("DATABASE_URL", "").strip()
if not url: raise SystemExit("DATABASE_URL is missing.")
if url.startswith("postgres://"): url=url.replace("postgres://", "postgresql+psycopg://", 1)
elif url.startswith("postgresql://") and "+psycopg" not in url: url=url.replace("postgresql://", "postgresql+psycopg://", 1)
if not url.startswith("postgresql+psycopg://"): raise SystemExit("Refusing reset: only PostgreSQL is allowed.")
# Guard against accidentally pointing at a production database unless the exact token is present.
tables=["ai_activity","project_documents","payments","change_orders","audit_log","approvals","progress_updates","evidence","customer_invoices","bills","materials","tasks","vendors","projects","users","companies"]
engine=create_engine(url,pool_pre_ping=True)
with engine.begin() as conn:
    for table in tables: conn.execute(text(f'DROP TABLE IF EXISTS public."{table}" CASCADE'))
    schema=(Path(__file__).parent/"schema.sql").read_text()
    for statement in schema.split(";"):
        if statement.strip(): conn.execute(text(statement))
print("ContractorFlow reset complete: old app tables removed and fresh schema created.")
