"""v0.6 Resource Intelligence: offline reference, no network/host state access."""
from dataclasses import dataclass, replace
from math import isfinite
from optimizer import PromptBlock, optimize_blocks, count_text, ModelOption
from always_on import HostState, Turn, assess_turn
from workflow import choose_web_route, resume_plan, ProjectCheckpoint

@dataclass(frozen=True)
class Observation:
    metric: str
    value: float
    unit: str
    scope: str
    period: str
    source: str
    evidence: str
    authorized: bool = False
    observed: bool = False

METRICS = {"visible_characters":"characters", "visible_words":"words",
           "visible_bytes":"bytes", "elapsed":"seconds", "tool_calls":"calls",
           "reported_usage":"reported_units", "reported_tokens":"tokens"}

def valid_observation(o: Observation) -> bool:
    return (o.authorized and o.observed and o.metric in METRICS
            and METRICS[o.metric] == o.unit
            and isinstance(o.value, (int,float)) and not isinstance(o.value,bool)
            and isfinite(o.value) and o.value >= 0
            and all(isinstance(s,str) and s.strip() for s in
                    (o.scope,o.period,o.source,o.evidence)))

def compare_usage(before: Observation, after: Observation) -> dict:
    """Compare only observed, authorized, like-for-like units and scope/windows.
    No causal savings or projection; callers define matched measurement periods.
    """
    fields = ("metric","unit","scope","period","source")
    if not valid_observation(before) or not valid_observation(after):
        return {"status":"unverified", "delta":None, "percent":None}
    if any(getattr(before,k) != getattr(after,k) for k in fields):
        return {"status":"not_comparable", "delta":None, "percent":None}
    if before.evidence == after.evidence:
        return {"status":"same_observation", "delta":None, "percent":None}
    delta = before.value-after.value
    if not isfinite(delta):
        return {"status":"not_comparable", "delta":None, "percent":None}
    pct = 100*(delta/before.value) if before.value else None
    return {"status":"observed_difference","delta":delta,
            "percent":round(pct,2) if pct is not None and isfinite(pct) else None,
            "unit":before.unit,"account_savings":None}

def monitor(observations=()) -> dict:
    """No polling or logs; caller supplies only scoped, authorized observations."""
    return {"observations":tuple(o for o in observations if valid_observation(o)),
            "hidden_usage":None,"account_savings":None,"extra_calls":0}

def adaptive_context(blocks: list[PromptBlock], budget_chars: int) -> dict:
    """A soft visible-text budget, never a host context-window limit."""
    if type(budget_chars) is not int or budget_chars < 0:
        raise ValueError("invalid character budget")
    result = optimize_blocks(blocks)
    excess = max(0,result["after"]["characters"]-budget_chars)
    return {**result,"budget_chars":budget_chars,"excess_chars":excess,
            "status":"review_required" if excess else "fits",
            "next_action":"review_or_split_without_loss" if excess else "use_retained"}

@dataclass(frozen=True)
class Benchmark:
    task_id: str
    revision: str
    criteria: tuple[str,...]
    model_label: str
    mode: str
    passed: tuple[bool,...]
    evidence: str
    observed: bool = False
    authorized: bool = False
    measurement: Observation | None = None

def valid_benchmark(b: Benchmark) -> bool:
    return (b.observed and b.authorized and b.mode in ("instant","medium","high")
            and all(isinstance(x,str) and x.strip() for x in
                    (b.task_id,b.revision,b.model_label,b.evidence))
            and bool(b.criteria) and len(set(b.criteria)) == len(b.criteria)
            and all(isinstance(x,str) and x.strip() for x in b.criteria)
            and len(b.criteria) == len(b.passed) and all(type(x) is bool for x in b.passed))

def benchmark_pair(a: Benchmark, b: Benchmark) -> dict:
    """Same task/input revision and criteria; quality first; no live executions."""
    if not valid_benchmark(a) or not valid_benchmark(b):
        return {"status":"unverified","recommended":None}
    if (a.task_id,a.revision,a.criteria) != (b.task_id,b.revision,b.criteria) or a.evidence == b.evidence:
        return {"status":"not_comparable","recommended":None}
    if (a.model_label,a.mode) == (b.model_label,b.mode):
        return {"status":"same_option","recommended":None}
    passing = [x for x in (a,b) if all(x.passed)]
    if not passing:
        return {"status":"neither_passed","recommended":None}
    levels = ("instant","medium","high")
    winner = min(passing,key=lambda x:levels.index(x.mode))
    comparison = None
    if a.measurement and b.measurement and a.measurement.scope == b.measurement.scope == a.task_id:
        comparison = compare_usage(a.measurement,b.measurement)
    if len(passing)==2 and a.mode==b.mode:
        # Same effort class: only matched lower observed measurement breaks tie.
        if comparison and comparison["status"]=="observed_difference" and comparison["delta"]:
            winner = b if comparison["delta"] > 0 else a
        else:
            return {"status":"tie","recommended":None,"measurement":comparison}
    return {"status":"observed_pair","recommended":winner.model_label,
            "mode":winner.mode,"measurement":comparison,"generalizable":False,
            "actual_host_switch":False}

PROFILES = {
    "general":("economy",()),
    "report":("balanced",("verify_current_sources","preserve_units_dates")),
    "project":("economy",("verify_checkpoint","run_required_tests","update_context")),
    "uwa":("economy",("verify_web_capability","respect_source_restrictions")),
    "diagnostics":("balanced",("reproduce_failure","verify_recovery")),
}

def project_profile(name: str, explicit: str | None = None) -> dict:
    if name not in PROFILES:
        raise ValueError("unknown project profile")
    strategy, checks = PROFILES[name]
    if explicit is not None:
        if explicit not in ("economy","balanced","quality"):
            raise ValueError("invalid strategy")
        strategy = explicit
    return {"profile":name,"strategy":strategy,"checks":checks,"persisted":False}

def silent_route(host: HostState, turn: Turn, options: list[ModelOption] | None = None,
                 *, profile="general", actual_blocker=False) -> dict:
    """Pure policy. No loaded-skill claim, classification call or model switch."""
    p = project_profile(profile,turn.profile)
    decision = assess_turn(host,replace(turn,profile=p["strategy"]),options)
    active = turn.task is not None and not turn.opt_out
    return {**decision,"profile_checks":p["checks"] if active else (),
            "show_routing_report":bool(active and
                (decision.get("show_routing_report") or actual_blocker)),
            "extra_calls":0}

def recovery(*, last_result: str, read_only: bool, attempts: int,
             retry_justified=False, verified_state=False) -> str:
    """Never replay writes or bypass rejection; resume only from verified state."""
    valid = ("success","transient_failure","permanent_failure","http_rejection",
             "ambiguous","in_flight","not_started")
    if last_result not in valid or type(attempts) is not int or attempts < 0:
        raise ValueError("invalid recovery state")
    if last_result=="http_rejection":
        return "stop_and_report"
    if last_result=="in_flight":
        return "wait_or_review"
    if last_result=="not_started":
        return "plan_authorized_action" if attempts==0 else "review_inconsistent_state"
    if not read_only:
        return "resume_next_step" if last_result=="success" and verified_state else "verify_actual_state"
    if last_result=="success":
        return "reuse_if_valid" if verified_state else "verify_actual_state"
    if last_result=="transient_failure" and attempts==1 and retry_justified:
        return "retry_same_read_once"
    return "stop_and_review"

def coordinate(*, goal: str, available: set[str], authorization_confirmed: bool,
               explicit: str | None = None, prior_result="not_started",
               fresh_required=False, cached_verified=False, **web) -> dict:
    """Local recommendation only. Cached data needs caller-verified scope/access/freshness."""
    base={"executed":False,"extra_calls":0}
    if goal not in ("stable","private","discover","read","action","code_files","specialized"):
        raise ValueError("unknown goal")
    if prior_result not in ("not_started","success","transient_failure","permanent_failure","http_rejection","ambiguous","in_flight"):
        raise ValueError("invalid prior result")
    if prior_result=="http_rejection" or web.get("http_rejection"):
        return {**base,"route":None,"status":"stop_and_report_rejection"}
    if prior_result in ("ambiguous","in_flight","transient_failure","permanent_failure") or (goal=="action" and prior_result=="success"):
        return {**base,"route":None,"status":"review_recovery_first"}
    if not authorization_confirmed:
        return {**base,"route":None,"status":"authorization_required"}
    if (cached_verified and not fresh_required and goal in ("stable","private","read","discover")
            and explicit is None and not web.get("requires_login") and not web.get("needs_js")
            and not web.get("http_rejection")):
        return {**base,"route":"reuse","status":"recommended"}
    if goal in ("private","discover","read","action"):
        return {**base,**choose_web_route(goal=goal,available=available,explicit=explicit,**web)}
    route = {"stable":"direct","code_files":"executor","specialized":"specialized"}[goal]
    ok = (route=="direct" or route in available) and explicit in (None,route)
    return {**base,"route":route if ok else None,"status":"recommended" if ok else "unavailable"}

def resume_profile(checkpoint: ProjectCheckpoint, observed_project: str,
                   observed_revision: str | None, evidence_accessible: bool) -> dict:
    return {**resume_plan(checkpoint,observed_project,observed_revision,evidence_accessible),
            "profile":project_profile("project")}
