
import difflib
import re
from pathlib import Path


class ProposalError(ValueError):
    pass


def make_diff(original: str, proposed: str, file_path: str) -> str:
    return "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            proposed.splitlines(keepends=True),
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
        )
    )


def apply_package_upgrades(
    requirements: str,
    upgrades: list[dict]
) -> str:

    for upgrade in upgrades:

        pattern = re.compile(
            rf"^{re.escape(upgrade['package'])}\s*==\s*\S+",
            re.MULTILINE | re.IGNORECASE
        )

        new_line = (
            f"{upgrade['package']}=="
            f"{upgrade['recommended_version']}"
        )

        requirements, count = pattern.subn(
            lambda _m: new_line,
            requirements
        )

        if count == 0:
            raise ProposalError(
                f"{upgrade['package']} is not pinned "
                "in requirements.txt"
            )

    return requirements


def build_proposal(
    repo_path: str,
    vuln_file: str,
    fix: dict
) -> dict:

    base = Path(repo_path).resolve()

    file_path = (
        "requirements.txt"
        if fix.get("package_upgrades")
        else vuln_file
    )

    if not file_path:
        raise ProposalError(
            "This finding has no file to change"
        )

    target = (base / file_path).resolve()

    if not target.is_relative_to(base) or not target.is_file():
        raise ProposalError(
            f"File not found: {file_path}"
        )

    original = target.read_text(errors="replace")

    if fix.get("package_upgrades"):

        proposed = apply_package_upgrades(
            original,
            fix["package_upgrades"]
        )

    else:

        snippet = fix.get("original_code_snippet") or ""

        if not snippet or snippet not in original:
            raise ProposalError(
                "The AI's original snippet was not found "
                "in the file - needs manual review"
            )

        proposed = original.replace(
            snippet,
            fix.get("recommended_code_snippet") or "",
            1
        )

    return {
        "file_path": file_path,
        "original_code": original,
        "proposed_code": proposed,
        "diff": make_diff(
            original,
            proposed,
            file_path
        ),
    }


def create_proposal(original_code, proposed_code):

    return {
        "original_code": original_code,
        "proposed_code": proposed_code,
        "status": "Pending review"
    }


def review_proposal(proposal, decision):

    if decision == "accept":
        proposal["status"] = "Accepted"

    elif decision == "reject":
        proposal["status"] = "Rejected"

    else:
        proposal["status"] = "Pending review"

    return proposal
