
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from security_scan_centre.backend import scanner


IGNORE = shutil.ignore_patterns(
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "*.db"
)

REQ_LINE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?\s*(==|>=|<=|~=|!=|<|>)\s*[A-Za-z0-9.*+!_-]+\s*(;.*)?$"
)


def _check(name: str, status: str, detail: str) -> dict:
    return {
        "name": name,
        "status": status,
        "detail": (detail or "")[-1500:]
    }


def _run(cmd, cwd, timeout):
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False
    )


def _build_check(work: Path, proposal) -> dict:
    name = "Build validation"

    if proposal.file_path.endswith(".py"):
        try:
            compile(
                proposal.proposed_code,
                proposal.file_path,
                "exec"
            )
        except SyntaxError as exc:
            return _check(
                name,
                "Failed",
                f"Syntax error in {proposal.file_path}, "
                f"line {exc.lineno}: {exc.msg}"
            )

    if next(work.rglob("*.py"), None) is None:
        return _check(
            name,
            "Requires review",
            "No Python files found, so no build check could run."
        )

    try:
        proc = _run(
            [sys.executable, "-m", "compileall", "-q", "."],
            work,
            120
        )
    except subprocess.TimeoutExpired:
        return _check(name, "Failed", "Build check timed out.")

    if proc.returncode != 0:
        return _check(name, "Failed", proc.stdout + proc.stderr)

    return _check(
        name,
        "Passed",
        "All Python files compile with the change applied."
    )


def _tests_check(work: Path) -> dict:
    name = "Unit tests"

    has_tests = (
        (work / "tests").is_dir()
        or (work / "pytest.ini").exists()
        or any(work.glob("test_*.py"))
    )

    if not has_tests:
        return _check(
            name,
            "Requires review",
            "No tests were found in this repository."
        )

    try:
        proc = _run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-x",
                "-p",
                "no:cacheprovider"
            ],
            work,
            180
        )
    except subprocess.TimeoutExpired:
        return _check(
            name,
            "Failed",
            "Tests timed out after 180 seconds."
        )

    output = proc.stdout + proc.stderr

    if proc.returncode == 0:
        return _check(name, "Passed", output)

    if proc.returncode == 5:
        return _check(
            name,
            "Requires review",
            "pytest found no tests to run."
        )

    return _check(name, "Failed", output)


def _dependency_check(work: Path, proposal) -> dict:
    name = "Dependency validation"

    if proposal.file_path != "requirements.txt":
        return _check(
            name,
            "Passed",
            "This proposal does not change dependencies."
        )

    lines = [
        ln.strip()
        for ln in proposal.proposed_code.splitlines()
        if ln.strip()
        and not ln.strip().startswith(("#", "-"))
    ]

    bad = [ln for ln in lines if not REQ_LINE.match(ln)]

    if bad:
        return _check(
            name,
            "Failed",
            "Invalid requirement lines: " + "; ".join(bad)
        )

    try:
        proc = _run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--dry-run",
                "--disable-pip-version-check",
                "-r",
                "requirements.txt"
            ],
            work,
            120
        )
    except subprocess.TimeoutExpired:
        return _check(
            name,
            "Requires review",
            "The dependency check timed out (network problem?)."
        )

    output = proc.stdout + proc.stderr

    if proc.returncode == 0:
        return _check(
            name,
            "Passed",
            "All requirements resolve together."
        )

    if re.search(
        r"No matching distribution|ResolutionImpossible|conflict",
        output,
        re.IGNORECASE
    ):
        return _check(name, "Failed", output)

    return _check(
        name,
        "Requires review",
        "Could not reach the package index to confirm. " + output
    )


def _still_present(findings, vuln) -> bool:
    for f in findings:

        if f.get("snyk_id") != vuln.snyk_id:
            continue

        if vuln.package and f.get("package") != vuln.package:
            continue

        if vuln.file_path and f.get("file_path") != vuln.file_path:
            continue

        return True

    return False


def _security_check(work: Path, vuln) -> dict:
    name = "Security re-validation"

    kind = (
        "open_source"
        if vuln.source == "snyk_oss"
        else "source_only"
    )

    try:
        result = scanner.run_snyk_scan(str(work), kind)[0]

    except Exception as exc:
        return _check(
            name,
            "Requires review",
            f"Snyk re-scan could not run: {exc}"
        )

    if result["status"] != "Complete":
        return _check(
            name,
            "Requires review",
            f"Snyk re-scan did not complete: {result['error']}"
        )

    findings = scanner.parse_results(
        kind,
        result["results"]
    )

    if _still_present(findings, vuln):
        return _check(
            name,
            "Failed",
            "Snyk still reports this vulnerability after the change."
        )

    return _check(
        name,
        "Passed",
        "Snyk no longer reports this vulnerability after the change."
    )


def _overall(checks: list) -> str:
    statuses = {c["status"] for c in checks}

    if "Failed" in statuses:
        return "Failed"

    if "Requires review" in statuses:
        return "Requires review"

    return "Passed"


def validate_proposal(repo_path: str, proposal, vuln):

    with tempfile.TemporaryDirectory(
        prefix="scan-validate-"
    ) as tmp:

        work = Path(tmp) / "repo"

        shutil.copytree(
            repo_path,
            work,
            ignore=IGNORE
        )

        target = (work / proposal.file_path).resolve()

        if not target.is_relative_to(work.resolve()):
            return "Failed", [
                _check(
                    "Apply change",
                    "Failed",
                    "The file path leaves the repository."
                )
            ]

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        target.write_text(
            proposal.proposed_code,
            encoding="utf-8"
        )

        checks = [
            _build_check(work, proposal),
            _tests_check(work),
            _dependency_check(work, proposal),
            _security_check(work, vuln),
        ]

    return _overall(checks), checks
