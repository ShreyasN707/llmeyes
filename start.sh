#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "╔══════════════════════════════════════════════╗"
echo "║   DevSuggestions — Setup & Launch            ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# Step 1: Create conda env if it doesn't exist
if ! conda info --envs 2>/dev/null | grep -q "devsuggestions"; then
    echo "[1/4] Creating conda environment..."
    conda create -n devsuggestions python=3.11 -y
else
    echo "[1/4] Conda environment 'devsuggestions' already exists ✓"
fi

# Step 2: Activate and install deps
echo "[2/4] Installing dependencies..."
eval "$(conda shell.bash hook)"
conda activate devsuggestions

pip install -q fastapi==0.115.0 "uvicorn[standard]==0.30.0" gitpython==3.1.43 \
    pydantic==2.9.0 pytest==8.3.0 httpx==0.27.0 python-multipart==0.0.9 \
    aiofiles==24.1.0 jinja2==3.1.4

# Step 3: Run tests
echo ""
echo "[3/4] Running tests..."
echo "────────────────────────────────────────────────"
python -m pytest backend/tests/test_all.py -v --tb=short 2>&1 || true
echo "────────────────────────────────────────────────"

# Step 4: Start server
echo ""
echo "[4/4] Starting DevSuggestions server..."
echo "════════════════════════════════════════════════"
echo "  Open http://localhost:8000 in your browser"
echo "════════════════════════════════════════════════"
echo ""
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
