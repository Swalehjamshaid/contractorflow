"""Focused test for project-scoped estimate / BOQ / proposal workflow.
Uses a disposable SQLite database; never point this test at production."""
import os, tempfile
from pathlib import Path
from fastapi.testclient import TestClient

DB = Path(tempfile.gettempdir()) / "contractorflow_estimates_test.db"
if DB.exists(): DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["SECRET_KEY"] = "local-test-only-secret"
os.environ["APP_ENV"] = "test"

import app as cf
from sqlalchemy import select

with cf.SessionLocal() as s:
    company = cf.Company(name="Estimate Test Co")
    s.add(company); s.flush()
    user = cf.User(company_id=company.id, email="estimate-test@example.com",
        password_hash=cf.password_hash.hash("TestPass123!"), role="owner_admin",
        verified=True, active=True, full_name="Estimator")
    s.add(user); s.flush()
    project = cf.Project(company_id=company.id, name="Kitchen Remodel", client="Sample Customer", budget=25000)
    s.add(project); s.flush(); pid = project.id
    other_company = cf.Company(name="Other Tenant")
    s.add(other_company); s.flush()
    other_user = cf.User(company_id=other_company.id, email="other-estimate@example.com",
        password_hash=cf.password_hash.hash("TestPass123!"), role="owner_admin", verified=True, active=True)
    s.add(other_user); s.flush()
    other_project = cf.Project(company_id=other_company.id, name="Other Project")
    s.add(other_project); s.commit(); other_pid = other_project.id

client = TestClient(cf.app)
r = client.post("/login", data={"email":"estimate-test@example.com", "password":"TestPass123!"}, follow_redirects=False)
assert r.status_code == 303, r.text

r = client.post(f"/projects/{pid}/estimates", data={
    "title":"Kitchen Remodel Proposal", "contingency_pct":"5", "markup_pct":"15",
    "valid_until":"2027-02-01", "notes":"Includes installation; excludes permit fees."}, follow_redirects=False)
assert r.status_code == 303, r.text
with cf.SessionLocal() as s:
    estimate = s.scalar(select(cf.ProjectEstimate).where(cf.ProjectEstimate.project_id == pid))
    assert estimate is not None
    eid = estimate.id

r = client.post(f"/projects/{pid}/estimates/{eid}/lines", data={
    "description":"Cabinet supply and installation", "category":"materials", "cost_code":"06 40 00",
    "quantity":"10", "unit":"EA", "unit_cost":"1250"}, follow_redirects=False)
assert r.status_code == 303, r.text
r = client.post(f"/projects/{pid}/estimates/{eid}/lines", data={
    "description":"Installation labour", "category":"labor", "cost_code":"06 40 00",
    "quantity":"40", "unit":"HR", "unit_cost":"45"}, follow_redirects=False)
assert r.status_code == 303, r.text

page = client.get(f"/projects/{pid}")
assert page.status_code == 200, page.text[:1000]
for phrase in ["Kitchen Remodel Proposal", "Cabinet supply and installation", "Installation labour", "$14,300.00", "$17,267.25"]:
    assert phrase in page.text, phrase

proposal = client.get(f"/projects/{pid}/estimates/{eid}/print")
assert proposal.status_code == 200, proposal.text[:1000]
assert "Customer acceptance" in proposal.text

r = client.post(f"/projects/{pid}/estimates/{eid}/status", data={"status":"accepted"}, follow_redirects=False)
assert r.status_code == 303, r.text
r = client.post(f"/projects/{pid}/estimates/{eid}/lines", data={
    "description":"Attempt to edit accepted estimate", "category":"other", "quantity":"1", "unit":"EA", "unit_cost":"1"}, follow_redirects=False)
assert r.status_code == 400, r.text

# Cross-tenant access must not reveal another company's project estimate workspace.
r = client.get(f"/projects/{other_pid}")
assert r.status_code == 404, r.status_code
print("PASS: estimate creation, decimal BOQ lines, contingency/markup totals, printable proposal, status locking and tenant isolation")
