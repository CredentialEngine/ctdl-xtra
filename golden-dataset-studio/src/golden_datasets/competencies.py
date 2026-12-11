"""Competency as its own class in the golden files (competencies spec §3, option C).

The Studio reviews a framework's competencies as two lists on the CompetencyFramework record (their text, and the id
rule's generated ids, matched by position). The golden files store each competency as its own record instead:

- `competency/<catalog>/<crawl>/<stem>/<stem>.json`: one record per competency, keyed `<framework id>--<competency id>`,
  with its External Identifier, Competency Text and Is Part Of (the framework's id);
- the framework's record holds only its own fields; the link is each competency's `ceasn:isPartOf`.
"""
from __future__ import annotations

from .engine import generated_id

FRAMEWORK = "competencyframework"
TEXT = "ceasn:hasTopChild>ceasn:competencyText"
ID = "ceasn:hasTopChild>ceterms:identifier"
_APPROVAL = ("source_url", "approval", "approved_by", "approved_at")


def not_in_files(cls: str) -> set[str]:
    """Columns no framework file holds: the competencies' texts and ids live in the competency records."""
    return {"Competency Text", "Competency External Identifier"} if cls == FRAMEWORK else set()


def folder(framework_folder: str) -> str:
    """The competencies' folder next to a framework page's folder (`competencyframework/…` → `competency/…`)."""
    return framework_folder.replace(f"{FRAMEWORK}/", "competency/", 1)


def split(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """A framework page's records → (the framework records, own fields only; the competency records)."""
    frameworks, competencies, used = [], [], set()
    for rec in records:
        fw, comps = _split_record(rec, used)
        frameworks.append(fw)
        competencies.extend(comps)
    return frameworks, competencies


def _split_record(rec: dict, used: set[str]) -> tuple[dict, list[dict]]:
    texts = [f for f in rec["fields"] if f.get("ctdl_property") == TEXT]
    fw_id = rec["golden_record_id"]
    # Each key is made from the reviewed text, as the id rule makes it (the id list is matched to the texts by
    # position, so a rejected or added competency would shift it)
    comps = [_competency(_unique(f"{fw_id}--{generated_id('competency', str(t['value']))}", used), fw_id, t)
             for t in texts]
    return rec | {"fields": [f for f in rec["fields"] if f.get("ctdl_property") not in (TEXT, ID)]}, comps


def _unique(key: str, used: set[str]) -> str:
    """The key, or with `-2`, `-3`, … when the page has it already: a framework that lists the same text twice, or
    two texts whose ids are cut to the same 100 characters (spec D8)."""
    out, n = key, 1
    while out in used:
        n += 1
        out = f"{key}-{n}"
    used.add(out)
    return out


def _competency(key: str, fw_id: str, text: dict) -> dict:
    keep = {k: text[k] for k in _APPROVAL if k in text}
    return {"golden_record_id": key, "approval": text.get("approval", "rule"), "fields": [
        {"ctdl_property": "ceterms:identifier", "property": "External Identifier", "value": key,
         "location": text.get("location"), **keep},
        {"ctdl_property": "ceasn:competencyText", "property": "Competency Text", "value": text["value"],
         "location": text.get("location"), **keep},
        {"ctdl_property": "ceasn:isPartOf", "property": "Is Part Of", "value": fw_id, "location": None, **keep},
    ]}
