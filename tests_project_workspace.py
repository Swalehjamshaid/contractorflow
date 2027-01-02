"""Project-first workspace integration smoke test using a disposable SQLite DB.
Run after installing requirements: python tests_project_workspace.py
Never point this test at the production DATABASE_URL.
"""
import os, tempfile
from pathlib import Path
from fastapi.testclient import TestClient

DB = Path(tempfile.gettempdir()) / "contractorflow_project_workspace_test.db"
if DB.exists(): DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "local-test-only-secret"
os.environ["APP_ENV"] = "test"

import app as cf
from sqlalchemy import select

with cf.SessionLocal() as s:
    company = cf.Company(name="Workspace Test")
    s.add(company); s.flush()
    user = cf.User(company_id=company.id, email="workspace-test@example.com",
                   password_hash=cf.password_hash.hash("TestPass123!"),
                   role="owner_admin", verified=True, active=True, full_name="Test Owner")
    s.add(user); s.flush()
    project = cf.Project(company_id=company.id, name="Project Workspace Test",
                         budget=50000, status="active")
    s.add(project); s.commit(); pid = project.id

client = TestClient(cf.app)
r = client.post("/login", data={"email":"workspace-test@example.com", "password":"TestPass123!"}, follow_redirects=False)
assert r.status_code == 303, r.text

checks = [
    (f"/projects/{pid}/daily-logs", {"report_date":"2027-01-01", "work_done":"Foundation completed", "labor_hours":"8"}),
    (f"/projects/{pid}/change-orders", {"title":"Extra excavation", "amount":"500", "details":"Additional scope"}),
    (f"/projects/{pid}/expenses", {"category":"Materials", "amount":"100", "description":"Concrete"}),
    (f"/projects/{pid}/invoices", {"invoice_number":"PTEST-001", "amount":"1000"}),
]
for path, data in checks:
    response = client.post(path, data=data, follow_redirects=False)
    assert response.status_code == 303, (path, response.status_code, response.text)

# Project-first estimate, procurement and workforce registers.
register_checks = [
    ("estimate", {"title":"Concrete foundation", "category":"03 - Concrete", "quantity":"10", "unit":"CY", "unit_cost":"150"}),
    ("procurement", {"title":"Ready-mix concrete", "category":"Materials", "party":"ABC Supply", "reference":"PO-TEST-01", "quantity":"10", "unit":"CY", "unit_cost":"145", "status":"ordered"}),
    ("workforce", {"title":"Alex Worker", "category":"Carpenter", "party":"ABC Framing", "quantity":"8", "unit_cost":"35", "entry_date":"2027-01-01", "status":"submitted"}),
]
for entry_type, data in register_checks:
    response = client.post(f"/projects/{pid}/entries", data={"entry_type":entry_type, **data}, follow_redirects=False)
    assert response.status_code == 303, (entry_type, response.status_code, response.text)

with cf.SessionLocal() as s:
    invoice = s.scalar(select(cf.Invoice).where(cf.Invoice.invoice_number == "PTEST-001"))
    invoice_id = invoice.id
response = client.post(f"/projects/{pid}/payments", data={"invoice_id":invoice_id,"amount":"250","paid_date":"2027-01-01","method":"ACH"}, follow_redirects=False)
assert response.status_code == 303, response.text
legacy = client.get("/module/expenses", follow_redirects=False)
assert legacy.status_code == 303 and legacy.headers["location"].startswith("/dashboard"), legacy.text
page = client.get(f"/projects/{pid}")
assert page.status_code == 200, page.text[:1000]
for phrase in ["Project Workspace Test", "Foundation completed", "Extra excavation", "Materials", "PTEST-001", "Record payment", "Concrete foundation", "Ready-mix concrete", "Alex Worker", "Estimates, BOQ & customer proposals", "Materials & Procurement", "Workforce & Labour Entries"]:
    assert phrase in page.text, phrase
print("PASS: project-scoped logs, change orders, expenses, invoices, payments, estimates, procurement, workforce and workspace render")
