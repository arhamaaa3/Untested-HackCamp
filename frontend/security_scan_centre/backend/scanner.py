
import json
import os
import shutil
import subprocess
from pathlib import Path

from security_scan_centre.backend.repository import (
    health_score,
    resolve_repo_path,
    open_severity_counts,
    security_status,
)
from security_scan_centre.config import settings
from security_scan_centre.database import SessionLocal
from security_scan_centre.models import Repository, Scan, Vulnerability, now


COMMANDS = {
    "open_source": [
        "snyk",
        "test",
        "--file=requirements.txt",
        "--package-manager=pip",
        "--skip-unresolved",
        "--json",
    ],
    "source_only": ["snyk", "code", "test", "--json"],
}

SOURCE_FOR_KIND = {
    "open_source": "snyk_oss",
    "source_only": "snyk_code",
}

LEVEL_TO_SEVERITY = {
    "error": "high",
    "warning": "medium",
    "note": "low",
}

CWE_TO_OWASP = {
    "CWE-22": "A01:2021 Broken Access Control",
    "CWE-284": "A01:2021 Broken Access Control",
    "CWE-639": "A01:2021 Broken Access Control",
    "CWE-327": "A02:2021 Cryptographic Failures",
    "CWE-916": "A02:2021 Cryptographic Failures",
    "CWE-89": "A03:2021 Injection",
    "CWE-78": "A03:2021 Injection",
    "CWE-79": "A03:2021 Injection",
    "CWE-94": "A03:2021 Injection",
    "CWE-798": "A07:2021 Identification and Authentication Failures",
    "CWE-287": "A07:2021 Identification and Authentication Failures",
    "CWE-502": "A08:2021 Software and Data Integrity Failures",
    "CWE-532": "A09:2021 Security Logging and Monitoring Failures",
    "CWE-918": "A10:2021 Server-Side Request Forgery",
}


def run_snyk_scan(repository_path, scan_type):
    repository = Path(repository_path).resolve()

    if not repository.is_dir():
        raise ValueError("Repository does not exist")

    if scan_type == "full":
        kinds = ["open_source", "source_only"]

    elif scan_type in COMMANDS:
        kinds = [scan_type]

    else:
        raise ValueError("Invalid scan type")

    # Locate the Snyk executable on the current computer.
    executable = shutil.which("snyk")

    if executable is None:
        raise FileNotFoundError(
            "The backend could not find Snyk on its PATH."
        )

    env = dict(os.environ)

    if settings.SNYK_TOKEN:
        env["SNYK_TOKEN"] = settings.SNYK_TOKEN

    results = []

    for kind in kinds:
        command = [executable, *COMMANDS[kind][1:]]

        try:
            process = subprocess.run(
                command,
                cwd=repository,
                capture_output=True,
                text=True,
                timeout=300,
                shell=False,
                env=env,
            )

            try:
                scan_data = json.loads(process.stdout)

            except json.JSONDecodeError:
                scan_data = None

            ok = (
                process.returncode in (0, 1)
                and scan_data is not None
            )

            results.append({
                "kind": kind,
                "status": "Complete" if ok else "Failed",
                "results": scan_data,
                "error": (
                    None if ok
                    else (process.stderr or process.stdout)[-2000:]
                ),
            })

        except subprocess.TimeoutExpired:
            results.append({
                "kind": kind,
                "status": "Failed",
                "results": None,
                "error": "Scan timed out",
            })

        except FileNotFoundError as exc:
            results.append({
                "kind": kind,
                "status": "Failed",
                "results": None,
                "error": f"Could not start Snyk: {exc}",
            })

    return results


def parse_open_source(data):
    projects = data if isinstance(data, list) else [data]

    findings = []
    seen = set()

    for project in projects:
        for vulnerability in project.get("vulnerabilities", []):

            key = (
                vulnerability.get("id"),
                vulnerability.get("packageName")
            )

            if key in seen:
                continue

            seen.add(key)

            identifiers = vulnerability.get("identifiers") or {}
            cwes = identifiers.get("CWE") or []

            findings.append({
                "snyk_id": vulnerability.get("id"),
                "source": "snyk_oss",
                "title": (
                    vulnerability.get("title")
                    or vulnerability.get("id")
                ),
                "severity": (
                    vulnerability.get("severity") or "low"
                ).lower(),
                "description": (
                    vulnerability.get("description") or ""
                )[:4000],
                "file_path": "requirements.txt",
                "line_number": None,
                "package": vulnerability.get("packageName"),
                "current_version": vulnerability.get("version"),
                "fixed_in": (
                    ", ".join(vulnerability.get("fixedIn") or [])
                    or None
                ),
                "cwe": ", ".join(cwes) or None,
            })

    return findings


def parse_code(sarif):
    findings = []

    for run in sarif.get("runs", []):
        driver = run.get("tool", {}).get("driver", {})

        rules = {
            rule["id"]: rule
            for rule in driver.get("rules", [])
        }

        for result in run.get("results", []):
            rule_id = result.get("ruleId")
            rule = rules.get(rule_id, {})

            first_location = (
                result.get("locations") or [{}]
            )[0]

            location = first_location.get(
                "physicalLocation", {}
            )

            cwes = rule.get("properties", {}).get("cwe") or []

            findings.append({
                "snyk_id": rule_id,
                "source": "snyk_code",
                "title": (
                    rule.get("shortDescription", {}).get("text")
                    or rule_id
                ),
                "severity": LEVEL_TO_SEVERITY.get(
                    result.get("level"),
                    "low"
                ),
                "description": result.get(
                    "message", {}
                ).get("text"),
                "file_path": location.get(
                    "artifactLocation", {}
                ).get("uri"),
                "line_number": location.get(
                    "region", {}
                ).get("startLine"),
                "package": None,
                "current_version": None,
                "fixed_in": None,
                "cwe": ", ".join(cwes) or None,
            })

    return findings


def owasp_for(finding):
    if finding["source"] == "snyk_oss":
        return "A06:2021 Vulnerable and Outdated Components"

    for cwe in (finding.get("cwe") or "").split(", "):
        if cwe in CWE_TO_OWASP:
            return CWE_TO_OWASP[cwe]

    return None


def parse_results(kind, data):
    if kind == "open_source":
        return parse_open_source(data)

    return parse_code(data)


def run_scan_job(scan_id: int):
    db = SessionLocal()

    try:
        scan = db.get(Scan, scan_id)
        repo = db.get(Repository, scan.repository_id)

        scan.status = "Running"
        scan.progress = 10

        db.commit()

        # Resolve the repository path on the current computer.
        # This allows the project to be moved or shared.
        results = run_snyk_scan(
            str(resolve_repo_path(repo.path)),
            scan.scan_type
        )

        findings = []
        errors = []
        scanned_sources = []

        for index, result in enumerate(results, start=1):

            if result["status"] == "Complete":

                findings.extend(
                    parse_results(
                        result["kind"],
                        result["results"]
                    )
                )

                scanned_sources.append(
                    SOURCE_FOR_KIND[result["kind"]]
                )

            else:
                errors.append(result["error"])

            scan.progress = 10 + int(
                80 * index / len(results)
            )

            db.commit()

        seen_ids = set()

        for finding in findings:

            finding["owasp_category"] = owasp_for(finding)

            existing = db.query(Vulnerability).filter_by(
                repository_id=repo.id,
                snyk_id=finding["snyk_id"],
                file_path=finding["file_path"],
                line_number=finding["line_number"],
                package=finding["package"],
            ).first()

            if existing:

                existing.scan_id = scan.id

                if existing.status == "resolved":
                    existing.status = "open"
                    existing.resolved_at = None

                seen_ids.add(existing.id)

            else:

                vulnerability = Vulnerability(
                    repository_id=repo.id,
                    scan_id=scan.id,
                    **finding,
                )

                db.add(vulnerability)
                db.flush()

                seen_ids.add(vulnerability.id)

        if scanned_sources:

            resolved_findings = db.query(Vulnerability).filter(
                Vulnerability.repository_id == repo.id,
                Vulnerability.source.in_(scanned_sources),
                Vulnerability.status != "resolved",
                Vulnerability.id.notin_(seen_ids or {-1}),
            ).all()

            for vulnerability in resolved_findings:
                vulnerability.status = "resolved"
                vulnerability.resolved_at = now()

        db.flush()

        counts = open_severity_counts(db, repo.id)

        repo.health_score = health_score(counts)
        repo.status = security_status(counts)
        repo.last_scan_at = now()

        scan.issues_found = len(findings)
        scan.progress = 100

        scan.status = (
            "Failed"
            if errors and not scanned_sources
            else "Complete"
        )

        scan.error = "\n".join(
            error for error in errors if error
        ) or None

        scan.finished_at = now()

        db.commit()

    except Exception as exc:

        db.rollback()

        scan = db.get(Scan, scan_id)

        if scan is not None:
            scan.status = "Failed"
            scan.error = str(exc)
            scan.finished_at = now()

            db.commit()

    finally:
        db.close()
