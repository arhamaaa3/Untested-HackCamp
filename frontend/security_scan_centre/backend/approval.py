class ApprovalBlocked(Exception):
    pass


def check_can_approve(latest_validation, decision: str, override: bool, comments: str):
    """The human always decides, but approving an unvalidated or failing fix needs a written reason."""
    if decision != "approve":
        return
    if latest_validation is None:
        raise ApprovalBlocked("Run validation before approving this fix")
    if latest_validation.overall != "Passed" and not (override and (comments or "").strip()):
        raise ApprovalBlocked(
            f"Validation result is '{latest_validation.overall}'. To approve anyway, "
            "set override_validation=true and explain why in comments."
        )