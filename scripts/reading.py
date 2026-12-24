"""
What the packaged local model is asked and how its replies are checked: the questions built from the rules file, the
words it copied checked against the text, and the answer findings scoring uses.

Why:       the scripts that prepare a question, store a reply and use it must agree on the question's exact text, and
           the exam must ask what a client run asks. One module builds every question from
           data/common/reading_rules.json. It never starts the model: only local_model.py does.
Called by: read_soa_model.py, answers.py, check_answers.py, score.py, model_exam.py (imported, never run)
Input:     data/common/reading_rules.json; data/common/local_model.json (which model is set);
           <run_dir>/answer_findings.json (load_findings)
Output:    -

A question is {id, system, user, schema}. Its id is a hash of all three and of the model's name, so a stored reply is
used again only for exactly the same text, rules and model, and can never be applied to an answer that changed.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import LOCAL_MODEL, READING_RULES, read_json, run_file  # noqa: E402
import audit  # noqa: E402
import documents  # noqa: E402

RULES = json.loads(READING_RULES.read_text(encoding="utf-8"))
SOA, ANSWERS = RULES["soa"], RULES["answers"]
ANY_ID = re.compile(documents.ID_IN_TEXT.pattern, re.IGNORECASE)
VALUES_SHOWN, VALUE_LENGTH = 6, 160      # of a table column: enough to tell what it holds, within the model's limit


def model_name() -> str:
    """The model set in local_model.json (its file name); "" when none is, and nothing is read by a model."""
    return json.loads(LOCAL_MODEL.read_text(encoding="utf-8"))["model_file"]


# ── Questions ───────────────────────────────────────────────────────────────

def question(system: str, user: str, schema: dict, model: str) -> dict:
    schema = {"type": "object", "properties": schema, "required": list(schema), "additionalProperties": False}
    q = {"system": system, "user": user, "schema": schema}
    return {"id": audit.json_sha([q, model]), **q}


def _system(rule: dict, choices: dict, show) -> str:
    """The rule as the model reads it: its intro, the choices with what each means, the worked examples."""
    lines = [*rule["intro"], *[f"{k}: {means}" for k, means in choices.items()]]
    for e in rule["examples"]:
        answer = e["answer"] if isinstance(e["answer"], str) else json.dumps(e["answer"], ensure_ascii=False)
        lines.append(f"Example.\n{show(e)}\n-> {answer}")
    return "\n".join(lines)


def _means() -> dict:
    return {k: a["means"] for k, a in SOA["attributes"].items()}


def _show_column(e: dict) -> str:
    return f"Header: {e['header'] or '(blank)'}\nValues: " + " | ".join(e["values"])


def column_question(header: str, values: list[str], near: str, model: str) -> dict:
    """What one table column holds. near: text beside the table, such as a legend of its scale."""
    choices = {**_means(), **SOA["column"]["other"]}
    shown = [re.sub(r"\s+", " ", v)[:VALUE_LENGTH] for v in dict.fromkeys(values)][:VALUES_SHOWN]
    user = (f"Beside the table: {near}\n" if near else "") + _show_column({"header": header, "values": shown})
    return question(_system(SOA["column"], choices, _show_column), user, {"holds": {"enum": list(choices)}}, model)


def passage_question(control: str, text: str, model: str) -> dict:
    """The words a passage of running text gives for each attribute of one control."""
    show = lambda e: f"Control: {e['control']}\nText: {e['text']}"  # noqa: E731
    return question(_system(SOA["passage"], _means(), show), show({"control": control, "text": text}),
                    {k: {"type": "string"} for k in SOA["attributes"]}, model)


def _show_answer(e: dict) -> str:
    status = f"Status: {e['status']}\n" if "status" in e else ""
    return f"{status}Note: {e['note'] or '(blank)'}\nEvidence: {e['evidence'] or '(blank)'}"


def named_question(note: str, evidence: str, model: str) -> dict:
    """The written documents and the records the typed words name."""
    names = {"type": "array", "maxItems": 5, "items": {"type": "string"}}
    return question(_system(ANSWERS["named"], {}, _show_answer), _show_answer({"note": note, "evidence": evidence}),
                    {"written": names, "record": names}, model)


def agree_question(status: str, note: str, evidence: str, model: str) -> dict:
    """Whether the typed words disagree with the Status, and which words."""
    rule = ANSWERS["agree"]
    return question(_system(rule, rule["choices"], _show_answer),
                    _show_answer({"status": status, "note": note, "evidence": evidence}),
                    {"words": {"type": "string"}, "answer": {"enum": list(rule["choices"])}}, model)


# ── Replies ─────────────────────────────────────────────────────────────────

def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def copied(words, text: str) -> str:
    """The words, if they really are in the text (spaces and case aside) and hold a letter or a digit; else ""."""
    words = re.sub(r"\s+", " ", words).strip(" \"'“”.,;:") if isinstance(words, str) else ""
    return words if re.search(r"\w", words) and _plain(words) in _plain(text) else ""


def column_reply(reply) -> str | None:
    """The attribute the column holds; None when it holds none of them or the reply is not usable."""
    holds = reply.get("holds") if isinstance(reply, dict) else None
    return holds if holds in SOA["attributes"] else None


def passage_reply(reply, text: str) -> dict:
    """{attribute: words} for the words that are in the passage."""
    if not isinstance(reply, dict):
        return {}
    found = {k: copied(reply.get(k), text) for k in SOA["attributes"]}
    return {k: v for k, v in found.items() if v}


def named_reply(reply, note: str, evidence: str) -> dict:
    """{"written": [...], "record": [...]}: the names that are in the typed words. A Document ID is not one (a script
    looks those up)."""
    out = {}
    for kind in ("written", "record"):
        names = reply.get(kind) if isinstance(reply, dict) else None
        names = [copied(n, note) or copied(n, evidence) for n in names] if isinstance(names, list) else []
        out[kind] = [n for n in dict.fromkeys(names) if n and len(n) > 2 and ANY_ID.sub("", n).strip()]
    return out


def agree_reply(reply, note: str, evidence: str) -> dict | None:
    """{"answer", "words", "level"} of a disagreement whose words are in the text; None when they agree, or when no
    real words were given for it."""
    answer = reply.get("answer") if isinstance(reply, dict) else None
    level = ANSWERS["agree"]["levels"].get(answer)
    words = copied(reply.get("words"), note) or copied(reply.get("words"), evidence) if level is not None else ""
    return {"answer": answer, "words": words, "level": level} if words else None


# ── The filled questionnaire ────────────────────────────────────────────────

def typed(cells: dict, prefilled: list[str]) -> tuple[str, str]:
    """(Note, Evidence) as people typed them: without what the SoA prefill wrote and, in Evidence, without Document
    IDs."""
    note, evidence = cells["note"], cells["evidence"]
    for text in sorted(filter(None, prefilled), key=len, reverse=True):
        note, evidence = note.replace(text, ""), evidence.replace(text, "")
    evidence = ANY_ID.sub("", evidence)
    evidence = evidence.strip(" ,;\n") if re.search(r"\w", evidence) else ""
    return note.strip(), evidence


class Findings:
    """What the model read in the filled questionnaire (answer_findings.json), looked up by the question a line's
    cells give now. Without a stored reply it finds nothing, and the level rests on Document IDs alone. asked: the
    questions looked for and not found, {id: (question, the rows)}."""

    def __init__(self, readings: dict, model: str):
        self.readings, self.model, self.asked, self.row = readings, model, {}, ""
        self.used = set()      # ids of the stored replies a line still uses

    def _reply(self, q: dict):
        if q["id"] in self.readings:
            self.used.add(q["id"])
            return self.readings[q["id"]]["reply"]
        rows = self.asked.setdefault(q["id"], (q, []))[1]
        if self.row not in rows:
            rows.append(self.row)
        return None

    def named(self, cells: dict, prefilled: list[str]) -> dict:
        note, evidence = typed(cells, prefilled)
        if not note and not evidence:
            return {"written": [], "record": []}
        return named_reply(self._reply(named_question(note, evidence, self.model)), note, evidence)

    def disagrees(self, cells: dict) -> dict | None:
        """On everything in the Note and Evidence, the SoA's text included: a "planned" there disagrees too."""
        note, (_, evidence) = cells["note"], typed(cells, [])
        if not note and not evidence:
            return None
        return agree_reply(self._reply(agree_question(cells["status"], note, evidence, self.model)), note, evidence)


def load_findings(run_dir) -> Findings | None:
    """The run's findings; None when no model is set. With one set and nothing read yet, they are empty."""
    model = model_name()
    if not model:
        return None
    return Findings((read_json(run_file(run_dir, "answer_findings")) or {}).get("readings", {}), model)
