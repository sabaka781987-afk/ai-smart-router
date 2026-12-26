# Evaluation and reusable examples

Use these as recommendations, not a fixed vendor model list.

| Task | Primary category | Escalation trigger |
|---|---|---|
| Translate one sentence | Fast | Specialized legal or technical nuance |
| Explain a familiar concept | Fast | Evidence-based specialist depth requested |
| Compare current hardware prices | Standard + relevant search | Conflicting data or complex compatibility |
| Rewrite a message | Fast | Numerous strict constraints or high-risk content |
| Diagnose repeated laptop crashes | Reasoning medium, evidence/tools | Ambiguous logs, potential safety or security implications |
| Modify several repository files | Coding/agent mode + reasoning as needed | Architecture changes, failing tests, unclear state |
| Develop a system architecture | Reasoning high | Additional domain-specific validation required |
| Extract facts from a long source | Standard + targeted reading | Contradictions or uncertain source quality |
| Research a current rule or policy | Standard/reasoning + authoritative sources | Legal/high-stakes complexity |
| Continue a long-running project | Read canonical context, use matched execution mode | Missing current state, conflicting code or unsafe changes |

## Prompt optimization example

Before: "Продолжай работу с моим ботом, внимательно посмотри всё, что делали, проверь ещё раз все обсуждения и напиши, что сделано, и продолжай по плану, ничего не сломай."

After: "Прочитай актуальный AI_CONTEXT.md и проверь состояние репозитория. Выполни следующие незавершённые приоритетные задачи по порядку, не меняя подтверждённые требования. Запусти релевантные тесты, обнови AI_CONTEXT.md и сообщи выполненное, результаты проверок и оставшиеся блокеры."

Do not introduce a context filename unless it actually exists or the user requests it.

## Context handoff

For ongoing projects, use a short structured checkpoint:
- Objective
- Current version/state
- Confirmed decisions and constraints
- Relevant source/file references
- Changes and verification
- Remaining tasks and blockers
- Exact next action

No secrets, no unsupported details, no claims of hidden history access.

## Audit

When explicitly comparing candidate modes, show:
1. Main recommendation and alternative.
2. Practical quality, speed and resource tradeoffs, grounded in observed or verified data.
3. Which facts are unknown.
4. A small evaluation plan with representative tasks and acceptance criteria.
5. Where appropriate, compare input and optimized prompt character/word counts; report exact token counts only with a verified tokenizer for the requested encoding.

A recommendation does not prove that the selected model executed the task. Actual usage and actual savings require measurement from an exposed reliable source or a user-supplied export.

## 0.2.0 Instant First and Auto Downgrade

Official documentation checked 2026-12-24:
- https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt
- https://help.openai.com/en/articles/20001275-agentic-tools-in-chatgpt
- https://help.openai.com/en/articles/20001733-bringing-chat-and-work-together-in-chatgpt

ChatGPT can escalate automatically; a higher reasoning selection may persist. The documented way to return is to choose Instant in the model picker before the next message. Settings > General > Higher Intelligence can disable automatic escalation if available; do not change this on behalf of the user. There is no model-selector tool configured in this skill-only plugin. A plain Instant text reply does not count towards shared allowance where that policy applies; higher reasoning can count. Check Settings > Usage rather than guessing.

Offline policy evaluator: references/router.py, tests: references/test_router.py. Run with Python 3 standard library from the references directory: python -m unittest -v test_router. These tests check deterministic rules with explicit features supplied by the caller, not actual ChatGPT host transitions or natural-language classification accuracy. The skill itself works through instructions and does not require Python or a server. Context selection is conservative and not LLMLingua model inference.

## 0.3 evaluation
Offline reference modules: router.py and optimizer.py. Run `python -B -m unittest -v test_router test_optimizer` in this directory. The explicit-feature scenarios are reproducible; they do not prove accuracy of natural-language classification or host mode switching. The optional evaluator compares only verified available choices supplied by the caller. Prompt metrics measure visible character count, whitespace-separated words and UTF-8 bytes; token/account savings remain unknown. Profile changes affect verification depth, not hidden model selection. No network calls.

## 0.4 evaluation
See workflow.md for scope-limited evidence reuse, retry and rejection safeguards, UWA capability mapping, dependency-aware batching and checkpoint rules. Run all reference tests with `python -B -m unittest -v test_router test_optimizer test_workflow`. Do not infer account-level savings or a host-level cache from these local results.

## 0.5 evaluation
See always-on.md for conditional implicit invocation and one-time account instructions, available-mode checks and actual host limitations. Run `python -B -m unittest -v test_router test_optimizer test_workflow test_always_on`. Tests exercise explicit task and host features, not actual model switching, natural-language classification, activation on all chats or account usage.

## 0.6 evaluation
See resource-intelligence.md and resource.py for explicit-input resource, adaptive context, benchmark, recovery, profiles and coordinator policy. Run all regressions using `python -B -m unittest discover -v`. The user-visible measurement and benchmark tests do not represent actual plan usage or live model results.

## 0.9 evaluation
See efficiency.md: conservative fast-path gate, optional-call planning and conditional reuse, UWA envelope validation. Run `python -B -m unittest discover -v` in references. These explicit-feature tests are not natural-language classifier accuracy or live host automation tests.
