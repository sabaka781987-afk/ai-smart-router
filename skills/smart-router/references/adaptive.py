"""Offline adaptive policy; no host controls, persistence or network."""
from dataclasses import dataclass
from router import Task, route

@dataclass(frozen=True)
class Record:
    key: str
    revision: str
    text: str

def context_delta(previous, current, *, same_scope=False, complete=False):
    """Return changed records and explicit removals only for complete same-scope snapshots."""
    if not same_scope or not complete:
        return {'full': True, 'records': list(current), 'removed': []}
    old = {r.key:r for r in previous}; new = {r.key:r for r in current}
    if len(old)!=len(previous) or len(new)!=len(current):
        raise ValueError('duplicate identity')
    return {'full': False, 'records': [r for r in current if old.get(r.key)!=r],
            'removed': sorted(old.keys()-new.keys())}

def budget(required, optional, limit):
    if min(required, optional, limit)<0:
        raise ValueError('negative count')
    return {'required': required, 'optional_allowed': min(optional,max(0,limit-required)),
            'over_budget': required>limit}

def progressive(task: Task, *, verified_failure=False):
    from dataclasses import replace
    return route(replace(task,repeated_failure=True) if verified_failure else task)

def prefer_observed(results):
    """Comparable, verified passing observations only; never infer account savings."""
    eligible=[r for r in results if r.get('verified') is True and r.get('passed') is True and r.get('mode') in ('instant','medium','high')]
    if not eligible or any(not r.get('case') for r in eligible) or len({r['case'] for r in eligible})!=1:
        return None
    return min((r['mode'] for r in eligible),key=('instant','medium','high').index)
