# Always-On Router v0.5.0

## What is actually supported
- Bundled skill activation: agents/openai.yaml sets policy.allow_implicit_invocation: true, with valid skill interface metadata. This permits host selection without @mention; it does not force load on every turn or prove actual activation. Host availability, workspace permissions and task relevance still matter. The skill is focused on routing and efficient multi-step work rather than forcing tool invocations for trivial requests.
- Account-level fallback: copy global-instructions.ru.txt into the user's existing ChatGPT custom instructions (append or merge, do not overwrite unrelated preferences; check available space). Enable customization where available. This is a one-time user setting for future conversations, not a plugin hook or guarantee of automatic switching. No account setting was changed by this release.
- Native model picker: start on Default/Instant if available; keep native higher-reasoning behavior enabled if the user wants automatic escalation. The host can elevate. Official help says to choose Instant before the next message to return to quick replies. No verified programmatic host model-selection API is configured. A recommendation is not a switch.
- Plugin lifecycle hooks are documented for Codex runtime contexts including ChatGPT and Codex. They require deployed scripts and explicit user trust; web installation alone does not deploy/trust them. This release intentionally does not bundle or enable a hook because it would not cover all ordinary chats and could add overhead. No idle service or polling. Do not hide cross-chat interception behind a claim of implicit activation.

Official docs checked 2026-12-24:
https://developers.openai.com/plugins/deploy/submission-errors
https://developers.openai.com/plugins/concepts/skills
https://developers.openai.com/plugins/build/plugins
https://help.openai.com/en/articles/8096356-chatgpt-custom-instructions
https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt
https://help.openai.com/en/articles/20001733-bringing-chat-and-work-together-in-chatgpt

## Project strategy examples
Translation and routine tasks: Instant when sufficient. Research and data projects: preserve verified inputs, backups and required checks. Complex changes: use adequate reasoning and run relevant tests.

## Verification
Optional local policy evaluator always_on.py takes explicit observed host state and task features. Tests check no separate routing call, no idle work, unknown state handling, capability conflicts, available-model selection and Instant → High → Instant recommendations. These do not prove natural-language recognition, host-level automatic activation, or subscription savings.
Fresh-chat acceptance test after adding the global instructions: 1) send a simple question with no @mention, inspect actual picker/model; 2) send a legitimate complex request and observe any actual escalation; 3) send or prepare a simple follow-up and check the actual picker, which may remain elevated. If necessary select Instant manually before sending. Verify whether plugin skill activation is actually surfaced; if not, mark unknown. Inspect only user-visible usage if the user requests it. No fabricated test success.
