"""One-time destructive reset of the Railway PostgreSQL public schema.

This removes ALL objects and records in public (including old login accounts),
then recreates the tables declared by the current ContractorFlow models.
It is never called by app startup or Railway deployment automatically.
Run from the ContractorFlow service shell with the intended DATABASE_URL.
"""
import os
import sys

CONFIRMATION = "ERASE ALL RAILWAY DATA"
if os.getenv("CONFIRM_DATABASE_RESET") != CONFIRMATION:
    print("RESET ABORTED: set CONFIRM_DATABASE_RESET=ERASE ALL RAILWAY DATA")
    sys.exit(2)
if not os.getenv("DATABASE_URL"):
    print("RESET ABORTED: DATABASE_URL is missing.")
    sys.exit(2)

# Import current models and engine. Startup create_all is harmless; schema is
# dropped immediately below and recreated from this same metadata afterwards.
from app import Base, engine  # noqa: E402
from sqlalchemy import text

with engine.connect() as conn:
    db_name = conn.execute(text("SELECT current_database()")).scalar_one()
    db_user = conn.execute(text("SELECT current_user")).scalar_one()
    db_host = conn.execute(text("SELECT COALESCE(inet_server_addr()::text, 'local socket')")).scalar_one()
    print(f"TARGET DATABASE: {db_name} | USER: {db_user} | SERVER: {db_host}")
    print("THIS WILL DELETE EVERY TABLE, VIEW, SEQUENCE AND OTHER OBJECT IN public,")
    print("INCLUDING ALL EXISTING USERS, PASSWORD HASHES, COMPANIES AND PROJECT DATA.")
    typed = input(f"Type '{CONFIRMATION}' to permanently continue: ").strip()
    if typed != CONFIRMATION:
        print("RESET CANCELLED. No schema objects were intentionally removed.")
        sys.exit(1)
    conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
    conn.execute(text("CREATE SCHEMA public"))
    conn.execute(text("GRANT ALL ON SCHEMA public TO CURRENT_USER"))
    conn.execute(text("GRANT USAGE ON SCHEMA public TO PUBLIC"))
    conn.commit()

Base.metadata.create_all(bind=engine)
print("SUCCESS: public schema recreated with empty ContractorFlow tables.")
print("All old login accounts are gone. Every user must register and verify again.")
print("Remove CONFIRM_DATABASE_RESET from Railway variables after this one-time run.")
