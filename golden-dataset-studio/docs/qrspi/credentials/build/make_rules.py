"""The first-pass Credential rules for the six catalogs, in the rule-draft format (`golden-datasets rule draft`),
written to rules/<catalog>.json.

    uv run python docs/qrspi/credentials/build/make_rules.py && \
      for c in avc ccsf marshall ualr wvu uark; do uv run python docs/qrspi/credentials/build/try_rules.py $c; done

Every catalog gets the same ten rules: one page rule, one record locator and the eight properties. Five of them are
identical in all six catalogs (Credential Type, Subject Webpage, Life Cycle Status Type, Language, In Catalog); the
page rule, the locator, External Identifier, Name and Description follow each catalog's layout. A catalog adds a
rule only where its pages really differ (listed per catalog below, each with its reason).
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPE_TABLE = [{k: v for k, v in r.items() if k != "id"} for r in json.loads((HERE / "credential_type_table.json").read_text())]
LOC = "locator-credential-page"
#: A name that says its award: "Accountancy, M.Acc.", "Graduate Certificate in ...", "Ph.D. in History". Not
#: "Post Master's Family Nurse Practitioner" (no award) or a bare field ("Finance").
AWARD_IN_NAME = ("^(?=.*(?:, ?[A-Z][A-Za-z]{0,4}\\.|\\b[A-Z]{2,4}\\b|Certificat|Certification|Degree|Diploma|"
                 "Bachelor of|Master of|Doctor of|Associate of|Associate in|Ph\\.? ?D)).+$")
CATALOG_IDS = {"avc": "avc-elumenapp-com-catalog-2026-27-welcome", "ccsf": "ccsf-curricunet-com-catalog",
               "marshall": "catalog-marshall-edu", "ualr": "catalog-ualr-edu", "wvu": "catalog-wvu-edu",
               "uark": "training-uark-edu-portal-training"}
CATALOG_URLS = {"avc": "https://avc.elumenapp.com/catalog/2026-27", "ccsf": "https://ccsf.curricunet.com/catalog",
                "marshall": "https://catalog.marshall.edu", "ualr": "https://catalog.ualr.edu",
                "wvu": "https://catalog.wvu.edu", "uark": "https://training.uark.edu/portal/training"}


def prop(rule_id: str, path: str | None, label: str, definition: dict, what: str, how: str, why: str = "") -> dict:
    return {"rule_id": rule_id, "kind": "property", "ctdl_property": path, "property_label": label,
            "definition": {"locator": LOC, **definition}, "what": what, "how": how, "why": why, "examples": []}


def page_rule(definition: dict, what: str, how: str, why: str = "") -> dict:
    return {"rule_id": "credential-page", "kind": "page", "ctdl_property": None, "property_label": None,
            "definition": {**definition, "label": "Credential"}, "what": what, "how": how, "why": why,
            "examples": []}


def locator(definition: dict, what: str, how: str, why: str = "") -> dict:
    return {"rule_id": LOC, "kind": "locator", "ctdl_property": None, "property_label": None,
            "definition": {"page_rules": ["credential-page"], "scope": None, "repeat": None, "repeat_filter": None,
                           **definition}, "what": what, "how": how, "why": why, "examples": []}


def shared(cat: str) -> list[dict]:
    """The five rules every catalog shares, word for word."""
    return [
        prop("credential-type", "@type", "Credential Type",
             {"rule_type": "css", "input": {"from": "rule", "rule": "credential-name"}, "classify": TYPE_TABLE},
             "The CTDL class of the credential (ceterms:BachelorOfArtsDegree, ceterms:Certificate ...), from its name.",
             "The credential's Name, read against 64 award patterns, most specific first: 'Certificate of "
             "Achievement' before 'Certificate', 'B.S.N.' before 'B.S.', words before abbreviations. The first "
             "pattern found picks the class. A name no pattern fits gives no value.",
             "Jared and Jeanne: the type comes from the name only, never from units. When the name doesn't say the "
             "exact class, the most generic one it supports (Certificate, Bachelor's Degree, Degree), never plain "
             "Credential. California's Certificates of Achievement are plain Certificate, as in the Registry."),
        prop("credential-subject-webpage", "ceterms:subjectWebpage", "Subject Webpage",
             {"rule_type": "source_url", "input": {"from": "record"}},
             "The catalog page the credential is described on.", "The page's URL."),
        prop("credential-lifecycle", "ceterms:lifeCycleStatusType", "Life Cycle Status Type",
             {"rule_type": "constant", "value": "Active"},
             "Active, for every credential the current catalog lists.", "Always Active.",
             "The sheet: 'For the initial upload, this would typically be Active'."),
        prop("credential-language", "ceterms:inLanguage", "Language",
             {"rule_type": "constant", "value": "English"}, "English.", "Always English.",
             "Every page of this catalog is in English."),
        prop("credential-in-catalog", "ceterms:inCatalog", "In Catalog",
             {"rule_type": "constant", "value": CATALOG_URLS[cat]}, "The catalog's home page.",
             f"Always {CATALOG_URLS[cat]}."),
    ]


def external_id(definition: dict, what: str, how: str, why: str = "") -> dict:
    return prop("credential-external-id", "ceterms:identifier", "External Identifier", definition, what, how,
                why or "Issue #368: the code the catalog prints, else `credential-` and the normalized name.")


def generated(selector: str, page: bool = False) -> dict:
    d = {"rule_type": "css", "selector": selector, "transforms": ["collapse_ws", "generated_id:credential"]}
    return {**d, "input": {"from": "page"}} if page else d


# --- per catalog: catalogs/<catalog>.py, each with `rules() -> list[dict]` ---------------------------------------


def main() -> None:
    import importlib
    import sys

    sys.path.insert(0, str(HERE))
    (HERE / "rules").mkdir(exist_ok=True)
    for cat in sys.argv[1:] or CATALOG_IDS:
        try:
            make = importlib.import_module(f"catalogs.{cat}").rules
        except ModuleNotFoundError:
            print(cat, "no catalogs/%s.py yet" % cat)
            continue
        doc = {"catalog": CATALOG_IDS[cat], "rules": make()}
        (HERE / "rules" / f"{cat}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
        print(cat, len(doc["rules"]), "rules")


if __name__ == "__main__":
    main()
