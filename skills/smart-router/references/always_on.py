"""Offline v0.5 decision reference: observed inputs only, no host control or background work."""
from dataclasses import dataclass
from router import Task, route
from optimizer import ModelOption, choose_available

@dataclass(frozen=True)
class HostState:
    # None means unknown, not false. No synthetic evidence or implicit actual activation.
    plugin_enabled: bool | None = None
    skill_loaded: bool | None = None
    implicit_allowed: bool | None = None
    global_instructions_enabled: bool | None = None
    instant_available: bool | None = None

@dataclass(frozen=True)
class Turn:
    task: Task | None = None
    explicitly_enabled: bool = False
    explicit_router_request: bool = False
    opt_out: bool = False
    project_work: bool = False
    needs_optimization: bool = False
    repeated_tool_work: bool = False
    audit_requested: bool = False
    profile: str | None = None

def assess_activation(host: HostState, t: Turn) -> dict:
    """Eligibility is distinct from observed activation. Never starts an invocation."""
    if t.task is None:
        return {"policy": "idle", "skill_activation":"not_needed", "extra_calls":0}
    if t.opt_out:
        return {"policy":"opt_out","skill_activation":"do_not_invoke","extra_calls":0}
    if host.plugin_enabled is False:
        state = "unavailable"
    elif host.skill_loaded is True:
        state = "observed_loaded"
    elif host.plugin_enabled is True and (t.explicit_router_request or t.explicitly_enabled):
        state = "eligible_explicit"
    elif host.plugin_enabled is True and host.implicit_allowed is True:
        meaningful = (t.project_work or t.needs_optimization or t.repeated_tool_work or
                      t.audit_requested or t.task.complexity != "simple" or
                      t.task.risk == "high" or t.task.tool_floor != "instant" or
                      t.task.uncertainty or t.task.repeated_failure or t.task.elevated_pending)
        state = "eligible_implicit" if meaningful else "skip_extra_load"
    else:
        state = "unknown"
    if state == "observed_loaded":
        policy = "skill"
    elif host.global_instructions_enabled is True:
        policy = "global_guidance"
    else:
        policy = "advisory_only"
    return {"policy":policy,"skill_activation":state,"extra_calls":0}

def assess_turn(host: HostState, t: Turn, options: list[ModelOption] | None = None) -> dict:
    """One local policy evaluation; no model execution, telemetry or model switching."""
    activation = assess_activation(host,t)
    base = {**activation,"actual_host_switch":False,"background_jobs":0,
            "account_savings":None,"actual_mode": t.task.current_mode if t.task else None}
    if t.task is None or t.opt_out:
        return base
    profile = t.profile or "economy"
    if profile not in ("economy","balanced","quality"):
        raise ValueError("invalid profile")
    supplied = options is not None
    eligible = [o for o in (options or []) if host.instant_available is not False or o.mode != "instant"]
    decision = choose_available(t.task,eligible,profile=profile) if eligible else route(t.task)
    if supplied and not eligible:
        decision["availability"] = "no_suitable_option"
    elif host.instant_available is False and decision["recommended"] == "instant" and not eligible:
        decision["availability"] = "instant_unavailable"
    advice = decision.get("return_to_instant_advice",False)
    if host.instant_available is False:
        advice = False
    # Only emit unsolicited downgrade advice if the current elevated mode is observed.
    if t.task.current_mode not in ("medium","high") and not t.explicit_router_request:
        advice = False
    # Never present a recommendation as a choice already selected.
    show = t.explicit_router_request or t.audit_requested or advice or decision.get("preference_conflict",False) or decision.get("availability") in ("no_suitable_option","instant_unavailable")
    return {**base, "recommended":decision["recommended"], "profile":profile,
            "available_label":decision.get("available_label"), "return_to_instant_advice":advice,
            "show_routing_report":show, "verification":"expanded" if profile == "quality" else "essential",
            "availability":decision.get("availability","unknown")}
