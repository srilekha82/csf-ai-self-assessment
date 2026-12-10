---
applyTo: "prompts/**,.claude/commands/**"
---
- Agent results go only through a record script (`record_bank.py`, `record_dependencies.py`), never stored by hand.
- A prompt stands alone: it carries its own rules and does not point to a design document.
- A command holds only its steps: script calls, what to ask the user, when to stop.
- No agent in a client-run command (intake, prefill, check, score, report).
