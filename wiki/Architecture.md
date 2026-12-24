# Architecture

Covers: `DESIGN_RULES.md` (principles), `scripts/config.py`, `scripts/cells.py`

The big picture: how bank building and client runs fit, and the principles every part follows. The rules themselves
are in [`DESIGN_RULES.md`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/DESIGN_RULES.md); this page
explains them.

## The big picture
```mermaid
flowchart LR
    subgraph build["Bank building (maintainer, occasional)"]
        S([NIST, CISA CSET, AI RMF Playbook]):::file --> B["/build-csf-bank, /ai-mapping, /build-ai-bank"]:::cmd
        B --> BK([question banks, committed]):::file
        P["you: review and accept"]:::you --> BK
    end
    subgraph run["Stage 1: questionnaire (every client)"]
        I["/generate-questions"]:::cmd --> Q([questionnaire_&lt;org&gt;.xlsx]):::file
    end
    BK --> I
    subgraph score["Stage 2: answers → profiles (every client)"]
        F([filled_questionnaire_&lt;org&gt;.xlsx]):::file --> SC["/score"]:::cmd --> D([profile drafts]):::file
        R["you: review and accept"]:::you --> PR([csf_profile, ai_rmf_profile]):::file
        D --> R
    end
    subgraph reports["Stage 3: reports (every client)"]
        RP["/report"]:::cmd --> H([report/: hub, CSF and AI RMF reports]):::file
    end
    Q --> F
    PR --> RP

    classDef cmd fill:#e5e7eb,stroke:#6b7280,color:#111
    classDef you fill:#dcfce7,stroke:#16a34a,color:#111
    classDef file fill:#f9fafb,stroke:#9ca3af,color:#111
    classDef later fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#555
```

- **Bank building** turns structured sources into question banks once, with checks and a person's review, and commits
  them. It runs when a source changes or a bank passes its age limit (183 days, about 6 months; `data/metadata.json`).
- **A client run** only picks from the banks by fixed rules and writes the workbook. It never builds a bank and needs
  no source files.

| | CSF sheet | AI RMF sheet | External AI sheet |
|---|---|---|---|
| Questions from | CISA's CSET, word for word | Written by an agent from the AI RMF Playbook, checked by a second, reviewed by a person | Written by an agent from a threat a person decided, checked by a second |
| Tailored by | Sector (bank); certifications set only hidden columns | AI in use, role, producer details, AI areas | Nothing: every client gets every reviewed question |
| More | [CSF track](CSF-track.md) | [AI RMF model](AI-RMF-model.md) | [External AI](External-AI.md) |

## How to read the diagrams
Every flow diagram in this wiki uses the same colours:

| Colour | Is |
|---|---|
| grey box | a command you run in Claude Code |
| blue box | a script |
| orange box | an AI agent |
| green box | you (a person's decision) |
| red box | where a run stops |
| rounded box | a file read or written |

## Principles
Each is a rule in `DESIGN_RULES.md`; this is the one-line why.
0. **A client run is scripts only.** Claude builds the banks, rules and code; a client run calls no AI and no
   network service, except a small [local model](Local-model.md) on the client's own computer (optional), whether its scripts are run as Python steps or through the Claude commands.
1. **Scripts never decide.** They parse, look up, validate and write. Judgement goes to an agent in three steps: a
   prepare script writes its input, the agent hands in a file, a record script checks and stores it, so judgement is
   always visible.
2. **Agents see only the items to judge,** as compact JSON a script prepared, never a PDF or a whole bank: focused,
   cheap and repeatable.
3. **Agents return patches,** only what they changed; a script merges them.
4. **One door for agent output:** a recording script checks the whole file and stores it only if all of it is valid,
   with a record of who decided what.
5. **Every writer is checked by a second agent** in a fresh context; two turns at most; what still fails goes to a
   person, whose decisions are never overwritten.
6. **Everything is audited** through one helper, `scripts/audit.py` ([Audit and traceability](Audit-and-traceability.md)).
7. **Policy lives in data files,** not code: changing a rule is a JSON edit; paths and shared lists come from
   `scripts/config.py`, once. Spreadsheet layouts live in `templates/`.
8. **Few scripts, one job each;** shared logic is imported, not copied. The client's workbooks are read and written
   through `scripts/cells.py`: a cell as text, the run a workbook belongs to, and text written so Excel never runs it
   as a formula. Every text file is read and written as UTF-8.
9. **Handoff by files:** each step reads and writes a validated file and passes paths; temporary files go in a
   gitignored `work/` folder.
10. **Prompts stand alone;** shared definitions reach agents through the files scripts prepare.
11. **Each fact in one place,** and the wiki kept in step with the code ([Making changes](Making-changes.md#keeping-the-wiki-in-step)).

## Stage 2 and Stage 3
Stage 2 scores the filled workbook into two self-rated profile spreadsheets (`templates/csf_org_profile_template.xlsx`,
`templates/ai_rmf_profile_template.xlsx`): a level per outcome, lowered where the answer does not support it, a priority
and a target. A person reviews the drafts and accepts them ([Scoring](Scoring.md)). Stage 3 reads only the accepted
profiles and writes a hub page and one report per framework, with a heatmap and a phased roadmap
([Reports](Reports.md)). Both are scripts only, with every rule and text in data files.
