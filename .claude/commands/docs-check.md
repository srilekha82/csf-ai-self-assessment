# /docs-check

Shows where the wiki has drifted from the code, so people can act on it. Changes nothing.
No argument. Run it on request: before a release, at an end-to-end run, or any time.

Tools: Bash, Read. Working directory: repo root. Read only the pages and diffs step 2 names.

## 1 — Candidates (git only, no reading)
If `git rev-parse --is-shallow-repository` prints `true`, first `git fetch --depth=500 origin main`.

Each `wiki/*.md` page (not `_Sidebar.md`, `_Footer.md`) lists the files it covers on its `Covers:` line (paths in
backticks; a path ending in `/` is a folder, `*` a pattern; other words there are notes). For each page:
- page date: `git log -1 --format=%cI -- wiki/<Page>.md`
- for each covered path: `git log -1 --format=%cI -- <path>`; a path that no longer exists is listed as **gone**.
A page is a **candidate** when any covered path changed after the page.

Also list as **not covered**: any file in `scripts/`, `.claude/commands/`, `prompts/`, `templates/`, or a
`data/**/*rules*.json` / `data/common/*.json` file, that no `Covers:` line names (by path, folder or pattern).

## 2 — Judge the candidates only
For each candidate: `git diff <page's last commit>..HEAD -- <its covered paths>`, then read the page. Is the page now
wrong, or missing something the change added? Ignore changes the page does not talk about.

## 3 — Report
One table: page · what drifted (one line) · suggested fix. Then the **gone** paths and the **not covered** files.
If nothing drifted, say so in one line. Do not edit anything; the user picks what to fix.
