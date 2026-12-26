"""Offline v0.4 policy reference. No network, persistence, host switching, or telemetry."""
from collections import OrderedDict
from dataclasses import dataclass
from math import isfinite
from urllib.parse import urlsplit
import ipaddress

@dataclass(frozen=True)
class ReadKey:
    scope: str                   # opaque session/project/authorization scope; never a secret
    provider: str
    operation: str
    fingerprint: str             # caller-provided identity of NON-SECRET arguments
    version: str = ""             # relevant source/version identity, if available

@dataclass(frozen=True)
class Evidence:
    key: ReadKey
    reference: str               # caller-visible evidence identifier, not raw payload
    observed_at: float            # same caller-provided clock as now
    ttl: float                   # caller-defined freshness tolerance, not universal
    verified: bool
    complete: bool
    shareable_in_scope: bool
    success: bool = True
    read_only: bool = True

class EvidenceCache:
    """Bounded, process-local references only; caller decides authorization and freshness."""
    def __init__(self, capacity: int = 128):
        if not isinstance(capacity, int) or capacity < 1:
            raise ValueError("invalid capacity")
        self.capacity = capacity
        self._data = OrderedDict()

    def put(self, evidence: Evidence, now: float) -> bool:
        if not isinstance(evidence, Evidence):
            return False
        key = evidence.key
        if not all((key.scope, key.provider, key.operation, key.fingerprint,
                    evidence.reference, evidence.verified, evidence.complete,
                    evidence.shareable_in_scope, evidence.success, evidence.read_only)):
            return False
        if not all(isfinite(x) for x in (now, evidence.observed_at, evidence.ttl)) or evidence.ttl <= 0:
            return False
        if not 0 <= now - evidence.observed_at < evidence.ttl:
            return False
        previous = self._data.get(key)
        if previous is not None and previous.observed_at > evidence.observed_at:
            return False
        self._data[key] = evidence
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)
        return True

    def get(self, key: ReadKey, now: float, max_age: float, *,
            read_only: bool, fresh_required: bool = False,
            permission_confirmed: bool = False, result_still_accessible: bool = False):
        if (not read_only or fresh_required or not permission_confirmed or
            not result_still_accessible or not isfinite(now) or
            not isfinite(max_age) or max_age <= 0):
            return None
        e = self._data.get(key)
        if e is None:
            return None
        if not 0 <= now - e.observed_at < min(e.ttl, max_age):
            return None
        self._data.move_to_end(key)
        return e.reference

    def invalidate_scope(self, scope: str) -> int:
        keys = [key for key in self._data if key.scope == scope]
        for key in keys:
            del self._data[key]
        return len(keys)

@dataclass(frozen=True)
class CallKey:
    scope: str
    intent: str                  # caller defines one operation goal across alternative routes
    provider: str
    operation: str
    fingerprint: str
    read_only: bool = True

class LoopGuard:
    """Count attempted calls, not tokens. Reject ambiguous write retries and HTTP bypass."""
    def __init__(self, review_after: int = 6):
        if not isinstance(review_after,int) or review_after < 1:
            raise ValueError("invalid review threshold")
        self.review_after = review_after
        self._history = {}
        self._blocked = set()
        self._action_done = set()
        self._action_in_flight = set()
        self._totals = {}

    def begin(self, key: CallKey, *, retry_justified: bool = False,
              review_acknowledged: bool = False) -> str:
        if not all((key.scope,key.intent,key.provider,key.operation,key.fingerprint)):
            raise ValueError("missing call identity")
        intent = (key.scope, key.intent)
        if intent in self._blocked:
            return "stop_and_report"
        history = self._history.get(key, [])
        if intent in self._action_done:
            return "reuse_or_review" if history and history[-1] == "success" else "stop_and_verify_action"
        if intent in self._action_in_flight:
            return "in_flight"
        if history:
            last = history[-1]
            if last == "in_flight": return "in_flight"
            if last == "success": return "reuse_or_review"
            if not key.read_only: return "stop_and_verify_action"
            if last == "permanent_failure": return "stop_and_report"
            if last == "ambiguous": return "review_retry"
            if last == "transient_failure" and (len(history) >= 2 or not retry_justified):
                return "review_retry"
        if self._totals.get(intent,0) >= self.review_after and not review_acknowledged:
            return "review_budget"
        self._history.setdefault(key, []).append("in_flight")
        if not key.read_only:
            self._action_in_flight.add(intent)
        self._totals[intent] = self._totals.get(intent,0) + 1
        return "call"

    def finish(self, key: CallKey, result: str):
        if result not in ("success","transient_failure","permanent_failure","http_rejection","ambiguous"):
            raise ValueError("invalid result")
        history = self._history.get(key)
        if not history or history[-1] != "in_flight":
            raise ValueError("no matching attempt")
        history[-1] = result
        intent = (key.scope,key.intent)
        if not key.read_only:
            self._action_in_flight.discard(intent)
            if result == "success":
                self._action_done.add(intent)
        if result == "http_rejection" or not key.read_only and result != "success":
            self._blocked.add((key.scope,key.intent))

    def attempts(self, scope: str, intent: str) -> int:
        return self._totals.get((scope,intent),0)

UWA_FORMATS = frozenset({"text","headings","tables","raw","links"})

def public_https_candidate(url: str) -> bool:
    """Conservative local pre-check, NOT SSRF protection or approval; tool enforces actual access."""
    try:
        u = urlsplit(url)
        host = u.hostname
        if u.scheme != "https" or not host or u.username is not None or u.password is not None:
            return False
        host = host.lower().rstrip(".")
        if u.port not in (None,443) or host == "localhost" or host.endswith((".local",".internal",".localhost")):
            return False
        try:
            ip = ipaddress.ip_address(host.rstrip("."))
        except ValueError:
            return "." in host and not any(c.isspace() for c in host)
        return ip.is_global
    except (ValueError,TypeError):
        return False

def choose_web_route(*, goal: str, available: set[str], url: str = "",
                     fmt: str = "text", explicit: str | None = None,
                     public_verified: bool = False, action_authorized: bool = False,
                     http_rejection: bool = False, needs_js: bool = False,
                     requires_login: bool = False, access_authorized: bool = False) -> dict:
    """Candidates are verified available routes, not invented tools. No execution here."""
    if goal not in ("discover","read","private","action"):
        raise ValueError("invalid goal")
    if fmt not in UWA_FORMATS:
        raise ValueError("unsupported format")
    if http_rejection:
        return {"route":None,"status":"stop_and_report_rejection"}
    if requires_login and not access_authorized:
        return {"route":None,"status":"authorization_required"}
    if goal == "action" and not action_authorized:
        return {"route":None,"status":"authorization_required"}
    if goal == "discover":
        candidates = ["search"]
    elif goal == "private":
        candidates = ["connector"]
    elif goal == "action" or needs_js or requires_login:
        candidates = ["browser"]
    elif goal == "read":
        candidates = ["uwa","public_reader","browser"] if public_verified and public_https_candidate(url) else []
    else:
        candidates = []
    if explicit is not None:
        candidates = [x for x in candidates if x == explicit]
    chosen = next((x for x in candidates if x in available),None)
    if chosen is None:
        return {"route":None, "status":"unavailable"}
    result = {"route":chosen,"status":"recommended"}
    if chosen == "uwa":
        result.update({"operation":"read_website","format":fmt,"url":url})
    return result

@dataclass(frozen=True)
class WorkItem:
    id: str
    scope: str
    tool: str
    fingerprint: str
    dependencies: tuple[str,...] = ()
    read_only: bool = True
    batch_safe: bool = True

def plan_batches(items: list[WorkItem]) -> list[list[tuple[str,...]]]:
    """Stable topological stages. Only caller-confirmed identical reads share a call."""
    ids = {x.id for x in items}
    if len(ids) != len(items) or any(not all((x.id,x.scope,x.tool,x.fingerprint)) for x in items):
        raise ValueError("invalid or duplicate task")
    if any(not set(x.dependencies) <= ids for x in items):
        raise ValueError("unknown dependency")
    done = set()
    stages = []
    while len(done) < len(items):
        ready = [x for x in items if x.id not in done and set(x.dependencies) <= done]
        if not ready: raise ValueError("dependency cycle")
        groups, positions = [], {}
        for x in ready:
            if not x.read_only or not x.batch_safe:
                positions.clear()  # do not group reads across a mutation or a fresh-read boundary
            key = (x.scope,x.tool,x.fingerprint,x.dependencies)
            if x.read_only and x.batch_safe and key in positions:
                groups[positions[key]].append(x.id)
            else:
                if x.read_only and x.batch_safe:
                    positions[key] = len(groups)
                groups.append([x.id])
        stages.append([tuple(x) for x in groups])
        done.update(x.id for x in ready)
    return stages

@dataclass(frozen=True)
class ProjectCheckpoint:
    project: str
    revision: str
    objective: str
    constraints: tuple[str,...] = ()
    evidence_refs: tuple[str,...] = ()
    confirmed_changes: tuple[str,...] = ()
    verified_tests: tuple[str,...] = ()
    open_tasks: tuple[str,...] = ()
    blockers: tuple[str,...] = ()

def resume_plan(checkpoint: ProjectCheckpoint, observed_project: str,
                observed_revision: str | None, evidence_accessible: bool) -> dict:
    """Use canonical agreed state only after checking current identity and revision."""
    if not checkpoint.project or not checkpoint.revision or not checkpoint.objective:
        raise ValueError("incomplete checkpoint")
    if observed_project != checkpoint.project:
        return {"status":"identity_mismatch","next_action":"resolve_project"}
    if not observed_revision or observed_revision != checkpoint.revision or not evidence_accessible:
        return {"status":"refresh_required","next_action":"verify_current_context"}
    return {"status":"ready","next_action": checkpoint.open_tasks[0] if checkpoint.open_tasks else None,
            "constraints":checkpoint.constraints,"evidence_refs":checkpoint.evidence_refs,
            "confirmed_changes":checkpoint.confirmed_changes,"verified_tests":checkpoint.verified_tests,
            "open_tasks":checkpoint.open_tasks,"blockers":checkpoint.blockers}
