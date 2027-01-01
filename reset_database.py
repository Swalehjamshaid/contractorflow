"""Destructively reset ContractorFlow application tables.

This script is intentionally NOT run during application startup or deployment.
It drops only tables declared in app.Base.metadata, then recreates them.
Run manually from a Railway one-off shell after taking a database backup.
"""
import os
import sys

REQUIRED_CONFIRMATION = "DELETE_ALL_CONTRACTORFLOW_DATA"

if os.getenv("CONFIRM_DATABASE_RESET") != REQUIRED_CONFIRMATION:
    print("RESET ABORTED.")
    print("Set CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA to proceed.")
    sys.exit(2)

if not os.getenv("DATABASE_URL"):
    print("RESET ABORTED: DATABASE_URL is not configured.")
    sys.exit(2)

# Importing app loads the exact SQLAlchemy models used by the application.
from app import Base, engine  # noqa: E402

print("WARNING: This will permanently delete all ContractorFlow application data:")
print(", ".join(sorted(Base.metadata.tables.keys())))
answer = input("Type DELETE ALL CONTRACTORFLOW DATA to continue: ").strip()
if answer != "DELETE ALL CONTRACTORFLOW DATA":
    print("RESET CANCELLED. No tables were dropped by this script.")
    sys.exit(1)

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)
print("SUCCESS: ContractorFlow tables have been recreated empty.")
print("Next: register the first company owner through the application.")
