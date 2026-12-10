---
applyTo: "scripts/**"
---
- Every script calls `audit.begin` first and `finish` or `fail` on every exit, including refusals and bad input.
- Paths come from `config.py`; run-folder files only through `config.run_file()`. No literal file names.
- No rule, limit, label, column name or wording as a literal: read it from `data/` or `templates/`.
- One summary line on success, on stdout, starting `[<script>]`; detail goes to a file.
- A record script validates the whole agent file and rejects it on any problem (nothing stored).
- Reuse a shared helper instead of copying logic.
