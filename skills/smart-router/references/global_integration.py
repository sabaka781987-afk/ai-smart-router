"""Offline helpers for an explicitly authorized append/readback, never edit host settings."""
import re
from dataclasses import dataclass

MARKERS = re.compile(r"AI\s+Smart\s+Router|Instant\s+First", re.I)


@dataclass(frozen=True)
class Merge:
    status: str
    text: str
    added: bool


def prepare_append(existing, instruction, *, authorized=False, max_chars=None):
    """Preserve all original characters; never automatically rewrite another rule."""
    if not isinstance(existing, str) or not isinstance(instruction, str):
        raise ValueError("text required")
    if max_chars is not None and (type(max_chars) is not int or max_chars < 1):
        raise ValueError("invalid verified limit")
    if authorized is not True:
        return Merge("authorization_required", existing, False)
    if not instruction.strip() or not MARKERS.search(instruction):
        return Merge("invalid_instruction", existing, False)
    if instruction in existing:
        return Merge("already_present", existing, False)
    if MARKERS.search(existing):
        return Merge("existing_strategy_review", existing, False)
    merged = existing + ("\n\n" if existing else "") + instruction
    if max_chars is not None and len(merged) > max_chars:
        return Merge("limit_review", existing, False)
    return Merge("ready_for_manual_save", merged, True)


def verify_readback(existing, intent, observed, *, authorized=False,
                    reopened=False, same_account=False):
    """Verify exact supplied UI readback; not a model efficacy or activation test."""
    valid = (isinstance(existing, str) and isinstance(intent, Merge)
             and isinstance(observed, str) and authorized is True
             and reopened is True and same_account is True
             and intent.status in ("ready_for_manual_save", "already_present")
             and intent.text.startswith(existing))
    exact = bool(valid and observed == intent.text)
    return {"readback_verified": exact,
            "original_preserved": bool(exact and observed.startswith(existing)),
            "implicit_activation": None, "actual_host_switch": None,
            "account_savings": None}
