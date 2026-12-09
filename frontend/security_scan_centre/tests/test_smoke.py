import json

from security_scan_centre.backend import recommendations as ai_backend
from security_scan_centre.backend import scanner
from security_scan_centre.models import Vulnerability

SCORES = {
    "security": 2, "code_quality": 3, "readability": 3, "error_handling": 2,
    "maintainability": 3, "performance": 3, "compatibility": 3, "scalability": 3,
}
GOOD_AI_ANSWER = {
    "issue_explanation": "User input is placed straight into an SQL string.",
    "risk_description": "An attacker can read or change database data (SQL injection).",
    "owasp_category": "A03:2021 Injection",
    "evidence": ["app/users.py line 2 builds the query with an f-string"],
    "fixes": [
        {
            "title": "Use a parameterised query",
            "explanation": "Pass the value separately from the SQL text.",
            "why_recommended": "The database driver escapes the value, which removes the injection.",
            "original_code_snippet": "return db.execute(f\"SELECT * FROM users WHERE name = '{name}'\")",
            "recommended_code_snippet": 'return db.execute("SELECT * FROM users WHERE name = ?", (name,))',
            "package_upgrades": None,
            "confidence": 0.9,
            "preferred": True,
        }
    ],
    "quality_before": SCORES,
    "quality_after": {**SCORES, "security": 5},
    "human_review_notes": "Check the database driver uses ? placeholders.",
}


def add_repo(client):
    response = client.post("/api/repositories", json={"name": "demo", "path": "demo"})
    assert response.status_code == 201
    return response.json()["id"]


def add_vulnerability(session_factory, repo_id, **overrides):
    values = dict(
        repository_id=repo_id, snyk_id="python/Sqli", source="snyk_code",
        title="SQL Injection", severity="high", description="Unsanitised input",
        file_path="app/users.py", line_number=2,
    )
    values.update(overrides)
    with session_factory() as db:
        vuln = Vulnerability(**values)
        db.add(vuln)
        db.commit()
        return vuln.id


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_add_and_list_repository(client):
    add_repo(client)
    repos = client.get("/api/repositories").json()
    assert len(repos) == 1
    assert repos[0]["status"] == "Not scanned"
    assert repos[0]["health_score"] == 100
    assert repos[0]["open_vulnerabilities"] == 0


def test_repository_outside_repos_folder_is_rejected(client):
    response = client.post("/api/repositories", json={"name": "evil", "path": "../../etc"})
    assert response.status_code == 400


def test_vulnerability_filter_search_and_summary(client, session_factory):
    repo_id = add_repo(client)
    add_vulnerability(session_factory, repo_id, severity="critical", title="Hardcoded secret")
    add_vulnerability(session_factory, repo_id, severity="low", title="Weak hash", snyk_id="python/Hash")

    assert len(client.get("/api/vulnerabilities", params={"severity": "critical"}).json()) == 1
    assert len(client.get("/api/vulnerabilities", params={"q": "hash"}).json()) == 1
    summary = client.get("/api/vulnerabilities/summary").json()
    assert summary["critical"] == 1 and summary["low"] == 1 and summary["total"] == 2
    # sorted most severe first
    assert client.get("/api/vulnerabilities").json()[0]["severity"] == "critical"


def test_ai_not_configured_returns_clear_status(client, session_factory, monkeypatch):
    def not_configured(prompt):
        raise ai_backend.AIUnavailable("AI is not configured: GEMINI_API_KEY is missing.")

    monkeypatch.setattr(ai_backend, "call_gemini", not_configured)
    vuln_id = add_vulnerability(session_factory, add_repo(client))
    response = client.post(f"/api/vulnerabilities/{vuln_id}/recommendations")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ai_unavailable"
    assert body["recommendation"] is None
    assert "GEMINI_API_KEY" in body["error_message"]


def test_ai_garbage_answer_is_handled(client, session_factory, monkeypatch):
    monkeypatch.setattr(ai_backend, "call_gemini", lambda prompt: "Sorry, I cannot help with that.")
    vuln_id = add_vulnerability(session_factory, add_repo(client))
    body = client.post(f"/api/vulnerabilities/{vuln_id}/recommendations").json()
    assert body["status"] == "invalid_response"
    assert body["recommendation"] is None


def test_unknown_vulnerability_returns_404(client):
    assert client.post("/api/vulnerabilities/999/recommendations").status_code == 404


def test_full_flow_recommend_propose_validate_approve(client, session_factory, monkeypatch):
    monkeypatch.setattr(ai_backend, "call_gemini", lambda prompt: json.dumps(GOOD_AI_ANSWER))
    # no real Snyk in tests: pretend the re-scan completes and finds nothing
    monkeypatch.setattr(
        scanner, "run_snyk_scan",
        lambda path, kind: [{"kind": kind, "status": "Complete", "results": {"runs": []}, "error": None}],
    )
    vuln_id = add_vulnerability(session_factory, add_repo(client))

    result = client.post(f"/api/vulnerabilities/{vuln_id}/recommendations").json()
    assert result["status"] == "success"
    rec = result["recommendation"]
    assert rec["payload"]["fixes"][0]["preferred"] is True
    assert rec["payload"]["owasp_category"] == "A03:2021 Injection"

    proposal = client.post("/api/proposals", json={"recommendation_id": rec["id"], "fix_index": 0})
    assert proposal.status_code == 201
    proposal = proposal.json()
    assert "?" in proposal["proposed_code"] and "?" not in proposal["original_code"]
    assert proposal["diff"].startswith("--- a/app/users.py")

    # the human cannot approve before validation has run
    approve = {"decision": "approve", "reviewer": "alice", "comments": ""}
    assert client.post(f"/api/proposals/{proposal['id']}/approval", json=approve).status_code == 409

    validation = client.post(f"/api/proposals/{proposal['id']}/validate")
    assert validation.status_code == 201
    # the demo repo has no tests, so the result needs a human look
    assert validation.json()["overall"] == "Requires review"

    # approving a non-passing fix needs an explicit override plus a written reason
    assert client.post(f"/api/proposals/{proposal['id']}/approval", json=approve).status_code == 409
    override = {**approve, "override_validation": True, "comments": "Reviewed by hand, no tests exist"}
    assert client.post(f"/api/proposals/{proposal['id']}/approval", json=override).status_code == 201

    assert client.get(f"/api/vulnerabilities/{vuln_id}").json()["status"] == "approved"
    workbench = client.get(f"/api/vulnerabilities/{vuln_id}/workbench").json()
    assert workbench["latest_validation"]["overall"] == "Requires review"
    assert workbench["proposals"][0]["status"] == "Approved"