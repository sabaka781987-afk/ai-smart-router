"""Offline reference policy. Does not access ChatGPT, account settings or the network."""
from dataclasses import dataclass
import json

LEVELS = ("instant", "medium", "high")
@dataclass(frozen=True)
class Task:
    complexity: str = "simple"
    risk: str = "ordinary"
    uncertainty: bool = False
    repeated_failure: bool = False
    tool_floor: str = "instant"
    requested_mode: str | None = None
    current_mode: str | None = None
    work_complete: bool = False
    elevated_pending: bool = False
    next_simple: bool = False

def route(t: Task) -> dict:
    if t.complexity not in ("simple", "multi", "complex") or t.risk not in ("ordinary", "high"):
        raise ValueError("invalid feature")
    for mode in (t.tool_floor, t.requested_mode, t.current_mode):
        if mode is not None and mode not in LEVELS:
            raise ValueError("invalid mode")
    n = {"simple": 0, "multi": 1, "complex": 2}[t.complexity]
    reasons = ["task complexity"]
    for enabled, floor, reason in [
        (t.risk == "high", 1, "consequential risk"),
        (t.uncertainty, 1, "unresolved uncertainty"),
        (t.repeated_failure, 1, "repeated failure"),
        (t.elevated_pending, 1, "elevated work pending"),
        (True, LEVELS.index(t.tool_floor), "required tool capability"),
    ]:
        if enabled and floor > n:
            n = floor; reasons.append(reason)
    recommended = LEVELS[n]
    # Explicit higher preference is respected; low preference cannot hide a capability/risk floor.
    if t.requested_mode is not None and LEVELS.index(t.requested_mode) > n:
        recommended = t.requested_mode
        reasons.append("explicit preference")
    mismatch = t.requested_mode is not None and LEVELS.index(t.requested_mode) < n
    elevated = t.current_mode in ("medium", "high") or recommended in ("medium", "high")
    # Current request is independently assessed; completed work cannot imply an actual host switch.
    advise = (t.requested_mode not in ("medium", "high") and not t.elevated_pending and
              ((t.current_mode in ("medium", "high") and recommended == "instant") or
               (t.work_complete and t.next_simple and elevated)))
    return {"recommended": recommended, "reasons": reasons, "preference_conflict": mismatch,
            "return_to_instant_advice": advise, "actual_host_switch": False}

def select_tool(required: str, available: set[str], valid_cached: bool = False,
                preferred: str | None = None) -> str:
    """Input features are selected by the caller; mandatory source/permission checks remain outside."""
    if valid_cached and preferred is None and required in ("stable", "private", "public_fresh"):
        return "reuse"
    groups = {"stable": ("direct",), "private": ("connector",),
              "public_fresh": ("search", "browser"), "live_action": ("browser",),
              "code_files": ("executor",), "specialized": ("specialized",)}
    if required not in groups:
        raise ValueError("unknown capability")
    candidates = groups[required]
    if preferred is not None:
        return preferred if preferred in available and preferred in candidates else "unavailable"
    return next((x for x in candidates if x in available or x == "direct"), "unavailable")

def optimize_context(items: list[dict]) -> list[dict]:
    """Deduplicate exact nonconflicting records; omit only explicitly verified irrelevant records."""
    output = []; seen = set()
    for item in items:
        if item.get("verified_irrelevant") is True and not item.get("essential") and not item.get("uncertain"):
            continue
        key = json.dumps(item, sort_keys=True, ensure_ascii=False)
        if key in seen:
            continue
        seen.add(key); output.append(item.copy())
    return output
