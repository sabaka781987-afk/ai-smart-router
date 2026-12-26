"""Offline v0.9 planning helpers. No actual tool calls, host switching or token usage."""
from dataclasses import dataclass
from router import Task
from always_on import HostState, Turn, assess_turn
from workflow import UWA_FORMATS

@dataclass(frozen=True)
class FastCheck:
    task: Task
    simple_confirmed: bool = False
    current_data_needed: bool = False
    external_action: bool = False
    project_continuation: bool = False
    audit_requested: bool = False
    mandatory_verification: bool = False
    opt_out: bool = False
    profile: str | None = None

def fast_path(check: FastCheck, host=HostState(), options=None) -> dict:
    """Conservative explicit feature gate; no keyword-only classification."""
    t = check.task
    d = assess_turn(host, Turn(task=t, audit_requested=check.audit_requested,
                              project_work=check.project_continuation, opt_out=check.opt_out,
                              profile=check.profile), options)
    fast = (check.simple_confirmed and d.get("recommended") == "instant"
            and not any((check.current_data_needed, check.external_action,
                         check.project_continuation, check.audit_requested,
                         check.mandatory_verification, t.uncertainty,
                         t.repeated_failure, t.elevated_pending, t.risk != "ordinary"))
            and d.get("verification") != "expanded"
            and d.get("availability") not in ("no_suitable_option","instant_unavailable"))
    return {**d, "fast_path":fast, "references":"skip" if fast or check.opt_out else "only_if_needed",
            "classification_calls":0,"actual_host_switch":False}

@dataclass(frozen=True)
class PlannedCall:
    id: str
    scope: str
    provider: str
    operation: str
    fingerprint: str   # non-secret argument identity
    revision: str
    auth_epoch: str    # opaque permission revision, never credential
    required: bool = True
    authorized: bool = False
    available: bool = False
    read_only: bool = True
    dedup_safe: bool = False
    fresh_required: bool = False
    dependencies: tuple[str,...] = ()
    # prior rejection, ambiguous write, or unknown result needs recovery elsewhere.
    blocked: bool = False

def plan_calls(calls: list[PlannedCall], optional_limit: int) -> dict:
    """Stable sequential plan. Budget optional *primary* calls, not mandatory checks.
    Duplicates reuse only after primary succeeds, is complete, accessible and still fresh.
    Any mutation, fresh read, dependency boundary or blocked request clears reuse candidates.
    """
    if type(optional_limit) is not int or optional_limit < 0:
        raise ValueError("invalid optional limit")
    ids=set(); seen={}; rows=[]; by_id={}; required=set(); spec={}; reserved_deps=set()
    for c in calls:
        if (not all(isinstance(s,str) and s.strip() for s in
                    (c.id,c.scope,c.provider,c.operation,c.fingerprint,c.revision,c.auth_epoch))
                or c.id in ids or not set(c.dependencies)<=ids):
            raise ValueError("invalid call identity or dependency order")
        ids.add(c.id); spec[c.id]=c
        if c.fresh_required or not c.read_only or c.dependencies or c.blocked:
            seen.clear()
        if c.blocked or not c.authorized or not c.available:
            rows.append({"id":c.id,"action":"blocked","reason":"recovery_or_capability_or_permission"})
            seen.clear()
            by_id[c.id]=None
            continue
        if any(by_id[d] is None for d in c.dependencies):
            rows.append({"id":c.id,"action":"blocked","reason":"blocked_dependency"})
            by_id[c.id]=None
            seen.clear()
            continue
        key=(c.scope,c.provider,c.operation,c.fingerprint,c.revision,c.auth_epoch)
        safe=c.read_only and c.dedup_safe and not c.fresh_required and not c.dependencies
        primary=seen.get(key) if safe else None
        if primary:
            rows.append({"id":c.id,"action":"conditional_reuse","primary":primary})
            by_id[c.id]=primary
        else:
            primary=c.id; by_id[c.id]=primary
            rows.append({"id":c.id,"action":"execute_if_authorized"})
            if safe: seen[key]=primary
        if c.required:
            required.add(primary)
            # Reserve prerequisites of mandatory calls too.
            pending=list(c.dependencies)
            while pending:
                dep=pending.pop()
                if by_id[dep] is not None and dep not in reserved_deps:
                    reserved_deps.add(dep)
                    required.add(by_id[dep])
                    pending.extend(spec[dep].dependencies)
    optional_used=0; deferred=set()
    for row in rows:
        ident=row["id"]
        c=spec[ident]
        if row["action"]=="execute_if_authorized":
            if any(d in deferred for d in c.dependencies):
                row["action"]="defer_dependency"; deferred.add(ident)
            elif ident not in required:
                if optional_used>=optional_limit:
                    row["action"]="defer_optional"; deferred.add(ident)
                else: optional_used+=1
        elif row["action"]=="conditional_reuse" and row["primary"] in deferred:
            row["action"]="defer_optional"; deferred.add(ident)
    return {"plan":rows,"optional_planned":optional_used,"required_primaries":len(required),
            "executed":False,"actual_calls":None}

def assess_uwa_response(response: dict, requested_url: str, fmt: str,
                        *, expected_sha: str | None=None, expected_offset: int=0) -> dict:
    """Validate visible response envelope, not truth of extracted web content."""
    result={"complete":False,"usable":False,"next_offset":None,"sha256":None}
    http=response.get("http_status")
    if (response.get("access_status") not in ("success",None)
            or (type(http) is int and http in (401,403,429))):
        return {**result,"status":"stop_on_rejection_or_access_error"}
    if (fmt not in UWA_FORMATS or response.get("requested_url")!=requested_url
            or type(http) is not int or not 200<=http<300
            or response.get("access_status")!="success" or response.get("status")!="ok"
            or response.get("route")!="public_web"):
        return {**result,"status":"unverified"}
    sha=response.get("sha256")
    if (not isinstance(sha,str) or len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha)
            or (expected_sha is not None and sha!=expected_sha)
            or type(expected_offset) is not int or expected_offset<0
            or (expected_offset>0 and expected_sha is None)
            or type(response.get("offset")) is not int or response["offset"]!=expected_offset):
        return {**result,"status":"revision_or_offset_mismatch"}
    # Text/raw data must actually be present; other formats require validated
    # format-specific fields by the consumer before use.
    key={"text":"text","raw":"raw_text"}.get(fmt)
    if key is None:
        return {**result,"status":"review_format","sha256":sha}
    if not isinstance(response.get(key),str):
        return {**result,"status":"missing_payload"}
    trunc=response.get("truncated"); nxt=response.get("next_offset")
    if trunc is True and type(nxt) is int and nxt>expected_offset:
        return {**result,"status":"partial","usable":True,"next_offset":nxt,"sha256":sha}
    if trunc is False and nxt is None:
        return {**result,"status":"complete" if expected_offset==0 else "final_segment",
                "usable":True,"complete":expected_offset==0,"sha256":sha}
    return {**result,"status":"invalid_pagination"}
