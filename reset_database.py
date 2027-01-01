"""Explicitly erase and recreate ContractorFlow's application tables.

This script targets ONLY tables registered in app.Base.metadata. It does not
drop the Railway PostgreSQL service/database or unrelated tables.

Run manually ONCE from the ContractorFlow Railway service shell.
"""
import os
import sys

REQUIRED_ENV = "DELETE_ALL_CONTRACTORFLOW_DATA"
REQUIRED_INPUT = "DELETE ALL CONTRACTORFLOW DATA"

def main() -> int:
    if os.getenv("CONFIRM_DATABASE_RESET") != REQUIRED_ENV:
        print("ABORTED: set CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA")
        return 2
    if not os.getenv("DATABASE_URL"):
        print("ABORTED: DATABASE_URL is missing.")
        return 2

    from app import Base, engine
    from sqlalchemy import inspect, text

    tables = sorted(Base.metadata.tables.keys())
    if not tables:
        print("ABORTED: no ContractorFlow tables were found.")
        return 2

    print("\\nPERMANENT DATA DELETION WARNING")
    print("The following ContractorFlow tables will be dropped and recreated:")
    for table in tables:
        print(" - " + table)
    print("\\nDatabase target:", engine.url.render_as_string(hide_password=True))
    print("This will delete all existing company accounts, users, projects, tasks,")
    print("reports, change orders, invoices, payments and expenses in these tables.")
    if input('Type exactly "' + REQUIRED_INPUT + '" to continue: ').strip() != REQUIRED_INPUT:
        print("CANCELLED. No reset was performed.")
        return 1

    try:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        inspector = inspect(engine)
        missing = set(tables) - set(inspector.get_table_names())
        if missing:
            raise RuntimeError("Missing recreated tables: " + ", ".join(sorted(missing)))
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("\\nSUCCESS: ContractorFlow tables have been recreated empty.")
        print("Register a new company administrator at /register.")
        return 0
    except Exception as exc:
        print("RESET FAILED:", type(exc).__name__, str(exc))
        return 3

if __name__ == "__main__":
    raise SystemExit(main())
