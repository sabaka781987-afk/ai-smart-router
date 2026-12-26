"""Offline evidence validator; never controls or observes the host itself."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Turn:
    task: str
    recommended: str
    observed_mode: str | None = None
    mode_evidence: str = ''
    activation: bool | None = None
    activation_evidence: str = ''
    passed: bool | None = None


def assess(turns):
    rows = []
    for t in turns:
        mode = t.observed_mode if t.mode_evidence.strip() else None
        active = t.activation if t.activation_evidence.strip() else None
        rows.append(dict(task=t.task, mode=mode, activation=active,
                         match=None if mode is None else mode.casefold()==t.recommended.casefold(),
                         passed=t.passed))
    return dict(rows=rows, observed_modes=sum(r['mode'] is not None for r in rows),
                confirmed_activations=sum(r['activation'] is True for r in rows),
                plugin_switch_proven=False, account_savings=None)
