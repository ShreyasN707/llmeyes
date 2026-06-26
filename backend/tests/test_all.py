"""
Tests for the Git Service, Analyzer, and Suggestion Engine.
Uses a temporary Git repository for realistic testing.
"""

import os
import tempfile
import shutil
import pytest
from git import Repo

from backend.git_service import GitService
from backend.analyzer import CodeAnalyzer
from backend.suggestion_engine import SuggestionEngine


@pytest.fixture
def temp_repo():
    """Create a temporary Git repository with sample files for testing."""
    tmp = tempfile.mkdtemp(prefix="devsuggestions_test_")
    repo = Repo.init(tmp)

    # Create sample Python file (with missing docs)
    py_file = os.path.join(tmp, "calculator.py")
    with open(py_file, "w") as f:
        f.write('''
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

class Calculator:
    def multiply(self, a, b):
        return a * b

    def divide(self, a, b):
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b
''')

    # Create a large file
    big_file = os.path.join(tmp, "big_module.py")
    with open(big_file, "w") as f:
        f.write("# Big module\n" * 400)

    # Create a file with TODO
    todo_file = os.path.join(tmp, "utils.py")
    with open(todo_file, "w") as f:
        f.write('"""Utils module."""\n\n# TODO: refactor this function\ndef helper():\n    """Helper."""\n    pass\n')

    # Create README
    readme = os.path.join(tmp, "README.md")
    with open(readme, "w") as f:
        f.write("# Test Project\n\nA simple test project.\n")

    # Create requirements.txt with unpinned deps
    reqs = os.path.join(tmp, "requirements.txt")
    with open(reqs, "w") as f:
        f.write("flask\nrequests>=2.0\npytest==8.0.0\n")

    # Create a JS file
    js_file = os.path.join(tmp, "app.js")
    with open(js_file, "w") as f:
        f.write('function fetchData(url) {\n  return fetch(url);\n}\n\nconst processResult = (data) => {\n  document.innerHTML = data;\n  return data;\n};\n')

    # Stage and commit everything
    repo.index.add([
        "calculator.py", "big_module.py", "utils.py",
        "README.md", "requirements.txt", "app.js",
    ])
    repo.index.commit("Initial commit")

    yield tmp, repo

    shutil.rmtree(tmp, ignore_errors=True)


# ─── Git Service Tests ───────────────────────────────

class TestGitService:
    def test_connect_valid_repo(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        info = service.connect(tmp)
        assert info["name"] == os.path.basename(tmp)
        assert service.is_connected()

    def test_connect_invalid_path(self):
        service = GitService()
        with pytest.raises(FileNotFoundError):
            service.connect("/nonexistent/path")

    def test_connect_non_git_dir(self):
        tmp = tempfile.mkdtemp()
        service = GitService()
        try:
            with pytest.raises(ValueError):
                service.connect(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_get_repo_info(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        service.connect(tmp)
        info = service.get_repo_info()
        assert "branches" in info
        assert "recent_commits" in info
        assert info["total_files"] > 0
        assert info["total_commits"] >= 1

    def test_get_files(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        service.connect(tmp)
        files = service.get_files()
        names = [f["name"] for f in files]
        assert "calculator.py" in names
        assert "README.md" in names

    def test_get_file_content(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        service.connect(tmp)
        content = service.get_file_content("calculator.py")
        assert "def add" in content

    def test_get_file_content_not_found(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        service.connect(tmp)
        with pytest.raises(FileNotFoundError):
            service.get_file_content("nonexistent.py")

    def test_get_file_history(self, temp_repo):
        tmp, _ = temp_repo
        service = GitService()
        service.connect(tmp)
        history = service.get_file_history("calculator.py")
        assert len(history) >= 1
        assert history[0]["message"] == "Initial commit"


# ─── Analyzer Tests ──────────────────────────────────

class TestCodeAnalyzer:
    def test_analyze_all(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        assert "summary" in results
        assert "missing_docs" in results
        assert "large_files" in results
        assert results["summary"]["total_files_analyzed"] > 0

    def test_find_missing_docs(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        missing = results["missing_docs"]
        files_with_issues = [m["file"] for m in missing]
        assert "calculator.py" in files_with_issues

    def test_find_large_files(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        large = results["large_files"]
        large_names = [l["file"] for l in large]
        assert "big_module.py" in large_names

    def test_readme_analysis(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        readme = results["readme_analysis"]
        assert readme["exists"] is True
        assert len(readme["issues"]) > 0  # Should find missing sections

    def test_dependency_analysis(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        deps = results["dependency_analysis"]
        assert "requirements.txt" in deps["dependency_files"]
        # Should find unpinned deps
        assert deps["issues_count"] > 0

    def test_code_quality(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        quality = results["code_quality"]
        todo_files = [q["file"] for q in quality]
        assert "utils.py" in todo_files

    def test_missing_tests(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        results = analyzer.analyze_all()
        missing = results["missing_tests"]
        assert len(missing) > 0


# ─── Suggestion Engine Tests ─────────────────────────

class TestSuggestionEngine:
    def test_generate_suggestions(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        analysis = analyzer.analyze_all()
        engine = SuggestionEngine(tmp)
        suggestions = engine.generate_suggestions(analysis)
        assert len(suggestions) > 0
        assert all("id" in s for s in suggestions)
        assert all("severity" in s for s in suggestions)

    def test_suggestion_ids_unique(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        analysis = analyzer.analyze_all()
        engine = SuggestionEngine(tmp)
        suggestions = engine.generate_suggestions(analysis)
        ids = [s["id"] for s in suggestions]
        assert len(ids) == len(set(ids))

    def test_generate_draft_change(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        analysis = analyzer.analyze_all()
        engine = SuggestionEngine(tmp)
        suggestions = engine.generate_suggestions(analysis)
        # Find a missing_docs suggestion
        doc_sug = next((s for s in suggestions if s["category"] == "missing_docs"), None)
        if doc_sug:
            draft = engine.generate_draft_change(doc_sug["id"], suggestions)
            assert draft is not None
            assert "file" in draft
            assert "modified" in draft

    def test_generate_test_draft(self, temp_repo):
        tmp, repo = temp_repo
        analyzer = CodeAnalyzer(repo, tmp)
        analysis = analyzer.analyze_all()
        engine = SuggestionEngine(tmp)
        suggestions = engine.generate_suggestions(analysis)
        test_sug = next((s for s in suggestions if s["category"] == "missing_tests"), None)
        if test_sug:
            draft = engine.generate_draft_change(test_sug["id"], suggestions)
            assert draft is not None
            assert "test_" in draft.get("file", "")

    def test_nonexistent_suggestion(self, temp_repo):
        tmp, repo = temp_repo
        engine = SuggestionEngine(tmp)
        draft = engine.generate_draft_change("FAKE-999", [])
        assert draft is None


# ─── API Tests ───────────────────────────────────────

class TestAPI:
    """Tests for FastAPI endpoints using TestClient."""

    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from backend.main import app
        return TestClient(app)

    def test_health(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"

    def test_connect_invalid(self, client):
        resp = client.post("/api/connect", json={"path": "/nonexistent"})
        assert resp.status_code == 404

    def test_connect_valid(self, client, temp_repo):
        tmp, _ = temp_repo
        resp = client.post("/api/connect", json={"path": tmp})
        assert resp.status_code == 200
        assert resp.json()["status"] == "connected"

    def test_repo_info(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        resp = client.get("/api/repo/info")
        assert resp.status_code == 200
        assert "branches" in resp.json()

    def test_files(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        resp = client.get("/api/files")
        assert resp.status_code == 200
        assert resp.json()["total"] > 0

    def test_analyze(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        resp = client.get("/api/analyze")
        assert resp.status_code == 200
        assert "summary" in resp.json()

    def test_suggestions(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        client.get("/api/analyze")
        resp = client.get("/api/suggestions")
        assert resp.status_code == 200
        assert resp.json()["total"] > 0

    def test_generate_change(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        client.get("/api/analyze")
        sug_resp = client.get("/api/suggestions")
        suggestions = sug_resp.json()["suggestions"]
        if suggestions:
            resp = client.post("/api/generate-change", json={"suggestion_id": suggestions[0]["id"]})
            assert resp.status_code == 200

    def test_apply_change(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        client.get("/api/analyze")
        sug_resp = client.get("/api/suggestions")
        suggestions = sug_resp.json()["suggestions"]
        if suggestions:
            resp = client.post("/api/apply-change", json={"suggestion_id": suggestions[0]["id"]})
            assert resp.status_code == 200
            assert resp.json()["status"] == "applied"

    def test_stats(self, client, temp_repo):
        tmp, _ = temp_repo
        client.post("/api/connect", json={"path": tmp})
        resp = client.get("/api/stats")
        assert resp.status_code == 200
        assert "connected" in resp.json()
