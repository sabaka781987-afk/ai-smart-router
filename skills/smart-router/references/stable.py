"""Stable policy reference; supplied observations only, no host access or background execution."""
from dataclasses import dataclass
from always_on import HostState, Turn, assess_turn
from dataclasses import replace

COMMON = ("verify_project_identity", "read_current_AI_CONTEXT", "verify_revision",
          "run_required_tests", "update_checkpoint")
PROFILES = {
    "sqlite-research": ("economy", COMMON + ("preserve_sqlite_history", "verify_single_instance",
                                            "retain_paper_mode", "verify_current_source_rules")),
    "live-research": ("economy", COMMON + ("preserve_sqlite_history", "verify_single_instance",
                                              "retain_paper_mode", "verify_live_data_freshness")),
    "multi-user-platform": ("balanced", COMMON + ("verify_user_scope", "separate_tool_limits",
                                                    "verify_capabilities", "no_unsupported_host_control")),
    "client-development": ("economy", COMMON + ("preserve_original_assets", "verify_build",
                                     "test_actual_client_if_available")),
    "web-integration": ("balanced", COMMON + ("verify_tool_and_route", "respect_read_only_scope",
                                                   "stop_on_rejection", "verify_oauth_scope")),
    "ai-smart-router": ("economy", COMMON + ("verify_canonical_release", "preserve_implicit_invocation",
                                             "verify_release_and_backup", "separate_live_from_offline")),
}

def personal_profile(identity: str | None, *, verified=False, explicit=None):
    """Match only an explicitly verified project; never infer from a bare number."""
    if explicit is not None and explicit not in ("economy","balanced","quality"):
        raise ValueError("invalid strategy")
    if not verified or identity not in PROFILES:
        return {"profile":"general","strategy":explicit or "economy","checks":(),
                "identity_verified":False}
    strategy, checks = PROFILES[identity]
    return {"profile":identity,"strategy":explicit or strategy,"checks":checks,
            "identity_verified":True}

def personal_route(host: HostState, turn: Turn, *, identity=None, identity_verified=False, options=None):
    p=personal_profile(identity,verified=identity_verified,explicit=turn.profile)
    d=assess_turn(host,replace(turn,profile=p["strategy"]),options)
    return {**d,"project":p["profile"],"checks":p["checks"] if turn.task and not turn.opt_out else (),
            "persisted":False,"actual_host_switch":False}

@dataclass(frozen=True)
class PickerObservation:
    before: str | None
    after: str | None
    evidence: str = ""
    authorized: bool = False
    observed: bool = False
    # Actor records the observed action, not an inference from the displayed label.
    actor: str = "unknown"  # manual, native, unknown
    activation: bool | None = None
    activation_evidence: str = ""
    activation_source: str = "unknown"  # independent_host_signal only
    quality_passed: bool | None = None

def assess_picker(o: PickerObservation) -> dict:
    valid=(o.authorized is True and o.observed is True and bool(o.evidence.strip()))
    before=o.before if valid and isinstance(o.before,str) and o.before.strip() else None
    after=o.after if valid and isinstance(o.after,str) and o.after.strip() else None
    change=before!=after if before is not None and after is not None else None
    actor=o.actor if change is True and o.actor in ("manual","native") else "unknown"
    activation=(o.activation if valid and type(o.activation) is bool
                and o.activation_source=="independent_host_signal" and o.activation_evidence.strip() else None)
    return {"picker_before":before,"picker_after":after,"picker_changed":change,
            "observed_actor":actor,"activation":activation,
            "quality_passed":o.quality_passed if valid and type(o.quality_passed) is bool else None,
            "executed_model":None,"plugin_switch_proven":False,"account_savings":None}

def release_gate(*, baseline_passed: bool, new_tests_passed: bool, integrity_verified: bool,
                 implicit_preserved: bool, live_activation: bool | None=None,
                 manual_switch: bool | None=None, auto_switch: bool | None=None):
    """Gate the available policy, separately from unsupported platform automation."""
    policy=all(x is True for x in (baseline_passed,new_tests_passed,integrity_verified,implicit_preserved))
    return {"policy_ready":policy,"live_activation":live_activation if type(live_activation) is bool else None,
            "manual_switch":manual_switch if type(manual_switch) is bool else None,
            # The input flag alone does not establish a plugin-caused transition.
            "plugin_auto_switch_proven":False,"full_host_automation_verified":False,
            "claim_scope":"routing_policy_only"}
