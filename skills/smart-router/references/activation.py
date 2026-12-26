"""Per-response activation evidence. Pure validation, no host access or polling."""
from dataclasses import dataclass
from usage import nonempty

PLUGIN_ID = "plugins_6b2d433b0d408191ba4edb202eb6e0a4"
SKILL_NAME = "smart-router"


@dataclass(frozen=True)
class InvocationObservation:
    conversation_id: str
    response_id: str
    observed_conversation_id: str
    observed_response_id: str
    evidence: str
    source: str = "unknown"
    observed_plugin_id: str = ""
    observed_skill_name: str = ""
    # UI can expose only a display name: caller must have independently verified its
    # mapping to this exact private plugin ID, rather than matching by name alone.
    identity_verified: bool = False
    authorized: bool = False
    observed: bool = False
    listed: bool | None = None
    explicit_mention: bool | None = None
    fresh_ordinary_chat: bool | None = None
    prior_explicit_selection: bool | None = None
    release: str = ""
    release_verified: bool = False


def assess_invocation(o):
    """Report one confirmed response, never coverage of every future response."""
    result = {"activation": "unknown", "invocation": "unknown", "release": None,
              "per_response_only": True, "always_on_verified": False,
              "actual_host_switch": None, "account_savings": None}
    if not isinstance(o, InvocationObservation):
        return result
    if not (o.authorized is True and o.observed is True and o.identity_verified is True
            and o.listed is True and o.source == "response_sources_skills"):
        return result
    if not all(nonempty(x) for x in (o.conversation_id,o.response_id,o.evidence)):
        return result
    if (o.conversation_id != o.observed_conversation_id or o.response_id != o.observed_response_id
            or o.observed_plugin_id != PLUGIN_ID or o.observed_skill_name != SKILL_NAME):
        return result
    result["activation"] = "confirmed"
    if o.release_verified is True and nonempty(o.release):
        result["release"] = o.release
    if o.explicit_mention is True or o.prior_explicit_selection is True:
        result["invocation"] = "explicit"
    elif (o.explicit_mention is False and o.prior_explicit_selection is False
          and o.fresh_ordinary_chat is True):
        result["invocation"] = "implicit_confirmed"
    return result


def summarize_invocations(observations):
    """Deduplicate by verified turn identity; conflicting classifications stay unknown."""
    groups = {}
    for o in observations:
        if not isinstance(o, InvocationObservation):
            continue
        r = assess_invocation(o)
        if r["activation"] != "confirmed":
            continue
        groups.setdefault((o.conversation_id,o.response_id), []).append(r)
    counts = {"confirmed": len(groups), "implicit_confirmed": 0, "explicit": 0,
              "unclassified": 0, "always_on_verified": False, "actual_host_switch": None}
    for group in groups.values():
        kinds = {x["invocation"] for x in group}
        kind = kinds.pop() if len(kinds) == 1 else "unknown"
        counts[kind if kind != "unknown" else "unclassified"] += 1
    return counts
