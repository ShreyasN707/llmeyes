"""
Suggestion Engine Module
Generates actionable developer suggestions with draft code/content changes
based on the analysis results from the CodeAnalyzer.
"""

import os
import re
import textwrap
from datetime import datetime, timezone
from typing import Optional


class SuggestionEngine:
    """Generates intelligent developer suggestions with draft changes."""

    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self._suggestions = []

    def generate_suggestions(self, analysis: dict) -> list:
        """Generate prioritized suggestions from analysis results."""
        self._suggestions = []

        # Process each category of analysis results
        self._process_stale_files(analysis.get("stale_files", []))
        self._process_missing_docs(analysis.get("missing_docs", []))
        self._process_large_files(analysis.get("large_files", []))
        self._process_complex_functions(analysis.get("complex_functions", []))
        self._process_missing_tests(analysis.get("missing_tests", []))
        self._process_readme(analysis.get("readme_analysis", {}))
        self._process_dependencies(analysis.get("dependency_analysis", {}))
        self._process_code_quality(analysis.get("code_quality", []))
        self._process_security(analysis.get("security_hints", []))

        # Sort by priority (critical > high > medium > low)
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        self._suggestions.sort(key=lambda x: priority_order.get(x.get("severity", "low"), 4))

        # Assign IDs
        for i, s in enumerate(self._suggestions):
            s["id"] = f"SUG-{i+1:03d}"

        return self._suggestions

    def generate_draft_change(self, suggestion_id: str, suggestions: list) -> Optional[dict]:
        """Generate a draft code change for a specific suggestion."""
        suggestion = None
        for s in suggestions:
            if s.get("id") == suggestion_id:
                suggestion = s
                break

        if not suggestion:
            return None

        file_path = suggestion.get("file")
        if not file_path:
            return None

        full_path = os.path.join(self.repo_path, file_path)
        category = suggestion.get("category", "")

        try:
            if os.path.exists(full_path):
                with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                    original_content = f.read()
            else:
                original_content = ""
        except Exception:
            original_content = ""

        # Generate the draft based on category
        draft = None

        if category == "missing_docs":
            draft = self._generate_doc_draft(file_path, original_content, suggestion)
        elif category == "readme":
            draft = self._generate_readme_draft(file_path, original_content, suggestion)
        elif category == "missing_tests":
            draft = self._generate_test_draft(file_path, original_content, suggestion)
        elif category == "code_quality":
            draft = self._generate_quality_fix_draft(file_path, original_content, suggestion)
        elif category == "security":
            draft = self._generate_security_fix_draft(file_path, original_content, suggestion)
        elif category == "large_files":
            draft = self._generate_refactor_draft(file_path, original_content, suggestion)
        elif category == "stale_files":
            draft = self._generate_review_draft(file_path, original_content, suggestion)
        elif category == "dependencies":
            draft = self._generate_dependency_draft(file_path, original_content, suggestion)

        if not draft:
            draft = {
                "file": file_path,
                "action": "review",
                "description": suggestion.get("suggestion", "Review this file for improvements."),
                "original": original_content[:2000],
                "modified": original_content[:2000],
                "diff_lines": [],
            }

        draft["suggestion_id"] = suggestion_id
        draft["suggestion"] = suggestion
        return draft

    def _process_stale_files(self, stale_files: list):
        for item in stale_files:
            self._suggestions.append({
                "category": "stale_files",
                "title": f"Stale File: {item['file']}",
                "file": item["file"],
                "description": item["suggestion"],
                "severity": item["severity"],
                "suggestion": f"Review and update this file — it hasn't been modified in {item['days_since_update']} days.",
                "action_type": "review",
                "icon": "⏰",
            })

    def _process_missing_docs(self, missing_docs: list):
        for item in missing_docs:
            self._suggestions.append({
                "category": "missing_docs",
                "title": f"Missing Documentation: {item['file']}",
                "file": item["file"],
                "description": "; ".join(item["issues"][:3]),
                "severity": item["severity"],
                "suggestion": item["suggestion"],
                "action_type": "generate",
                "icon": "📝",
                "details": item["issues"],
            })

    def _process_large_files(self, large_files: list):
        for item in large_files:
            self._suggestions.append({
                "category": "large_files",
                "title": f"Large File: {item['file']} ({item['lines']} lines)",
                "file": item["file"],
                "description": item["suggestion"],
                "severity": item["severity"],
                "suggestion": f"Consider splitting this {item['lines']}-line file into smaller, focused modules.",
                "action_type": "refactor",
                "icon": "📦",
            })

    def _process_complex_functions(self, complex_fns: list):
        for item in complex_fns:
            self._suggestions.append({
                "category": "complex_functions",
                "title": f"Complex Function: {item['function']}() in {item['file']}",
                "file": item["file"],
                "description": item["suggestion"],
                "severity": item["severity"],
                "suggestion": f"Refactor '{item['function']}()' — complexity score: {item['complexity']}, {item['lines']} lines.",
                "action_type": "refactor",
                "icon": "🔧",
                "line": item.get("line"),
            })

    def _process_missing_tests(self, missing_tests: list):
        for item in missing_tests:
            self._suggestions.append({
                "category": "missing_tests",
                "title": f"Missing Tests: {item['file']}",
                "file": item["file"],
                "description": item["suggestion"],
                "severity": item["severity"],
                "suggestion": f"Add test coverage for '{item['file']}'.",
                "action_type": "generate",
                "icon": "🧪",
            })

    def _process_readme(self, readme: dict):
        if not readme:
            return
        for issue in readme.get("issues", []):
            self._suggestions.append({
                "category": "readme",
                "title": f"README Issue: {issue}",
                "file": readme.get("file", "README.md"),
                "description": issue,
                "severity": readme.get("severity", "medium"),
                "suggestion": f"Improve README: {issue}",
                "action_type": "generate",
                "icon": "📖",
            })

    def _process_dependencies(self, deps: dict):
        if not deps:
            return
        for issue in deps.get("issues", []):
            self._suggestions.append({
                "category": "dependencies",
                "title": f"Dependency Issue: {issue}",
                "file": deps.get("dependency_files", [""])[0] if deps.get("dependency_files") else "",
                "description": issue,
                "severity": deps.get("severity", "medium"),
                "suggestion": issue,
                "action_type": "fix",
                "icon": "📦",
            })

    def _process_code_quality(self, quality: list):
        for item in quality:
            for issue in item.get("issues", [])[:2]:
                self._suggestions.append({
                    "category": "code_quality",
                    "title": f"Code Quality: {item['file']}",
                    "file": item["file"],
                    "description": issue,
                    "severity": item.get("severity", "medium"),
                    "suggestion": issue,
                    "action_type": "fix",
                    "icon": "✨",
                })

    def _process_security(self, hints: list):
        for item in hints:
            self._suggestions.append({
                "category": "security",
                "title": f"Security: {item['issue']}",
                "file": item["file"],
                "description": f"Line {item['line']}: {item['issue']}",
                "severity": "high",
                "suggestion": item["issue"],
                "action_type": "fix",
                "icon": "🔒",
                "line": item.get("line"),
            })

    # --- Draft Generation Methods ---

    def _generate_doc_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate documentation additions."""
        lines = content.split("\n")
        modified_lines = list(lines)
        changes = []

        ext = os.path.splitext(file_path)[1]

        if ext == ".py":
            # Add module docstring if missing
            stripped = content.lstrip()
            if not (stripped.startswith('"""') or stripped.startswith("'''")):
                module_name = os.path.splitext(os.path.basename(file_path))[0]
                docstring = f'"""\n{module_name} module.\n\nProvides functionality for {module_name.replace("_", " ")}.\n"""\n\n'
                modified_lines.insert(0, docstring.rstrip())
                changes.append({"type": "add", "line": 1, "content": docstring.strip()})

            # Add function/class docstrings
            func_pattern = re.compile(r"^(\s*)(def|class)\s+(\w+)")
            doc_pattern = re.compile(r'^\s*("""|\'\'\')')
            offset = 0
            for i, line in enumerate(lines):
                match = func_pattern.match(line)
                if match:
                    indent = match.group(1)
                    kind = match.group(2)
                    name = match.group(3)
                    if name.startswith("_") and not name.startswith("__"):
                        continue

                    has_doc = False
                    for j in range(i + 1, min(i + 4, len(lines))):
                        if doc_pattern.match(lines[j]):
                            has_doc = True
                            break

                    if not has_doc:
                        doc_indent = indent + "    "
                        if kind == "class":
                            doc = f'{doc_indent}"""{name} class.\n\n{doc_indent}Attributes:\n{doc_indent}    # Add attributes here\n{doc_indent}"""'
                        else:
                            doc = f'{doc_indent}"""{name.replace("_", " ").capitalize()}.\n\n{doc_indent}Args:\n{doc_indent}    # Add arguments here\n\n{doc_indent}Returns:\n{doc_indent}    # Add return description\n{doc_indent}"""'

                        insert_pos = i + 1 + offset
                        modified_lines.insert(insert_pos, doc)
                        offset += 1
                        changes.append({"type": "add", "line": i + 1, "content": doc})

        modified_content = "\n".join(modified_lines)

        return {
            "file": file_path,
            "action": "modify",
            "description": f"Add missing documentation to {file_path}",
            "original": content[:3000],
            "modified": modified_content[:3000],
            "diff_lines": self._compute_diff(content, modified_content),
            "changes": changes,
        }

    def _generate_readme_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate README improvements."""
        issue = suggestion.get("description", "")

        additions = []
        if "installation" in issue.lower() or "setup" in issue.lower():
            additions.append(textwrap.dedent("""
            ## Installation

            ```bash
            # Clone the repository
            git clone <repository-url>
            cd <project-name>

            # Install dependencies
            pip install -r requirements.txt
            ```
            """).strip())

        if "usage" in issue.lower():
            additions.append(textwrap.dedent("""
            ## Usage

            ```bash
            # Run the application
            python main.py

            # Or with specific options
            python main.py --help
            ```
            """).strip())

        if "contributing" in issue.lower():
            additions.append(textwrap.dedent("""
            ## Contributing

            1. Fork the repository
            2. Create a feature branch (`git checkout -b feature/amazing-feature`)
            3. Commit your changes (`git commit -m 'Add amazing feature'`)
            4. Push to the branch (`git push origin feature/amazing-feature`)
            5. Open a Pull Request
            """).strip())

        if "license" in issue.lower():
            additions.append(textwrap.dedent("""
            ## License

            This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
            """).strip())

        if "code examples" in issue.lower() or "too short" in issue.lower():
            additions.append(textwrap.dedent("""
            ## Examples

            ```python
            # Example usage
            from project import main_module

            result = main_module.process(data)
            print(result)
            ```
            """).strip())

        modified = content + "\n\n" + "\n\n".join(additions) if additions else content

        return {
            "file": file_path,
            "action": "modify",
            "description": f"Improve README: {issue}",
            "original": content[:3000],
            "modified": modified[:3000],
            "diff_lines": self._compute_diff(content, modified),
        }

    def _generate_test_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate test file scaffold."""
        module_name = os.path.splitext(os.path.basename(file_path))[0]
        module_path = file_path.replace("/", ".").replace("\\", ".").rsplit(".", 1)[0]

        # Parse the source file for functions and classes
        functions = []
        classes = []
        try:
            full_path = os.path.join(self.repo_path, file_path)
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                src_content = f.read()

            for match in re.finditer(r"^def\s+(\w+)", src_content, re.MULTILINE):
                name = match.group(1)
                if not name.startswith("_"):
                    functions.append(name)

            for match in re.finditer(r"^class\s+(\w+)", src_content, re.MULTILINE):
                classes.append(match.group(1))
        except Exception:
            pass

        test_content = f'"""Tests for {module_name} module."""\n\nimport pytest\n'

        if module_path:
            test_content += f"# from {module_path} import {module_name}\n\n"

        if classes:
            for cls in classes[:3]:
                test_content += f"\nclass Test{cls}:\n"
                test_content += f'    """Tests for {cls} class."""\n\n'
                test_content += f"    def test_{cls.lower()}_init(self):\n"
                test_content += f'        """Test {cls} initialization."""\n'
                test_content += f"        # TODO: Implement test\n"
                test_content += f"        pass\n\n"
                test_content += f"    def test_{cls.lower()}_basic(self):\n"
                test_content += f'        """Test {cls} basic functionality."""\n'
                test_content += f"        # TODO: Implement test\n"
                test_content += f"        pass\n\n"

        if functions:
            test_content += "\n# Function Tests\n\n"
            for func in functions[:5]:
                test_content += f"def test_{func}():\n"
                test_content += f'    """Test {func} function."""\n'
                test_content += f"    # TODO: Implement test\n"
                test_content += f"    pass\n\n"

        if not classes and not functions:
            test_content += f"\ndef test_{module_name}_placeholder():\n"
            test_content += f'    """Placeholder test for {module_name}."""\n'
            test_content += f"    # TODO: Implement actual tests\n"
            test_content += f"    assert True\n"

        # Determine test file path
        test_dir = os.path.dirname(file_path)
        test_file = os.path.join(test_dir, f"test_{module_name}.py")

        return {
            "file": test_file,
            "action": "create",
            "description": f"Create test file for {file_path}",
            "original": "",
            "modified": test_content,
            "diff_lines": [{"type": "add", "line": i + 1, "content": line}
                          for i, line in enumerate(test_content.split("\n"))],
            "is_new_file": True,
        }

    def _generate_quality_fix_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate code quality fix suggestions."""
        description = suggestion.get("description", "")
        modified = content

        if "TODO" in description or "FIXME" in description:
            modified = content  # Just highlighting, no auto-fix
            return {
                "file": file_path,
                "action": "review",
                "description": f"Review TODO/FIXME comments in {file_path}",
                "original": content[:3000],
                "modified": content[:3000],
                "diff_lines": [],
                "note": "Review and resolve open TODO/FIXME comments.",
            }

        return {
            "file": file_path,
            "action": "review",
            "description": f"Review code quality in {file_path}",
            "original": content[:3000],
            "modified": content[:3000],
            "diff_lines": [],
        }

    def _generate_security_fix_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate security fix suggestions."""
        issue = suggestion.get("description", "")
        modified = content

        # Auto-fix some common patterns
        if "eval()" in issue:
            modified = re.sub(r"\beval\s*\(", "ast.literal_eval(", modified)
        elif "os.system" in issue:
            modified = re.sub(r"os\.system\s*\(", "subprocess.run(", modified)
        elif "yaml.load" in issue and "safe_load" not in issue:
            modified = modified.replace("yaml.load(", "yaml.safe_load(")
        elif "innerHTML" in issue:
            modified = modified.replace(".innerHTML =", ".textContent =")

        return {
            "file": file_path,
            "action": "modify" if modified != content else "review",
            "description": f"Security fix: {issue}",
            "original": content[:3000],
            "modified": modified[:3000],
            "diff_lines": self._compute_diff(content, modified) if modified != content else [],
        }

    def _generate_refactor_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate refactoring suggestions for large files."""
        lines = content.split("\n")
        line_count = len(lines)

        # Identify logical sections
        sections = []
        current_section = {"name": "header", "start": 0, "lines": []}

        for i, line in enumerate(lines):
            if re.match(r"^(class|def)\s+\w+", line):
                if current_section["lines"]:
                    sections.append(current_section)
                current_section = {
                    "name": re.match(r"^(class|def)\s+(\w+)", line).group(2),
                    "start": i,
                    "lines": [],
                }
            current_section["lines"].append(line)

        if current_section["lines"]:
            sections.append(current_section)

        refactor_note = f"# Refactoring suggestion for {file_path}\n"
        refactor_note += f"# File has {line_count} lines across {len(sections)} sections:\n"
        for s in sections:
            refactor_note += f"#   - {s['name']}: {len(s['lines'])} lines (starting at line {s['start']+1})\n"
        refactor_note += f"#\n# Consider splitting into:\n"
        for s in sections:
            if len(s["lines"]) > 20:
                refactor_note += f"#   - {s['name'].lower()}.py\n"

        return {
            "file": file_path,
            "action": "refactor",
            "description": f"Refactor {file_path} ({line_count} lines) into smaller modules",
            "original": content[:2000],
            "modified": refactor_note + "\n" + content[:1500],
            "diff_lines": [{"type": "add", "line": 1, "content": refactor_note}],
            "sections": [{"name": s["name"], "lines": len(s["lines"]), "start": s["start"]} for s in sections],
        }

    def _generate_review_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate review notes for stale files."""
        return {
            "file": file_path,
            "action": "review",
            "description": suggestion.get("suggestion", "Review this stale file"),
            "original": content[:3000],
            "modified": content[:3000],
            "diff_lines": [],
            "note": "This file hasn't been updated recently. Review for relevance and update or deprecate.",
        }

    def _generate_dependency_draft(self, file_path: str, content: str, suggestion: dict) -> dict:
        """Generate dependency fix drafts."""
        return {
            "file": file_path,
            "action": "review",
            "description": suggestion.get("suggestion", "Review dependencies"),
            "original": content[:3000],
            "modified": content[:3000],
            "diff_lines": [],
        }

    def _compute_diff(self, original: str, modified: str) -> list:
        """Compute a simple line-by-line diff."""
        orig_lines = original.split("\n")
        mod_lines = modified.split("\n")
        diff = []

        max_lines = max(len(orig_lines), len(mod_lines))
        for i in range(min(max_lines, 100)):
            orig_line = orig_lines[i] if i < len(orig_lines) else None
            mod_line = mod_lines[i] if i < len(mod_lines) else None

            if orig_line == mod_line:
                diff.append({"type": "unchanged", "line": i + 1, "content": orig_line})
            elif orig_line is None:
                diff.append({"type": "add", "line": i + 1, "content": mod_line})
            elif mod_line is None:
                diff.append({"type": "remove", "line": i + 1, "content": orig_line})
            else:
                diff.append({"type": "remove", "line": i + 1, "content": orig_line})
                diff.append({"type": "add", "line": i + 1, "content": mod_line})

        return diff
