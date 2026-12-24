# The local model

Covers: `scripts/local_model.py`, `scripts/reading.py`, `scripts/read_soa_model.py`, `scripts/model_exam.py`,
`data/common/reading_rules.json`, `data/common/local_model.json`, `data/evals/soa_read/`, `data/evals/answer_read/`

A small language model that runs on the client's own computer. It is the one exception to "a client run calls no AI"
(`DESIGN_RULES.md`, Two kinds of use), and it has two jobs:

1. **SoA reading:** finds the listed attributes in an ISO 27001 SoA of any readable format; their text is prefilled.
2. **Answer check:** reads what people typed: which document and record it names, and whether it disagrees with the Status.

**No model is set yet.** Until `local_model.json` `model_file` names one, or whenever the model fails, a run works with
the scripts alone.

## How it works
Each job has three steps, and `run.py read-soa` and `run.py check` run them:

| Step | SoA reading | Answer check |
|---|---|---|
| A script writes the questions | `read_soa_model.py --prepare` | `check_answers.py --prepare` |
| The model answers them | `local_model.py ask <run> soa` | `local_model.py ask <run> answers` |
| A script checks and stores the replies | `read_soa_model.py --record` | `check_answers.py` |

`local_model.py` starts llama.cpp's server on this computer only, asks, and stops it. The model picks from fixed
answers or copies words; a script drops every word that is not in the text. The same question is not asked twice for
the same text, rules and model. The questions and replies are deleted afterwards.

**What it finds in an SoA** (`reading_rules.json` `soa`): applicable, status, how, owner, evidence, reason. The control ID
is a script's job. The SoA's words are copied as written; what was not found is in `soa_read_note.md`. Our own SoA
template needs no model. A scanned PDF has no text and is not read.

**What it changes in the answers:** a policy or record named in the typed text counts as proof, up to the Status
claimed. With no policy named the level is at most 1, with no record at most 2, as without a model. Words the prefill
wrote never count.

**Columns that disagree** ("planned for next year" at 3) are reported in `follow_up.md` and `score_note.md`. They lower the
level (`answers.agree.levels`: not done 0, now and then 1) only when `answers.agree.lowers` is true. It is false until a
model passes the exam's two marks for it.

**Who applies which check:** `reading_rules.json` `guardrails` lists every check and says script or model. It is a list for
the reader, and a data check keeps it complete; changing "script" to "model" there does not move a check.

## Choosing a model
1. Put the model (a GGUF file) and llama.cpp's program for your computer
   ([releases](https://github.com/ggml-org/llama.cpp/releases)) in `local_model/`.
2. Test it. The results are in `data/evals/soa_read/results/` and `data/evals/answer_read/results/`, one file per model:

   ```bash
   .venv/bin/python ./scripts/model_exam.py --model local_model/<file>.gguf
   ```
3. Write its file name in `data/common/local_model.json` `model_file`. For the package, also fill in `sha256` and `downloads`.

The exam asks what a client run asks, on made-up SoAs and answers. A model passes with 95% of the SoA attributes right
and at most 2% given to the wrong attribute, 95% of the answers' proof read right, and, to turn `lowers` on, 80% of the
disagreements caught with at most 3% of good answers flagged (`cases.json` `pass_marks`).

To change a rule's wording, try it with `--part tune`, then run the exam once: never fit a wording to the exam's cases.
A result counts for one model file and one version of the rules.
