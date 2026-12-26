# Resource Intelligence v0.6.0

This skill routes by instructions when selected by the host. The optional Python standard-library policy in resource.py makes explicit-input decisions reproducible; it is not a service, interceptor or automatic host hook.

| Capability | Operational behavior | Boundary |
|---|---|---|
| Silent Router | Answer ordinary requests without routing chatter; reevaluate each turn | Eligibility is not observed loading |
| Resource Monitor | Accept authorized observed measurements, compare matched units, scope, period, source | No access to hidden usage, plan limits or automatic account telemetry |
| Adaptive Context | Remove only verified irrelevant or explicitly safe exact duplicates; soft visible character budget | Preserve essential and uncertain text, report excess rather than truncate |
| Model Benchmark | Matched task/input revision and criteria; quality first; prefer adequate lower effort | No model runs by default; only supplied observed results; single pair not generalizable |
| Smart Recovery | One justified transient read retry; stop on rejection; verify ambiguous or completed write | No bypass, replay or fictional action |
| Project Profiles | General, report, project, UWA, diagnostics; Economy/Balanced/Quality override | Not persistent user/account settings; no cross-project assumptions |
| Plugin Coordinator | Select verified capability, explicit source, scoped reuse; reject unavailable routes | Does not invoke any service itself; actual execution is separate |

## Measurement protocol
Observations include metric, finite nonnegative value, unit, scope, matched period, source, evidence reference, explicit authorization and observed flag. The same period identifies the comparison design (e.g. matched runs of the same task); compare only different evidence records. Caller is responsible for equivalent input, measurement definitions and conditions. Supported: visible characters, words, UTF-8 bytes, elapsed seconds, observed tool-call count and explicitly reported usage/tokens. No fabricated measurement, automatic account data lookup, inference from visible text to hidden tokens or causal savings claim. Do not log prompts or secrets. Do not compare unlike units or unrelated tasks. Lower value is not proof of quality or savings.
For benchmarking, record exact observed model label and effort, input revision, fixed acceptance criteria with boolean outcomes and evidence for each run. Reject unmatched task/revision/criteria or unobserved evidence. Only all-criteria-passing results are eligible. If both pass prefer lower effort; at equal effort use comparable observed measurement only if relevant, otherwise leave tie. Do not rerun without permission. A paired test does not establish a universal best model.

## Host verification checklist
1. Observe installed plugin and implicit invocation metadata separately.
2. In an ordinary fresh conversation without @mention, try a short translation, then a clearly complex task, then a short follow-up. Record visible picker before/after each. Do not infer skill invocation solely because output resembles the policy.
3. If higher effort persists, select Instant in the picker before the next message; only observed UI transition confirms it. If host provides native escalation, distinguish it from plugin advice.
4. If desired, merge the optional global instructions in Settings > Customize ChatGPT/Personalization; preserve existing instructions. No account change was performed by this release.
5. If authorized measurement is exposed, collect matched observed runs with fixed criteria; do not infer savings from model choice.
6. Verify real tools when needed; UWA and other plugins are not hardwired dependencies. Record exact response or error, not simulated success.

## Run tests
From this directory: `python -B -m unittest discover -v`.
All test inputs are local supplied fixtures; no model, account, network or tool invocation occurs. No new API key or infrastructure.
