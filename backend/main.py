"""
DevSuggestions API — Main FastAPI Application
AI-powered developer suggestions platform that analyzes Git repositories
and generates actionable code improvement recommendations.
"""

import os
import json
import traceback
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

from backend.git_service import GitService
from backend.analyzer import CodeAnalyzer
from backend.suggestion_engine import SuggestionEngine


# ─── App Setup ────────────────────────────────────────────────────

app = FastAPI(
    title="DevSuggestions API",
    description="AI-powered developer suggestions for Git repositories",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount frontend static files
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


# ─── Global State ─────────────────────────────────────────────────

git_service = GitService()
suggestion_cache = {
    "analysis": None,
    "suggestions": [],
    "applied_changes": [],
    "rejected_changes": [],
}


# ─── Pydantic Models ─────────────────────────────────────────────

class ConnectRequest(BaseModel):
    path: str

class ConnectUrlRequest(BaseModel):
    url: str

class GenerateChangeRequest(BaseModel):
    suggestion_id: str

class ChangeActionRequest(BaseModel):
    suggestion_id: str
    file_path: Optional[str] = None


# ─── Routes ───────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the frontend dashboard."""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return HTMLResponse("<h1>DevSuggestions API</h1><p>Frontend not found.</p>")


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "connected": git_service.is_connected(),
        "repo_path": git_service.repo_path,
    }


@app.post("/api/connect")
async def connect_repo(req: ConnectRequest):
    """Connect to a local Git repository."""
    try:
        info = git_service.connect(req.path)
        # Clear cache on new connection
        suggestion_cache["analysis"] = None
        suggestion_cache["suggestions"] = []
        suggestion_cache["applied_changes"] = []
        suggestion_cache["rejected_changes"] = []
        return {"status": "connected", "repo": info}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Connection failed: {str(e)}")


@app.post("/api/connect-url")
async def connect_repo_url(req: ConnectUrlRequest):
    """Clone and connect to a remote Git repository via URL."""
    try:
        info = git_service.connect_url(req.url)
        suggestion_cache["analysis"] = None
        suggestion_cache["suggestions"] = []
        suggestion_cache["applied_changes"] = []
        suggestion_cache["rejected_changes"] = []
        return {"status": "connected", "repo": info, "cloned_from": req.url}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Clone failed: {str(e)}")


@app.get("/api/repo/info")
async def get_repo_info():
    """Get repository metadata."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")
    try:
        return git_service.get_repo_info()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/files")
async def list_files():
    """List repository files with metadata."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")
    try:
        files = git_service.get_files()
        return {"files": files, "total": len(files)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/files/{file_path:path}/content")
async def get_file_content(file_path: str):
    """Get the content of a specific file."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")
    try:
        content = git_service.get_file_content(file_path)
        return {"file": file_path, "content": content}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/files/{file_path:path}/history")
async def get_file_history(file_path: str):
    """Get commit history for a file."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")
    try:
        history = git_service.get_file_history(file_path)
        return {"file": file_path, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/analyze")
async def analyze_repo():
    """Run full repository analysis."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")
    try:
        analyzer = CodeAnalyzer(git_service.repo, git_service.repo_path)
        analysis = analyzer.analyze_all()
        suggestion_cache["analysis"] = analysis
        return analysis
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.get("/api/suggestions")
async def get_suggestions():
    """Generate developer suggestions based on analysis."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")

    try:
        # Run analysis if not cached
        if not suggestion_cache["analysis"]:
            analyzer = CodeAnalyzer(git_service.repo, git_service.repo_path)
            suggestion_cache["analysis"] = analyzer.analyze_all()

        engine = SuggestionEngine(git_service.repo_path)
        suggestions = engine.generate_suggestions(suggestion_cache["analysis"])

        # Filter out already applied/rejected
        applied_ids = {c["suggestion_id"] for c in suggestion_cache["applied_changes"]}
        rejected_ids = {c["suggestion_id"] for c in suggestion_cache["rejected_changes"]}

        for s in suggestions:
            if s["id"] in applied_ids:
                s["status"] = "applied"
            elif s["id"] in rejected_ids:
                s["status"] = "rejected"
            else:
                s["status"] = "pending"

        suggestion_cache["suggestions"] = suggestions

        return {
            "suggestions": suggestions,
            "total": len(suggestions),
            "pending": sum(1 for s in suggestions if s["status"] == "pending"),
            "applied": len(applied_ids),
            "rejected": len(rejected_ids),
        }
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Suggestion generation failed: {str(e)}")


@app.post("/api/generate-change")
async def generate_change(req: GenerateChangeRequest):
    """Generate a draft code change for a specific suggestion."""
    if not git_service.is_connected():
        raise HTTPException(status_code=400, detail="No repository connected")

    try:
        if not suggestion_cache["suggestions"]:
            raise HTTPException(status_code=400, detail="Run suggestions first")

        engine = SuggestionEngine(git_service.repo_path)
        draft = engine.generate_draft_change(req.suggestion_id, suggestion_cache["suggestions"])

        if not draft:
            raise HTTPException(status_code=404, detail=f"Suggestion {req.suggestion_id} not found")

        return draft
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Change generation failed: {str(e)}")


@app.post("/api/apply-change")
async def apply_change(req: ChangeActionRequest):
    """Mark a suggestion as applied (in a real system, would apply the patch)."""
    suggestion_cache["applied_changes"].append({
        "suggestion_id": req.suggestion_id,
        "file_path": req.file_path,
    })

    # Update suggestion status
    for s in suggestion_cache["suggestions"]:
        if s["id"] == req.suggestion_id:
            s["status"] = "applied"
            break

    return {"status": "applied", "suggestion_id": req.suggestion_id}


@app.post("/api/reject-change")
async def reject_change(req: ChangeActionRequest):
    """Mark a suggestion as rejected."""
    suggestion_cache["rejected_changes"].append({
        "suggestion_id": req.suggestion_id,
        "file_path": req.file_path,
    })

    # Update suggestion status
    for s in suggestion_cache["suggestions"]:
        if s["id"] == req.suggestion_id:
            s["status"] = "rejected"
            break

    return {"status": "rejected", "suggestion_id": req.suggestion_id}


@app.get("/api/stats")
async def get_stats():
    """Get dashboard statistics."""
    stats = {
        "connected": git_service.is_connected(),
        "repo_name": os.path.basename(git_service.repo_path) if git_service.repo_path else None,
        "total_suggestions": len(suggestion_cache["suggestions"]),
        "pending": sum(1 for s in suggestion_cache["suggestions"] if s.get("status") == "pending"),
        "applied": len(suggestion_cache["applied_changes"]),
        "rejected": len(suggestion_cache["rejected_changes"]),
    }

    if suggestion_cache["analysis"]:
        stats["analysis_summary"] = suggestion_cache["analysis"].get("summary", {})

    # Severity breakdown
    severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for s in suggestion_cache["suggestions"]:
        sev = s.get("severity", "low")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1
    stats["severity_breakdown"] = severity_counts

    # Category breakdown
    category_counts = {}
    for s in suggestion_cache["suggestions"]:
        cat = s.get("category", "other")
        category_counts[cat] = category_counts.get(cat, 0) + 1
    stats["category_breakdown"] = category_counts

    return stats


# ─── Main Entry Point ────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
