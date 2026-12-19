"""
The document catalogue: the usual documents and records, and which outcomes each usually supports.

Why:       the questionnaire names evidence by Document ID (the Documents sheet). The writer shows each row's usual
           documents, the answer check and scoring tell a written document from a record; all of them read the
           catalogue the same way, here.
Called by: write_questionnaire.py, prefill.py, check_answers.py, score.py
Input:     data/common/document_catalogue.json; NIST's CSF crosswalks (data/csf/crosswalks/, the file of each
           certification in config.CERT_FILES): ISO 27001's turns a CSF entry's ISO keys into CSF subcategories, and
           crosswalk() is the one reader of them for prefill.py, read_soa.py and score.py
Output:    none (functions)
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import CERT_FILES, CSF_CROSSWALKS, DOCUMENT_CATALOGUE, QUESTIONNAIRE_LAYOUT  # noqa: E402

LAYOUT = QUESTIONNAIRE_LAYOUT["documents"]
ID = re.compile(LAYOUT["id_pattern"])
ID_IN_TEXT = re.compile(r"\b" + LAYOUT["id_pattern"].strip("^$") + r"\b")


@lru_cache(maxsize=None)
def catalogue() -> dict:
    return json.loads(DOCUMENT_CATALOGUE.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def crosswalk(cert: str = "iso27001") -> dict:
    """NIST's crosswalk for a certification (its file: intake_options.json certs, config.CERT_FILES):
    {CSF subcategory: [control or clause ids]}. Read once."""
    return json.loads((CSF_CROSSWALKS / CERT_FILES[cert]).read_text(encoding="utf-8"))["csf_to_controls"]


def entries() -> list[dict]:
    return catalogue()["entries"]


def is_written(kind: str) -> bool:
    """A policy, procedure or plan (enough for level 2)."""
    return (kind or "").lower() in catalogue()["kinds"]["written"]


def is_record(kind: str) -> bool:
    """A record (needed from level 3)."""
    return (kind or "").lower() in catalogue()["kinds"]["record"]


def usual(subcategories: list[str]) -> list[dict]:
    """The catalogue entries that usually support these outcomes: a CSF outcome by its ISO 27001 controls and clauses
    (NIST's crosswalk), an AI RMF outcome by the entry's ai_rmf list. Those covering most of the outcomes' ISO keys
    (then most outcomes) first, in catalogue order otherwise."""
    keys = {k for s in subcategories for k in crosswalk().get(s, [])}
    found = []
    for n, e in enumerate(entries()):
        iso = len(keys & set(e.get("iso27001", [])))
        ai = len(set(subcategories) & set(e.get("ai_rmf", [])))
        if iso or ai:
            found.append((-iso, -ai, n, e))
    return [e for *_, e in sorted(found, key=lambda t: t[:3])]


def ids_in(value) -> list[str]:
    """The Document IDs named in an Evidence cell, in order, once each (case kept as written, upper-cased)."""
    return list(dict.fromkeys(m.upper() for m in ID_IN_TEXT.findall(str(value or "").upper())))
