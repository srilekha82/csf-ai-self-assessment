# /how-to

Lists what you can do in this repo, or answers a how-to question from the wiki.
Argument: optional, a question ("change a bank's age limit", "what is an AI area").

Tools: Bash, Read. Working directory: repo root. Read only what a step names; never the whole wiki.

## No argument: what you can do
For each file in `.claude/commands/`, print its name as a command (`/<name>`) and its third line (the one-line
purpose). Then one line: "Ask `/how-to <question>` for anything else."

## With a question
1. Read `wiki/Home.md`, the "I want to…" table, and pick the one page that answers. A term: `wiki/Glossary.md`.
2. Read only that page, and only the file it links to if the page itself does not answer.
3. Answer in a few lines, then the page:
   `https://github.com/srilekha82/csf-ai-self-assessment/wiki/<Page>` (the file name without `.md`).

If no page answers, say so and suggest raising an issue.
