"""
Git Service Module
Handles all Git operations using GitPython - repository connection,
metadata extraction, file listing, and commit history analysis.
"""

import os
import re
import time
import shutil
import tempfile
from datetime import datetime, timezone
from typing import Optional

from git import Repo, InvalidGitRepositoryError, NoSuchPathError
from git.exc import GitCommandError

# Directory where cloned repos are stored
CLONE_DIR = os.path.join(tempfile.gettempdir(), "devsuggestions_clones")


class GitService:
    """Manages Git repository operations."""

    def __init__(self):
        self.repo: Optional[Repo] = None
        self.repo_path: Optional[str] = None
        self.source_url: Optional[str] = None

    def connect(self, path: str) -> dict:
        """Connect to a Git repository at the given path."""
        path = os.path.expanduser(path)
        path = os.path.abspath(path)

        if not os.path.exists(path):
            raise FileNotFoundError(f"Path does not exist: {path}")

        try:
            self.repo = Repo(path)
            self.repo_path = path
            self.source_url = None
            return self.get_repo_info()
        except InvalidGitRepositoryError:
            raise ValueError(f"Not a valid Git repository: {path}")
        except NoSuchPathError:
            raise FileNotFoundError(f"Path does not exist: {path}")

    def connect_url(self, url: str) -> dict:
        """Clone a remote Git repository and connect to it."""
        url = url.strip()

        # Validate URL format
        if not re.match(r"https?://", url) and not re.match(r"git@", url):
            raise ValueError(f"Invalid Git URL: {url}")

        # Derive repo name from URL
        repo_name = url.rstrip("/").split("/")[-1]
        if repo_name.endswith(".git"):
            repo_name = repo_name[:-4]

        # Create clone directory
        os.makedirs(CLONE_DIR, exist_ok=True)
        clone_path = os.path.join(CLONE_DIR, repo_name)

        # Remove existing clone if present
        if os.path.exists(clone_path):
            shutil.rmtree(clone_path, ignore_errors=True)

        try:
            self.repo = Repo.clone_from(url, clone_path, depth=50)
            self.repo_path = clone_path
            self.source_url = url
            return self.get_repo_info()
        except GitCommandError as e:
            raise ValueError(f"Failed to clone repository: {str(e)}")
        except Exception as e:
            raise RuntimeError(f"Clone failed: {str(e)}")

    def is_connected(self) -> bool:
        """Check if a repository is currently connected."""
        return self.repo is not None

    def get_repo_info(self) -> dict:
        """Get comprehensive repository metadata."""
        if not self.repo:
            raise RuntimeError("No repository connected")

        repo = self.repo

        # Get branches
        branches = [str(b) for b in repo.branches]
        active_branch = str(repo.active_branch) if not repo.head.is_detached else "HEAD (detached)"

        # Get recent commits
        recent_commits = []
        try:
            for commit in repo.iter_commits(max_count=10):
                recent_commits.append({
                    "hash": commit.hexsha[:8],
                    "full_hash": commit.hexsha,
                    "message": commit.message.strip().split("\n")[0],
                    "author": str(commit.author),
                    "date": datetime.fromtimestamp(commit.committed_date, tz=timezone.utc).isoformat(),
                    "files_changed": len(commit.stats.files),
                })
        except Exception:
            pass

        # Get contributors
        contributors = {}
        try:
            for commit in repo.iter_commits(max_count=200):
                author = str(commit.author)
                if author not in contributors:
                    contributors[author] = {"name": author, "commits": 0, "email": str(commit.author.email)}
                contributors[author]["commits"] += 1
        except Exception:
            pass

        # Get remotes
        remotes = []
        for remote in repo.remotes:
            remotes.append({
                "name": remote.name,
                "url": list(remote.urls)[0] if remote.urls else "N/A"
            })

        # Count total files
        tracked_files = []
        try:
            tracked_files = repo.git.ls_files().split("\n")
            tracked_files = [f for f in tracked_files if f.strip()]
        except Exception:
            pass

        # Get repo stats
        total_commits = 0
        try:
            total_commits = int(repo.git.rev_list("--count", "HEAD"))
        except Exception:
            pass

        return {
            "path": self.repo_path,
            "name": os.path.basename(self.repo_path),
            "active_branch": active_branch,
            "branches": branches,
            "remotes": remotes,
            "recent_commits": recent_commits,
            "contributors": list(contributors.values()),
            "total_commits": total_commits,
            "total_files": len(tracked_files),
            "is_dirty": repo.is_dirty(),
            "untracked_files": repo.untracked_files[:20],
        }

    def get_files(self) -> list:
        """Get all tracked files with metadata."""
        if not self.repo:
            raise RuntimeError("No repository connected")

        files = []
        try:
            tracked = self.repo.git.ls_files().split("\n")
            tracked = [f for f in tracked if f.strip()]
        except Exception:
            tracked = []

        for file_path in tracked:
            full_path = os.path.join(self.repo_path, file_path)
            file_info = {
                "path": file_path,
                "name": os.path.basename(file_path),
                "extension": os.path.splitext(file_path)[1],
                "directory": os.path.dirname(file_path) or "/",
                "exists": os.path.exists(full_path),
            }

            if file_info["exists"]:
                stat = os.stat(full_path)
                file_info["size"] = stat.st_size
                file_info["modified"] = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

                # Get last commit for this file
                try:
                    log = self.repo.git.log("-1", "--format=%H|%s|%an|%ai", "--", file_path)
                    if log:
                        parts = log.split("|", 3)
                        file_info["last_commit"] = {
                            "hash": parts[0][:8],
                            "message": parts[1] if len(parts) > 1 else "",
                            "author": parts[2] if len(parts) > 2 else "",
                            "date": parts[3] if len(parts) > 3 else "",
                        }
                except Exception:
                    pass

                # Read lines count for text files
                try:
                    if file_info["size"] < 500_000:  # Skip large files
                        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                            file_info["lines"] = sum(1 for _ in f)
                except Exception:
                    file_info["lines"] = 0

            files.append(file_info)

        return files

    def get_file_content(self, file_path: str) -> str:
        """Read the content of a file in the repository."""
        if not self.repo:
            raise RuntimeError("No repository connected")

        full_path = os.path.join(self.repo_path, file_path)
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    def get_file_diff(self, file_path: str) -> str:
        """Get the current diff for a file (working tree vs HEAD)."""
        if not self.repo:
            raise RuntimeError("No repository connected")

        try:
            diff = self.repo.git.diff("HEAD", "--", file_path)
            return diff if diff else "No changes detected."
        except Exception as e:
            return f"Error getting diff: {str(e)}"

    def get_file_history(self, file_path: str, max_count: int = 10) -> list:
        """Get commit history for a specific file."""
        if not self.repo:
            raise RuntimeError("No repository connected")

        history = []
        try:
            for commit in self.repo.iter_commits(paths=file_path, max_count=max_count):
                history.append({
                    "hash": commit.hexsha[:8],
                    "message": commit.message.strip().split("\n")[0],
                    "author": str(commit.author),
                    "date": datetime.fromtimestamp(commit.committed_date, tz=timezone.utc).isoformat(),
                })
        except Exception:
            pass

        return history
