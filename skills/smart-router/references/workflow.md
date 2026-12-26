# Smart Cache, Anti-Loop, UWA routing and project work (v0.4.0)

This is a skill with an optional, deterministic Python standard-library policy evaluator. It does not intercept ChatGPT calls, access its cache, change mode, schedule work, or run its reference code automatically. Use the instructions while the skill is active; use the reference module for explicit local audits when an executor is available. The tool inventory, authorization, freshness and task features must be supplied by actual observations, not guessed.

## Smart Cache
- Store no hidden content or credentials. A local EvidenceCache holds bounded, in-memory evidence references, not private page payloads. Scope includes a caller-defined session, project and authorization boundary; key includes provider, operation, fingerprint of non-secret inputs and source revision when known.
- Only successful, verified, complete, shareable-in-scope read observations with a trustworthy time and explicit TTL qualify. The same current scope, result accessibility and permissions must be checked on every reuse. A fresh request, stale data, clock mismatch, missing evidence, changed parameters/version or live action invalidates reuse. Choose freshness according to the particular task, never assume a universal TTL.
- Do not use prior evidence instead of mandatory current verification. Do not claim that a reference cache reduces ChatGPT billable allowance.

## Anti-Loop
Track the same operation goal across alternative routes. Avoid repeating an in-flight call or a successful result without a concrete reason. One justified retry for a transient read is a default limit per identical request; after repeated failure or ambiguity, review evidence and options. A HTTP access rejection is a diagnostic, not retrieved content. Do not retry or automatically switch routes after observed rejection (including 401, 403 or 429). Do not infer CAPTCHA from those status codes. For any uncertain action result, stop and verify actual state; no replay, including via another route. A completed action must not be duplicated through another provider. A soft call review threshold (six attempts per operation goal in the offline reference) prompts review; it is not an account quota and does not override mandatory verification. Do not bypass an access restriction.

## UWA
An optional supported web integration may expose `read_website`, `read_public_text`, `read_public_page`, `read_public_structure` and `ping`. The reference selects `read_website` only if actually available in the active host and the intended public HTTPS site is appropriate for the tool. Use exact user-requested URLs and desired format. Text, headings, tables, raw source and links are supported by this observed tool. When next_offset and sha256 are returned and more content is necessary, use both to continue the same document; don't retrieve all formats or pages by default. Local URL pre-checks do not establish SSRF safety or a site's public-access authorization; the tool enforces actual boundaries. Do not pass credentials or private content to a public reader. Discovery across websites uses search, direct known public pages may use UWA, rendered JavaScript/live interaction requires an appropriate authorized browser, private account data requires an authorized connector or applicable authorized route. The user can restrict a route explicitly. Missing tools or denied access should be reported, not invented or bypassed.


## Project Optimizer and batching
Use current repository/plugin source as authority and explicitly locate the matching AI_CONTEXT.md. Review project identity and revision before reusing prior work; stale or inaccessible evidence prompts refresh. Keep goals, decisions, hard constraints, evidence, exact versions/commands, tests actually observed, remaining tasks and blockers. Independent read-only requests may be grouped only when scope, tool, required freshness, exact arguments and dependencies match and one result meets all requested uses. Never merge across a mutation, fresh-validation boundary or dependency; keep writes distinct and ordered. A stage is not a permission to execute tasks concurrently. Don't invent a repository or a successful deployment.

## Tests / limitations
Run from this reference directory:
`python -B -m unittest -v test_router test_optimizer test_workflow`
Offline tests assert policy decisions given explicit features. They do not measure natural-language classifier quality, live ChatGPT model switching or token savings. No external API or package dependency is required. 
