from pathlib import Path


def test_project_delete_route_covers_every_project_scoped_model():
    source = Path(__file__).with_name('app.py').read_text(encoding='utf-8')
    route = source.split("@app.post('/projects/{pid}/delete')", 1)[1].split("# Workspace modules", 1)[0]
    required = [
        'ProjectAIPlanItem', 'ProjectDocument', 'ProjectMilestone', 'ProjectRisk',
        'ProjectRFI', 'ProjectInspection', 'PunchItem', 'Task', 'WorkPackage',
        'DailyReport', 'ChangeOrder', 'Expense', 'Invoice', 'ProjectEntry',
        'ProjectEstimate', 'EstimateLine', 'AuditEvent', 'Payment',
    ]
    for model in required:
        assert model in route, f'{model} is not handled by project deletion'
    assert 's.rollback()' in route
    assert 's.commit()' in route
    assert "confirm_name.strip() != p.name" in route


def test_project_delete_is_company_scoped():
    source = Path(__file__).with_name('app.py').read_text(encoding='utf-8')
    route = source.split("@app.post('/projects/{pid}/delete')", 1)[1].split("# Workspace modules", 1)[0]
    assert 'model.company_id == u.company_id' in route
    assert "return RedirectResponse('/dashboard?deleted=1', 303)" in route
