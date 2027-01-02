from pathlib import Path
import app
from sqlalchemy import inspect


def test_ai_plan_table_is_created_additively():
    assert 'project_ai_plan_items' in inspect(app.engine).get_table_names()
    columns = {c['name'] for c in inspect(app.engine).get_columns('project_ai_plan_items')}
    assert {'company_id', 'project_id', 'parent_id', 'title', 'estimated_cost', 'subcontractor', 'linked_task_id', 'suggested_trade', 'dependency', 'duration_days', 'start_date', 'end_date'} <= columns


def test_groq_planner_routes_exist():
    paths = {r.path for r in app.app.routes}
    assert '/projects/{pid}/ai-plan/generate' in paths
    assert '/projects/{pid}/ai-plan/{plan_id}/approve' in paths
    assert '/projects/{pid}/ai-plan-items/{item_id}/assign' in paths
    assert '/projects/{pid}/ai-contract-delete-review' in paths
    assert '/projects/{pid}/contracts/{document_id}/delete-confirmed' in paths


def test_project_template_contains_ai_task_planner_and_contract_review():
    html = Path('templates/project_detail.html').read_text()
    assert 'Ask Groq to divide this task into stages and subtasks' in html
    assert 'Assign subcontractor / vendor' in html
    assert 'Timeline:' in html
    assert 'AI draft allowance total' in html
    assert 'Ask Groq to find a contract you want to remove' in html


def test_contract_delete_requires_exact_filename_confirmation():
    source = Path('app.py').read_text()
    assert "if confirm_filename.strip() != doc.filename" in source
    assert "Nothing was deleted." in source


def test_legacy_project_document_ids_are_compared_as_text():
    source = Path("app.py").read_text()
    assert "cast(ProjectDocument.company_id, String) == str(u.company_id)" in source
    assert "cast(ProjectDocument.project_id, String) == str(pid)" in source
    # Project deletion removes AI plan rows and legacy document rows before parent project deletion.
    assert "select(ProjectAIPlanItem)" in source
    assert "select(ProjectDocument)" in source


def test_ai_project_360_review_route_and_persistence_model():
    assert 'ai_project_reviews' in inspect(app.engine).get_table_names()
    paths = {r.path for r in app.app.routes}
    assert '/projects/{pid}/ai-360-review' in paths
    html = Path('templates/project_detail.html').read_text()
    assert 'AI Project 360' in html
    assert 'Generate / refresh AI 360 project review' in html
