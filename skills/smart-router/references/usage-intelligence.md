# Usage Intelligence (optional, only for requested audits)

Use authorized actual observations from ChatGPT Settings → Usage and Usage → Analytics, if available. No polling, hidden counters, background calls, or account edits. A private skill's Settings may show its installed version and enabled switch even if an app-permission lookup says not_installed. Prefer evidence specific to the skill; neither signal proves invocation on a particular message.


- Record source, metric, scope, observation timestamp **and source data as-of**, window/reset boundary, completeness, display resolution, and evidence reference. Do not copy private account numbers into this plugin or store private payloads. If a necessary timestamp, reset, denominator or completeness is unknown, do not manufacture one.
- Distinguish remaining vs used percentage, credits and message counts; no conversion into tokens. Compare snapshots only within the same reset window, same verified denominator and authorized scope, in source-time order. Changes reflect aggregate usage, not savings attributable to this plugin.
- Compare complete independent chat records only with matched task/input/configuration/quality criteria and equivalent time-window length and verified denominator. Both must pass quality criteria. Do not merge unrelated metrics or compare incomplete periods; the difference is descriptive, not causal. A displayed difference inside combined display resolution has uncertain direction.
- A positive exact-ID event with covered timestamp can establish recorded activity only. A stale/aggregate chart or missing event is not evidence of inactivity; installation, implicit eligibility, per-message invocation, picker selection, executed model and switch actor are distinct.
- For real measurement, use normal required work and record authorized observations when the UI refreshes. Do not spend extra counted messages merely to benchmark, inspect private data unnecessarily, or attribute changes to the router without controlled evidence. Instant First and mandatory quality/safety/tool requirements remain unchanged.

Optional usage.py validates supplied evidence; it does not fetch Usage UI data, classify messages, or modify settings. Tests use synthetic inputs, not measured savings.

## v1.5: actual Analytics evidence gate


When useful, capture only directly visible evidence:
- Verify exact chat ID rather than title alone; confirm the metric belongs to that chat, not account/feature aggregates.
- Require explicit source data timestamp and completed task coverage; observation time is distinct from source refresh. Reject future, incomplete, unverified or stale timestamps.
- For a before/after comparison, require two complete independently identified, sequential tasks, matched input/configuration/quality, source, scope, denominator, metric and window length. Same evidence or same chat cannot serve as two observations.
- If any gate fails, state why and leave metric unknown. A genuine displayed zero is valid only after all gates pass. No automatic rechecking or additional paid test messages.
- Report descriptive differences in the displayed unit, never as token savings or proof of the router's effect.

Optional `usage.ChatAudit`, `chat_audit` and `compare_chat_audits` accept supplied evidence, expose reason codes and reuse the existing usage validation and comparison. They cannot fetch private telemetry or authenticate evidence on their own; the caller must verify it in the authorized source. Synthetic regression cases do not constitute live metrics.
