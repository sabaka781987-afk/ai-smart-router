# Always-On Activation — verified boundaries

The private skill permits implicit invocation. Its discovery description now explicitly covers economical planning, context/prompt optimization, project continuation, debugging and repeated tool work. The host chooses whether to load it; no hidden hook or background task is installed. Simple replies should not load the skill solely to classify them; use the optional concise global instruction as the baseline if the user chooses to add it in ChatGPT settings. It is not automatically applied by publishing this package.

Activation audit must be response-specific:
- In a genuinely ordinary new chat, no @mention, Try in chat, pinned skill or other explicit selection. Use meaningful normal work. If the response exposes Sources → Skills and lists this exact skill under the verified plugin identity, one implicit invocation is confirmed.
- In explicitly selected chat, the same source entry confirms explicit invocation only.
- An absent Sources button, incomplete analytics, matching wording, installation or model self-report never confirms non-invocation or automatic activation.
- The active package version, version reported by the model, selected picker and actual executed model are distinct; record only positively verified values. One confirmed event does not mean all chats use the skill.
- Do not ask for routine self-audits, repeatedly reopen Usage or send extra paid benchmark prompts solely to collect activation data.

Optional activation.py checks supplied evidence and deduplicates results by response identity. It makes no host calls. The global instructions text is optional and should be merged without deleting existing user instructions; do not make account changes without authorization. Current official model selector documentation continues to describe automatic host escalation and manually selecting Instant before a next message. Custom instructions influence future responses in chats that use them. They cannot guarantee host skill loading or programmatically change the model.
