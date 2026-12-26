"""Optional adaptive planning from already-observed quota evidence. No host calls."""
from datetime import datetime, timedelta
from always_on import HostState, Turn, assess_turn
from efficiency import plan_calls
from usage import REMAINING, aware, nonempty, valid

# Local, configurable planning defaults, not ChatGPT plan limits.
DEFAULT_MAX_AGE = timedelta(minutes=15)
LIMITS = {"critical": 0, "low": 1}


def pressure(observations, *, scope, now, max_age=DEFAULT_MAX_AGE):
    """Use only authorized, current-window, source-timestamped remaining percent.

    At least one valid low value can justify caution; two valid normal values
    are needed to report normal. Conflicting fresh evidence for a metric is unknown.
    """
    if not nonempty(scope) or not aware(now):
        raise ValueError("verified scope and timezone-aware time required")
    if not isinstance(max_age, timedelta) or not timedelta(0) < max_age <= timedelta(hours=1):
        raise ValueError("max_age must be positive and at most one hour")
    groups = {metric: [] for metric in REMAINING}
    for x in observations:
        if (valid(x) and x.kind == "snapshot" and x.metric in REMAINING
                and x.account_scope == scope and x.window_start <= now < x.window_end
                and timedelta(0) <= now - x.as_of <= max_age):
            groups[x.metric].append(x)
    levels = {}
    for metric, items in groups.items():
        if not items:
            continue
        if len({(x.source, x.window_start, x.window_end, x.denominator) for x in items}) != 1:
            continue
        latest_time = max(x.as_of for x in items)
        latest = [x for x in items if x.as_of == latest_time]
        if len({(x.value, x.resolution) for x in latest}) != 1:
            continue
        x = latest[0]
        lower = max(0, x.value - x.resolution)
        levels[metric] = ("critical" if lower <= 10 else "low" if lower <= 25 else "normal")
    state = ("critical" if "critical" in levels.values() else
             "low" if "low" in levels.values() else
             "normal" if len(levels) == 2 else "unknown")
    return {"pressure": state, "verified_windows": tuple(sorted(levels)),
            "account_savings": None, "freshness_seconds": max_age.total_seconds()}


def adaptive_plan(turn: Turn, calls, *, optional_limit: int, observations=(),
                  scope=None, now=None, host=HostState(), options=None,
                  max_age=DEFAULT_MAX_AGE):
    """Re-use existing safety floor and dependency-aware planner, never execute."""
    if type(optional_limit) is not int or optional_limit < 0:
        raise ValueError("invalid optional limit")
    route = assess_turn(host, turn, options)
    p = {"pressure": "unknown", "verified_windows": (), "account_savings": None}
    if turn.opt_out or turn.task is None:
        return {"routing": route, **p, "plan": None, "optional_limit": optional_limit,
                "actual_host_switch": False, "extra_usage_calls": 0}
    # Ordinary requests must not fetch usage data merely to make a plan.
    if scope is not None and now is not None:
        p = pressure(observations, scope=scope, now=now, max_age=max_age)
    cap = optional_limit
    if turn.profile != "quality" and p["pressure"] in LIMITS:
        cap = min(cap, LIMITS[p["pressure"]])
    return {"routing": route, **p, "plan": plan_calls(calls, cap),
            "optional_limit": cap, "actual_host_switch": False,
            "extra_usage_calls": 0}
