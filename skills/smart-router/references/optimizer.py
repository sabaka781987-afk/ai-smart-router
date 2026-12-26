"""Offline v0.3 reference policy; no network, host control, or account telemetry."""
from dataclasses import dataclass
import re
from router import Task, route, LEVELS

@dataclass(frozen=True)
class ModelOption:
    label: str
    mode: str
    capabilities: frozenset[str] = frozenset()
    available: bool = True

def choose_available(task: Task, options: list[ModelOption], required=frozenset(),
                     profile: str = "balanced") -> dict:
    """Option labels and capabilities must come from user-visible verified facts."""
    if profile not in ("economy", "balanced", "quality"):
        raise ValueError("invalid profile")
    if any(not x.label.strip() or x.mode not in LEVELS for x in options):
        raise ValueError("invalid option")
    decision = route(task)
    mode = decision["recommended"]
    # Quality changes verification depth, never silently selects a higher model.
    floor = LEVELS.index(mode)
    eligible = [x for x in options if x.available and required.issubset(x.capabilities)
                and LEVELS.index(x.mode) >= floor]
    selected = min(eligible, key=lambda x: LEVELS.index(x.mode), default=None)
    if selected and LEVELS.index(selected.mode) > floor:
        decision["recommended"] = selected.mode
        decision["reasons"] = decision["reasons"] + ["verified availability or required capability"]
        if task.requested_mode and LEVELS.index(task.requested_mode) < LEVELS.index(selected.mode):
            decision["preference_conflict"] = True
        if not (task.work_complete and task.next_simple and not task.elevated_pending):
            decision["return_to_instant_advice"] = False
    if options and not any(x.available and x.mode == "instant" for x in options):
        decision["return_to_instant_advice"] = False
    return {**decision, "profile": profile, "available_label": selected.label if selected else None,
            "available_mode": selected.mode if selected else None,
            "availability": "selected" if selected else ("unknown" if not options else "no_suitable_option"),
            "verification": "expanded" if profile == "quality" else "essential",
            "actual_host_switch": False}

@dataclass(frozen=True)
class PromptBlock:
    text: str
    role: str = "context"
    essential: bool = True
    verified_irrelevant: bool = False
    dedup_safe: bool = False
    source: str = ""
    uncertain: bool = False

def count_text(text: str) -> dict:
    return {"characters": len(text), "utf8_bytes": len(text.encode("utf-8")),
            "words": len(re.findall(r"\S+", text))}

def optimize_blocks(blocks: list[PromptBlock]) -> dict:
    """Remove only caller-verified irrelevant blocks or explicitly safe exact duplicates.
    Preserve full text, order, provenance and all essential or uncertain blocks.
    No token count or semantic-equivalence claim.
    """
    retained = []; seen = set(); removed = []
    for i, block in enumerate(blocks):
        if not isinstance(block.text, str):
            raise TypeError("text must be str")
        key = (block.text, block.role, block.essential, block.source, block.uncertain,
               block.verified_irrelevant, block.dedup_safe)
        if block.verified_irrelevant and not block.essential and not block.uncertain:
            removed.append({"index": i, "reason": "verified_irrelevant"}); continue
        if key in seen and block.dedup_safe and not block.uncertain:
            removed.append({"index": i, "reason": "explicitly_safe_exact_duplicate"}); continue
        seen.add(key); retained.append(block)
    before = "\n\n".join(b.text for b in blocks)
    after = "\n\n".join(b.text for b in retained)
    b, a = count_text(before), count_text(after)
    savings = b["characters"] - a["characters"]
    return {"optimized_text": after, "before": b, "after": a,
            "characters_removed": savings,
            "character_reduction_pct": round(100 * savings / b["characters"], 2) if b["characters"] else 0.0,
            "removed": removed, "retained": retained,
            "token_count": None, "actual_account_savings": None}

def evaluate_sequence(turns: list[Task], options: list[ModelOption], profile="balanced") -> list[dict]:
    """Evaluate every turn independently; never propagate a recommended mode as actual mode."""
    return [choose_available(task, options, profile=profile) for task in turns]
