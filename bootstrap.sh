#!/bin/bash
# Bootstrap: creates symlink and runs setup
ln -sfn "/home/zoro/Downloads/google hack" /home/zoro/Downloads/google_hack
cd /home/zoro/Downloads/google_hack
echo "Symlink created. Setting up environment..."
conda create -n devsuggestions python=3.11 -y 2>/dev/null || true
eval "$(conda shell.bash hook)"
conda activate devsuggestions
pip install fastapi==0.115.0 "uvicorn[standard]==0.30.0" gitpython==3.1.43 pydantic==2.9.0 pytest==8.3.0 httpx==0.27.0 python-multipart==0.0.9 aiofiles==24.1.0 jinja2==3.1.4
echo "Setup complete!"
