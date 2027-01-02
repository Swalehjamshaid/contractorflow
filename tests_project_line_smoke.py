"""Basic project-line smoke test; run after installing requirements and setting DATABASE_URL to a disposable test DB.
This script is intentionally not run against a production Railway database.
"""
import os
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

# Set these before importing app in a disposable test environment.
_db = Path(tempfile.gettempdir()) / "contractorflow_project_line_smoke.db"
if _db.exists(): _db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ.setdefault("SECRET_KEY", "local-test-secret-change-me")
os.environ.setdefault("APP_ENV", "test")

import app as cf  # noqa: E402
from sqlalchemy import select  # noqa: E402

with cf.SessionLocal() as db:
    company = cf.Company(name="Smoke Test Company")
    db.add(company)
    db.flush()
    user = cf.User(company_id=company.id, email="smoke@example.com",
                   password_hash=cf.password_hash.hash("SmokeTest123!"),
                   role="owner_admin", verified=True, active=True,
                   full_name="Smoke Tester")
    db.add(user)
    db.flush()
    project = cf.Project(company_id=company.id, name="Smoke Test Project",
                         client="Test Client", budget=100000, status="active")
    db.add(project)
    db.commit()
    project_id = project.id

client = TestClient(cf.app)
response = client.post("/login", data={"email": "smoke@example.com", "password": "SmokeTest123!"},
                       follow_redirects=False)
assert response.status_code == 303
assert client.get("/dashboard").status_code == 200
assert client.get(f"/projects/{project_id}").status_code == 200
response = client.post(f"/projects/{project_id}/work-packages", data={
    "title": "Foundation", "subcontractor": "ABC Works", "contract_value": "50000",
    "budget_cost": "40000", "actual_cost": "30000", "progress": "75", "status": "in_progress"
}, follow_redirects=False)
assert response.status_code == 303
page = client.get(f"/projects/{project_id}")
assert page.status_code == 200
assert "ABC Works" in page.text and "$20,000" in page.text
response = client.post(f"/projects/{project_id}/work-packages/1/update", data={
    "actual_cost": "35000", "progress": "90", "status": "in_progress"
}, follow_redirects=False)
assert response.status_code == 303
page = client.get(f"/projects/{project_id}")
assert page.status_code == 200 and "$15,000" in page.text and "90%" in page.text
print("PASS: project-line smoke test")
