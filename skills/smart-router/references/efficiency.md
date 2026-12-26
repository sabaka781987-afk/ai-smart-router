# Efficiency Engine 0.9.0
The active skill is intentionally compact. policy-detail.md retains the previous full policy, consulted only when needed. The standard-library efficiency.py is optional explicit-input reference logic, not an installed host interceptor.

## Fast path
Caller confirms a simple intent; exclude uncertainty, risk, elevated work, tool floor, current data, external actions, audits, project continuation and mandatory verification. Respect available modes and explicit preferences. Never classify arbitrary natural-language strings by keywords alone or claim measured classification accuracy. No separate call to classify.

## Budget and coordination
plan_calls consumes ordered call specifications with verified availability, authorization, opaque scope/permission revision and non-secret argument fingerprint. Identical read-only, dedup-safe requests can share a planned primary only across no mutation, fresh-read, failure or dependency boundaries. Reuse is conditional on actual success, completeness, access and freshness. A duplicate needed by a mandatory task or dependency reserves the primary; optional calls alone consume the optional budget. Recheck permissions and actual prior results at execution; do not assume completion from plan. Do not retry rejected/ambiguous actions. No background execution, remote telemetry or persistent cache.

## UWA
Use actual read_website tool if exposed, supported public HTTPS URL, verified authorization and appropriate format. assess_uwa_response checks visible status, URL, route, SHA-256, offset, and text/raw payload/pagination. A successful envelope is not proof of content accuracy; other formats require format-specific validation. A final continuation segment is not the whole document. Bind continuation to the same SHA-256 and expected offset; no automatic retries after rejection. A direct tool compatibility check is distinct from full end-to-end plugin behavior.
