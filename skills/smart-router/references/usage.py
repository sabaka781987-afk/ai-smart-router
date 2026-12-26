"""Optional validation of authorized, user-visible usage evidence; no host API."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

USED = {"five_hour_used_pct", "weekly_used_pct"}
REMAINING = {"five_hour_remaining_pct", "weekly_remaining_pct"}
METRICS = USED | REMAINING | {"credits_used", "message_count"}


def aware(x):
    return isinstance(x, datetime) and x.tzinfo is not None and x.utcoffset() is not None


def number(x):
    try:
        return type(x) in (float, int) and isfinite(x) and x >= 0
    except OverflowError:
        return False


def nonempty(x):
    return isinstance(x, str) and bool(x.strip())


def installation_status(*, ui_toggle=None, ui_version=None, expected_version=None,
                        app_permission_status=None):
    """App-permission endpoint is not a skill installation probe."""
    status = "unknown"
    if nonempty(ui_version) and type(ui_toggle) is bool:
        status = "enabled" if ui_toggle else "disabled"
    return {
        "installation": status,
        "expected_version_confirmed": bool(status != "unknown" and
                                           nonempty(expected_version) and ui_version == expected_version),
        "app_permission_status": app_permission_status,
        "per_turn_activation": "unknown",
        "automatic_switch": "unknown",
    }


@dataclass(frozen=True)
class Activity:
    plugin_id: str
    observed_plugin_id: str
    start: datetime
    end: datetime
    as_of: datetime
    event_time: datetime | None
    authorized: bool
    complete: bool
    evidence: str


def activity_status(a):
    """An aggregate absence never proves skill did not activate."""
    if not isinstance(a, Activity) or a.authorized is not True:
        return "unknown"
    if not all(map(aware, (a.start, a.end, a.as_of))) or not a.start < a.end <= a.as_of:
        return "unknown"
    if not nonempty(a.evidence) or not nonempty(a.plugin_id):
        return "unknown"
    if (a.observed_plugin_id == a.plugin_id and aware(a.event_time)
            and a.start <= a.event_time < a.end):
        return "recorded_activity"
    return "unknown"


@dataclass(frozen=True)
class Usage:
    metric: str
    value: float
    resolution: float
    source: str
    account_scope: str
    window_start: datetime
    window_end: datetime
    as_of: datetime
    authorized: bool
    complete: bool
    evidence: str
    kind: str = "snapshot"
    chat_id: str = ""
    cohort: str = ""
    denominator: str = ""
    quality_passed: bool = False


def valid(u):
    if not isinstance(u, Usage) or not isinstance(u.metric, str) or u.metric not in METRICS:
        return False
    if not (number(u.value) and number(u.resolution) and u.resolution > 0):
        return False
    if u.metric in REMAINING and u.value > 100:
        return False
    if u.metric == "message_count" and int(u.value) != u.value:
        return False
    if u.authorized is not True or u.complete is not True:
        return False
    if not all(nonempty(i) for i in (u.source, u.account_scope, u.evidence)):
        return False
    if not all(map(aware, (u.window_start, u.window_end, u.as_of))):
        return False
    if not u.window_start < u.window_end:
        return False
    if u.kind == "snapshot":
        return (u.window_start <= u.as_of < u.window_end
                and (u.metric not in USED | REMAINING or nonempty(u.denominator)))
    if u.kind == "chat":
        return (u.metric not in REMAINING and u.as_of >= u.window_end
                and all(nonempty(i) for i in (u.chat_id, u.cohort, u.denominator))
                and u.quality_passed is True)
    return False


def compare(before, after):
    """Return display-metric difference only; never tokens or causal savings."""
    result = {"comparable": False, "difference": None,
              "metric": None, "unit": None, "direction": "unknown",
              "token_savings": None, "causal_attribution": None}
    if not valid(before) or not valid(after):
        return result
    if any(getattr(before, k) != getattr(after, k)
           for k in ("kind", "metric", "source", "account_scope")):
        return result
    if before.evidence == after.evidence or before.denominator != after.denominator:
        return result
    if before.kind == "snapshot":
        if (before.window_start, before.window_end) != (after.window_start, after.window_end):
            return result
        if before.as_of >= after.as_of:
            return result
    else:
        if before.chat_id == after.chat_id or before.cohort != after.cohort:
            return result
        if before.denominator != after.denominator:
            return result
        if (before.window_end - before.window_start) != (after.window_end - after.window_start):
            return result
    diff = after.value - before.value
    if not isfinite(diff):
        return result
    uncertainty = before.resolution + after.resolution
    if not isfinite(uncertainty):
        return result
    direction = "within_display_precision" if abs(diff) <= uncertainty else (
        "increased" if diff > 0 else "decreased")
    return dict(result, comparable=True, difference=diff, metric=before.metric,
                unit="percentage_points" if before.metric in USED | REMAINING else
                ("credits" if before.metric == "credits_used" else "messages"),
                direction=direction)


@dataclass(frozen=True)
class ChatAudit:
    """Evidence about a completed task in an authorized chat-level usage view."""
    usage: Usage | None
    target_chat: str
    task_start: datetime
    task_end: datetime
    observed_at: datetime
    authorized: bool
    row_visible: bool
    identity_verified: bool
    source_as_of_verified: bool


def chat_audit(a):
    """No record, stale view, title-only identity, or aggregate means unknown."""
    def unknown(reason):
        return {"status": "unknown", "reason": reason, "value": None, "metric": None}
    if not isinstance(a, ChatAudit) or a.authorized is not True:
        return unknown("unauthorized_or_missing")
    if a.row_visible is not True:
        return unknown("row_not_observed")
    u = a.usage
    if not isinstance(u, Usage) or u.authorized is not True:
        return unknown("unauthorized_or_missing")
    if u.kind != "chat":
        return unknown("not_chat_level")
    if (a.identity_verified is not True or not nonempty(a.target_chat)
            or u.chat_id != a.target_chat):
        return unknown("identity_unverified")
    if a.source_as_of_verified is not True:
        return unknown("source_time_unknown")
    if not all(map(aware, (a.task_start, a.task_end, a.observed_at,
                           u.as_of, u.window_start, u.window_end))):
        return unknown("invalid_timestamps")
    if not a.task_start < a.task_end <= a.observed_at or u.as_of > a.observed_at:
        return unknown("invalid_chronology")
    if u.as_of < a.task_end:
        return unknown("source_predates_completion")
    if not u.window_start <= a.task_start < a.task_end <= u.window_end:
        return unknown("task_not_covered")
    if u.complete is not True or u.as_of < u.window_end:
        return unknown("incomplete_window")
    if not valid(u):
        return unknown("invalid_metric_or_quality")
    return {"status": "observed", "reason": None, "value": u.value, "metric": u.metric}


def compare_chat_audits(before, after):
    """Only matched independent chat records; no token or causal inference."""
    first, second = chat_audit(before), chat_audit(after)
    if first["status"] != "observed" or second["status"] != "observed":
        return dict(compare(None, None), reason="missing_verified_pair",
                    before_status=first, after_status=second)
    if before.task_end > after.task_start:
        return dict(compare(None, None), reason="tasks_not_sequential",
                    before_status=first, after_status=second)
    result = compare(before.usage, after.usage)
    return dict(result, reason=None if result["comparable"] else "pair_mismatch",
                before_status=first, after_status=second)
