"""
Code Analyzer Module
Analyzes repository code to identify areas for improvement, including
stale files, missing documentation, code quality issues, and more.
"""

import os
import re
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

from git import Repo


class CodeAnalyzer:
    """Analyzes code repositories for improvement opportunities."""

    # File extensions we consider as source code
    CODE_EXTENSIONS = {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".c",
        ".h", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".swift",
        ".kt", ".scala", ".r", ".m", ".mm",
    }

    DOC_EXTENSIONS = {".md", ".rst", ".txt", ".adoc"}

    CONFIG_EXTENSIONS = {
        ".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf",
        ".xml", ".env", ".properties",
    }

    TEST_PATTERNS = [
        r"test_", r"_test\.", r"\.test\.", r"\.spec\.",
        r"tests/", r"__tests__/", r"spec/",
    ]

    def __init__(self, repo: Repo, repo_path: str):
        self.repo = repo
        self.repo_path = repo_path

    def analyze_all(self) -> dict:
        """Run complete analysis on the repository."""
        files = self._get_tracked_files()

        results = {
            "summary": {},
            "stale_files": self._find_stale_files(files),
            "missing_docs": self._find_missing_docs(files),
            "large_files": self._find_large_files(files),
            "complex_functions": self._find_complex_functions(files),
            "missing_tests": self._find_missing_tests(files),
            "readme_analysis": self._analyze_readme(),
            "dependency_analysis": self._analyze_dependencies(),
            "code_quality": self._analyze_code_quality(files),
            "security_hints": self._find_security_hints(files),
        }

        # Build summary
        total_issues = sum(
            len(v) if isinstance(v, list) else
            (v.get("issues_count", 0) if isinstance(v, dict) else 0)
            for v in results.values()
            if v and v != results["summary"]
        )

        results["summary"] = {
            "total_files_analyzed": len(files),
            "total_issues": total_issues,
            "categories": {
                "stale_files": len(results["stale_files"]),
                "missing_docs": len(results["missing_docs"]),
                "large_files": len(results["large_files"]),
                "complex_functions": len(results["complex_functions"]),
                "missing_tests": len(results["missing_tests"]),
                "readme_issues": results["readme_analysis"].get("issues_count", 0),
                "dependency_issues": results["dependency_analysis"].get("issues_count", 0),
                "code_quality_issues": len(results["code_quality"]),
                "security_hints": len(results["security_hints"]),
            }
        }

        return results

    def _get_tracked_files(self) -> list:
        """Get list of tracked files with metadata."""
        files = []
        try:
            tracked = self.repo.git.ls_files().split("\n")
            tracked = [f for f in tracked if f.strip()]
        except Exception:
            return files

        for file_path in tracked:
            full_path = os.path.join(self.repo_path, file_path)
            if os.path.exists(full_path) and os.path.isfile(full_path):
                ext = os.path.splitext(file_path)[1].lower()
                stat = os.stat(full_path)
                files.append({
                    "path": file_path,
                    "full_path": full_path,
                    "extension": ext,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                    "is_code": ext in self.CODE_EXTENSIONS,
                    "is_doc": ext in self.DOC_EXTENSIONS,
                    "is_config": ext in self.CONFIG_EXTENSIONS,
                    "is_test": any(re.search(p, file_path) for p in self.TEST_PATTERNS),
                })

        return files

    def _find_stale_files(self, files: list) -> list:
        """Find files that haven't been modified recently."""
        stale = []
        threshold = datetime.now(timezone.utc) - timedelta(days=180)

        for f in files:
            if not f["is_code"]:
                continue

            last_commit_date = None
            try:
                log = self.repo.git.log("-1", "--format=%ai", "--", f["path"])
                if log:
                    last_commit_date = datetime.fromisoformat(log.strip().replace(" ", "T").replace(" ", ""))
            except Exception:
                continue

            if last_commit_date and last_commit_date < threshold:
                days_stale = (datetime.now(timezone.utc) - last_commit_date).days
                stale.append({
                    "file": f["path"],
                    "last_modified": last_commit_date.isoformat(),
                    "days_since_update": days_stale,
                    "severity": "high" if days_stale > 365 else "medium",
                    "suggestion": f"File hasn't been updated in {days_stale} days. Review for relevance or deprecation.",
                })

        return sorted(stale, key=lambda x: x["days_since_update"], reverse=True)[:15]

    def _find_missing_docs(self, files: list) -> list:
        """Find code files missing documentation."""
        missing = []

        for f in files:
            if not f["is_code"] or f["is_test"]:
                continue
            if f["size"] > 500_000:
                continue

            try:
                with open(f["full_path"], "r", encoding="utf-8", errors="ignore") as fh:
                    content = fh.read()
                    lines = content.split("\n")
            except Exception:
                continue

            issues = []

            # Check for module-level docstring (Python)
            if f["extension"] == ".py":
                stripped = content.lstrip()
                if not (stripped.startswith('"""') or stripped.startswith("'''")):
                    if len(lines) > 10:
                        issues.append("Missing module docstring")

                # Check for undocumented functions/classes
                func_pattern = re.compile(r"^\s*(def|class)\s+(\w+)")
                doc_pattern = re.compile(r'^\s*("""|\'\'\')') 
                for i, line in enumerate(lines):
                    match = func_pattern.match(line)
                    if match:
                        kind = match.group(1)
                        name = match.group(2)
                        if name.startswith("_") and not name.startswith("__"):
                            continue
                        # Check next non-empty line for docstring
                        has_doc = False
                        for j in range(i + 1, min(i + 4, len(lines))):
                            if doc_pattern.match(lines[j]):
                                has_doc = True
                                break
                        if not has_doc:
                            issues.append(f"Missing docstring for {kind} '{name}'")

            # Check for JSDoc in JavaScript/TypeScript
            elif f["extension"] in (".js", ".ts", ".jsx", ".tsx"):
                func_pattern = re.compile(r"^\s*(function|export\s+(default\s+)?function|const\s+\w+\s*=\s*(\(|async))")
                for i, line in enumerate(lines):
                    if func_pattern.search(line):
                        has_doc = False
                        for j in range(max(0, i - 5), i):
                            if "/**" in lines[j] or "//" in lines[j]:
                                has_doc = True
                                break
                        if not has_doc:
                            name_match = re.search(r"function\s+(\w+)|const\s+(\w+)", line)
                            name = (name_match.group(1) or name_match.group(2)) if name_match else "anonymous"
                            issues.append(f"Missing JSDoc for function '{name}'")

            if issues:
                missing.append({
                    "file": f["path"],
                    "issues": issues[:5],
                    "severity": "medium" if len(issues) <= 3 else "high",
                    "suggestion": f"Add documentation to {len(issues)} undocumented items.",
                })

        return sorted(missing, key=lambda x: len(x["issues"]), reverse=True)[:15]

    def _find_large_files(self, files: list) -> list:
        """Find files that are too large and should be refactored."""
        large = []

        for f in files:
            if not f["is_code"]:
                continue

            try:
                with open(f["full_path"], "r", encoding="utf-8", errors="ignore") as fh:
                    line_count = sum(1 for _ in fh)
            except Exception:
                continue

            if line_count > 300:
                severity = "critical" if line_count > 1000 else "high" if line_count > 500 else "medium"
                large.append({
                    "file": f["path"],
                    "lines": line_count,
                    "size_bytes": f["size"],
                    "severity": severity,
                    "suggestion": f"File has {line_count} lines. Consider splitting into smaller modules.",
                })

        return sorted(large, key=lambda x: x["lines"], reverse=True)[:10]

    def _find_complex_functions(self, files: list) -> list:
        """Find overly complex functions (simple cyclomatic complexity heuristic)."""
        complex_fns = []

        for f in files:
            if f["extension"] != ".py" or f["is_test"]:
                continue
            if f["size"] > 500_000:
                continue

            try:
                with open(f["full_path"], "r", encoding="utf-8", errors="ignore") as fh:
                    lines = fh.readlines()
            except Exception:
                continue

            current_func = None
            func_start = 0
            func_lines = 0
            complexity = 0
            indent_level = 0

            complexity_keywords = ["if ", "elif ", "else:", "for ", "while ", "except ", "and ", "or ", "try:"]

            for i, line in enumerate(lines):
                func_match = re.match(r"^(\s*)def\s+(\w+)", line)
                if func_match:
                    if current_func and (func_lines > 50 or complexity > 10):
                        complex_fns.append({
                            "file": f["path"],
                            "function": current_func,
                            "line": func_start + 1,
                            "lines": func_lines,
                            "complexity": complexity,
                            "severity": "high" if complexity > 15 else "medium",
                            "suggestion": f"Function '{current_func}' has complexity {complexity} and {func_lines} lines. Consider refactoring.",
                        })

                    current_func = func_match.group(2)
                    func_start = i
                    func_lines = 0
                    complexity = 1
                    indent_level = len(func_match.group(1))
                elif current_func:
                    stripped = line.strip()
                    if stripped:
                        func_lines += 1
                        for kw in complexity_keywords:
                            if kw in stripped:
                                complexity += 1

            # Handle last function
            if current_func and (func_lines > 50 or complexity > 10):
                complex_fns.append({
                    "file": f["path"],
                    "function": current_func,
                    "line": func_start + 1,
                    "lines": func_lines,
                    "complexity": complexity,
                    "severity": "high" if complexity > 15 else "medium",
                    "suggestion": f"Function '{current_func}' has complexity {complexity} and {func_lines} lines. Consider refactoring.",
                })

        return sorted(complex_fns, key=lambda x: x["complexity"], reverse=True)[:10]

    def _find_missing_tests(self, files: list) -> list:
        """Find source files without corresponding test files."""
        source_files = [f for f in files if f["is_code"] and not f["is_test"]]
        test_files = [f["path"] for f in files if f["is_test"]]

        missing = []
        for f in source_files:
            base_name = os.path.splitext(os.path.basename(f["path"]))[0]
            if base_name.startswith("__"):
                continue

            # Check if a test file exists
            has_test = any(
                base_name in test_path
                for test_path in test_files
            )

            if not has_test:
                missing.append({
                    "file": f["path"],
                    "severity": "medium",
                    "suggestion": f"No test file found for '{f['path']}'. Consider adding tests.",
                })

        return missing[:15]

    def _analyze_readme(self) -> dict:
        """Analyze README completeness."""
        readme_path = None
        for name in ["README.md", "README.rst", "README.txt", "README", "readme.md"]:
            full = os.path.join(self.repo_path, name)
            if os.path.exists(full):
                readme_path = full
                break

        if not readme_path:
            return {
                "exists": False,
                "issues": ["No README file found"],
                "issues_count": 1,
                "severity": "critical",
                "suggestion": "Create a README.md with project description, setup instructions, and usage examples.",
            }

        try:
            with open(readme_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception:
            return {"exists": True, "issues": ["Could not read README"], "issues_count": 1, "severity": "medium"}

        issues = []
        lower_content = content.lower()

        if len(content) < 100:
            issues.append("README is too short (< 100 characters)")

        sections_to_check = {
            "installation": ["install", "setup", "getting started", "quick start"],
            "usage": ["usage", "how to use", "example", "getting started"],
            "contributing": ["contributing", "contribution", "how to contribute"],
            "license": ["license", "licence"],
        }

        for section, keywords in sections_to_check.items():
            if not any(kw in lower_content for kw in keywords):
                issues.append(f"Missing '{section}' section")

        if "```" not in content and "`" not in content:
            issues.append("No code examples found in README")

        return {
            "exists": True,
            "file": os.path.basename(readme_path),
            "length": len(content),
            "issues": issues,
            "issues_count": len(issues),
            "severity": "high" if len(issues) >= 3 else "medium" if issues else "low",
            "suggestion": f"README has {len(issues)} improvement opportunities." if issues else "README looks complete.",
        }

    def _analyze_dependencies(self) -> dict:
        """Analyze dependency files for potential issues."""
        issues = []

        dep_files = {
            "requirements.txt": "pip",
            "Pipfile": "pipenv",
            "pyproject.toml": "poetry/pip",
            "package.json": "npm",
            "Cargo.toml": "cargo",
            "go.mod": "go",
            "Gemfile": "bundler",
        }

        found_dep_files = []
        for dep_file, manager in dep_files.items():
            full_path = os.path.join(self.repo_path, dep_file)
            if os.path.exists(full_path):
                found_dep_files.append(dep_file)

                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()

                    # Check for unpinned dependencies
                    if dep_file == "requirements.txt":
                        for line in content.split("\n"):
                            line = line.strip()
                            if line and not line.startswith("#") and not line.startswith("-"):
                                if "==" not in line and ">=" not in line and "<=" not in line:
                                    issues.append(f"Unpinned dependency in {dep_file}: {line}")

                    # Check for missing lock file
                    if dep_file == "package.json" and not os.path.exists(
                        os.path.join(self.repo_path, "package-lock.json")
                    ) and not os.path.exists(os.path.join(self.repo_path, "yarn.lock")):
                        issues.append("Missing lock file (package-lock.json or yarn.lock)")

                except Exception:
                    pass

        if not found_dep_files:
            issues.append("No dependency file found")

        return {
            "dependency_files": found_dep_files,
            "issues": issues[:10],
            "issues_count": len(issues),
            "severity": "high" if len(issues) > 3 else "medium" if issues else "low",
        }

    def _analyze_code_quality(self, files: list) -> list:
        """Find basic code quality issues."""
        quality_issues = []

        for f in files:
            if not f["is_code"] or f["is_test"]:
                continue
            if f["size"] > 200_000:
                continue

            try:
                with open(f["full_path"], "r", encoding="utf-8", errors="ignore") as fh:
                    content = fh.read()
                    lines = content.split("\n")
            except Exception:
                continue

            file_issues = []

            # Check for TODO/FIXME/HACK comments
            for i, line in enumerate(lines):
                for marker in ["TODO", "FIXME", "HACK", "XXX", "BUG"]:
                    if marker in line.upper() and ("#" in line or "//" in line or "/*" in line):
                        file_issues.append(f"Line {i+1}: {marker} comment found")

            # Check for hardcoded secrets patterns
            secret_patterns = [
                (r"(?:password|passwd|pwd)\s*=\s*['\"][^'\"]+['\"]", "Possible hardcoded password"),
                (r"(?:api_key|apikey|api_secret)\s*=\s*['\"][^'\"]+['\"]", "Possible hardcoded API key"),
                (r"(?:secret|token)\s*=\s*['\"][A-Za-z0-9+/=]{20,}['\"]", "Possible hardcoded secret/token"),
            ]
            for pattern, message in secret_patterns:
                matches = re.finditer(pattern, content, re.IGNORECASE)
                for match in matches:
                    line_num = content[:match.start()].count("\n") + 1
                    file_issues.append(f"Line {line_num}: {message}")

            if file_issues:
                quality_issues.append({
                    "file": f["path"],
                    "issues": file_issues[:5],
                    "severity": "medium",
                })

        return quality_issues[:15]

    def _find_security_hints(self, files: list) -> list:
        """Find potential security concerns."""
        hints = []

        for f in files:
            if not f["is_code"]:
                continue
            if f["size"] > 300_000:
                continue

            try:
                with open(f["full_path"], "r", encoding="utf-8", errors="ignore") as fh:
                    content = fh.read()
            except Exception:
                continue

            security_patterns = [
                (r"eval\s*\(", "Use of eval() - potential code injection risk"),
                (r"exec\s*\(", "Use of exec() - potential code injection risk"),
                (r"subprocess\.call\s*\(.*shell\s*=\s*True", "Shell=True in subprocess - potential injection"),
                (r"os\.system\s*\(", "Use of os.system() - consider subprocess instead"),
                (r"pickle\.loads?\s*\(", "Use of pickle - potential deserialization vulnerability"),
                (r"yaml\.load\s*\((?!.*Loader)", "Unsafe YAML loading - use safe_load"),
                (r"innerHTML\s*=", "Direct innerHTML assignment - potential XSS"),
                (r"document\.write\s*\(", "document.write() - potential XSS"),
            ]

            for pattern, message in security_patterns:
                if re.search(pattern, content):
                    match = re.search(pattern, content)
                    line_num = content[:match.start()].count("\n") + 1
                    hints.append({
                        "file": f["path"],
                        "line": line_num,
                        "issue": message,
                        "severity": "high",
                    })

        return hints[:15]
