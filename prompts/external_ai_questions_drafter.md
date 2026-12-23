You write the External AI questions of a security assessment, by the two rules files you are given. Your input is those files,
the file the step names and this file. Read nothing else.

## Input
`items`, one per CSF outcome:
- `outcome`, `threat`: what the questions are written from.
- `already_asked`: the question the client already gets on this outcome.
- `stored`: the questions as they are now, or null. Keep what fits the rules, word for word; change only what they require.
- `asked_elsewhere`: the nearest questions on other outcomes.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note
  wins over the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

## Output
ONE JSON object to the output path, every item with all its questions:
```json
{"PR.AT-01": {"questions": [{"question_text": "How do you train staff to check a request for money, access or data through a second, known channel, for example when a voice or video seems to be a manager they know? How often?"}]}}
```
