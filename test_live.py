#!/usr/bin/env python3
"""Quick API integration test — run against the live server."""
import json
import sys
try:
    import urllib.request
    import urllib.error
except ImportError:
    print("ERROR: urllib not available")
    sys.exit(1)

BASE = "http://localhost:8000"

def get(path):
    req = urllib.request.Request(f"{BASE}{path}")
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

def post(path, data):
    body = json.dumps(data).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

results = []

def test(name, fn):
    try:
        result = fn()
        results.append(("PASS", name))
        print(f"  ✅ {name}")
        return result
    except Exception as e:
        results.append(("FAIL", name, str(e)))
        print(f"  ❌ {name}: {e}")
        return None

print("\n══════════════════════════════════════════")
print("  DevSuggestions — API Integration Tests")
print("══════════════════════════════════════════\n")

# 1. Health
test("Health check", lambda: get("/api/health"))

# 2. Connect
repo_path = "/home/zoro/Downloads/google hack"
connect_result = test("Connect to repo", lambda: post("/api/connect", {"path": repo_path}))

# 3. Repo info
test("Get repo info", lambda: get("/api/repo/info"))

# 4. List files
test("List files", lambda: get("/api/files"))

# 5. Analyze
test("Analyze repository", lambda: get("/api/analyze"))

# 6. Generate suggestions
sug_result = test("Generate suggestions", lambda: get("/api/suggestions"))

# 7. Generate draft change
if sug_result and sug_result.get("suggestions"):
    first_id = sug_result["suggestions"][0]["id"]
    test(f"Generate draft for {first_id}", lambda: post("/api/generate-change", {"suggestion_id": first_id}))
    test(f"Apply change {first_id}", lambda: post("/api/apply-change", {"suggestion_id": first_id}))

# 8. Stats
test("Get stats", lambda: get("/api/stats"))

# Summary
print("\n══════════════════════════════════════════")
passed = sum(1 for r in results if r[0] == "PASS")
failed = sum(1 for r in results if r[0] == "FAIL")
print(f"  Results: {passed} passed, {failed} failed, {len(results)} total")
print("══════════════════════════════════════════\n")

if failed:
    sys.exit(1)
