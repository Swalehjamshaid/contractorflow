"""Disposable-SQLite integration tests for enterprise project controls.
Run: python tests_enterprise_controls.py
Never point this test at production DATABASE_URL.
"""
import os, tempfile
from pathlib import Path
from fastapi.testclient import TestClient

db_path = Path(tempfile.gettempdir()) / "contractorflow_enterprise_controls_test.db"
if db_path.exists():
    db_path.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
os.environ["SECRET_KEY"] = "local-test-only-secret"
os.environ["APP_ENV"] = "test"

import app as cf
from sqlalchemy import select

with cf.SessionLocal() as s:
    company = cf.Company(name="Controls Test Co")
    s.add(company); s.flush()
    user = cf.User(company_id=company.id, email="controls@example.test",
                   password_hash=cf.password_hash.hash("TestPass123!"),
                   role="owner_admin", verified=True, active=True, full_name="Test Admin")
    s.add(user); s.flush()
    project = cf.Project(company_id=company.id, name="Controls Test Project", budget=100000)
    s.add(project); s.commit()
    pid = project.id

client = TestClient(cf.app)
login = client.post("/login", data={"email":"controls@example.test","password":"TestPass123!"}, follow_redirects=False)
assert login.status_code == 303, login.text

for endpoint, payload in [
    (f"/projects/{pid}/milestones", {"title":"Substantial completion","due_date":"2027-09-30","owner":"PM"}),
    (f"/projects/{pid}/risks", {"title":"Long-lead materials","likelihood":"high","impact":"high","mitigation":"Early procurement"}),
    (f"/projects/{pid}/rfis", {"rfi_number":"RFI-T-001","subject":"Beam detail","question":"Confirm detail","due_date":"2027-02-01"}),
    (f"/projects/{pid}/inspections", {"title":"Foundation inspection","inspection_date":"2027-02-02","inspector":"QA","result":"scheduled"}),
    (f"/projects/{pid}/punch-items", {"title":"Repair finish","location":"Level 1","priority":"high","assigned_to":"Site team"}),
]:
    response = client.post(endpoint, data=payload, follow_redirects=False)
    assert response.status_code == 303, (endpoint, response.status_code, response.text)

page = client.get(f"/projects/{pid}/controls")
assert page.status_code == 200, page.text[:1000]
for phrase in ["Substantial completion","Long-lead materials","RFI-T-001","Foundation inspection","Repair finish","Project activity trail"]:
    assert phrase in page.text, phrase

with cf.SessionLocal() as s:
    assert s.scalar(select(cf.AuditEvent.id).where(cf.AuditEvent.project_id == pid)) is not None
    item = s.scalar(select(cf.PunchItem).where(cf.PunchItem.project_id == pid))
    item_id = item.id
updated = client.post(f"/projects/{pid}/punch-items/{item_id}/status", data={"status":"completed"}, follow_redirects=False)
assert updated.status_code == 303, updated.text

print("PASS: milestone, risk, RFI, inspection, punch-list, audit and status workflows")
