#!/bin/bash
set -e

# Ensure we are in the correct directory regardless of where the script is called from
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

REPO_URL="https://github.com/ShreyasN707/llmeyes.git"

echo "Initializing Git repository in $SCRIPT_DIR..."
if [ ! -d ".git" ]; then
    git init
fi

echo "Adding files..."
git add .

echo "Committing changes..."
# We use || true in case there's nothing new to commit
git commit -m "Initial commit: LLMEyes platform with Apple Premium UI" || true

echo "Setting remote URL..."
git remote remove origin 2>/dev/null || true
git remote add origin "$REPO_URL"

echo "Pushing to GitHub..."
echo "You may be prompted for your GitHub credentials."
git branch -M main
git push -u origin main

echo "Done! 🎉"
