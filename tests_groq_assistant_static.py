"""Static acceptance checks for the universal Groq assistant; no live API key required."""
import ast
from pathlib import Path

ROOT = Path(__file__).parent


def test_app_compiles_and_has_single_model_gateway():
    source = (ROOT / 'app.py').read_text()
    tree = ast.parse(source)
    names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert '_groq_chat_completion' in names
    assert 'groq_universal_assistant' in names
    assert "GROQ_MODEL" in source
    assert "GROQ_API_KEY" in source


def test_assistant_is_authenticated_and_project_scoped():
    source = (ROOT / 'app.py').read_text()
    assert "user = require_user(request, s)" in source
    assert 'project_for(s, user, int(pid))' in source
    assert "'project_context': project_context" in source


def test_assistant_widget_is_present_on_authenticated_base_layout():
    template = (ROOT / 'templates' / 'base.html').read_text()
    assert 'cf-ai-launch' in template
    assert '/api/v1/ai/assistant' in template
    assert 'location.pathname' in template


def test_document_ai_uses_shared_groq_gateway():
    source = (ROOT / 'app.py').read_text()
    start = source.index('def _groq_document_summary(')
    end = source.index("@app.post('/projects/{pid}/estimates')", start)
    assert '_groq_chat_completion(' in source[start:end]
    assert 'api.groq.com' not in source[start:end]
