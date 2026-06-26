#!/bin/bash
# DevSuggestions Setup Script
# Creates conda environment and installs dependencies

set -e

echo "═══════════════════════════════════════════════"
echo "  DevSuggestions — Environment Setup"
echo "═══════════════════════════════════════════════"

# Create conda environment
echo "[1/3] Creating conda environment 'devsuggestions'..."
conda create -n devsuggestions python=3.11 -y 2>/dev/null || echo "Environment may already exist"

# Install pip dependencies
echo "[2/3] Installing dependencies..."
eval "$(conda shell.bash hook)"
conda activate devsuggestions

pip install fastapi==0.115.0 uvicorn[standard]==0.30.0 gitpython==3.1.43 \
    pydantic==2.9.0 pytest==8.3.0 httpx==0.27.0 python-multipart==0.0.9 \
    aiofiles==24.1.0 jinja2==3.1.4 2>&1 | tail -5

echo "[3/3] Setup complete!"
echo ""
echo "To activate: conda activate devsuggestions"
echo "To run:      python -m uvicorn backend.main:app --reload --port 8000"
echo "To test:     python -m pytest backend/tests/ -v"
