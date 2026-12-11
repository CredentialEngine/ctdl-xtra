"""properties/credential.csv from Jared's tab (credential-properties-2026-12-07.csv), through the same code
`properties sync` uses, with two changes Eric approved on 2026-12-07 (answers-pass2.md):
- Subject Webpage added as an eighth Phase 1 property (the Minimum Data Policy requires it);
- Credential Type's vocabulary is all 48 CTDL subclasses of ceterms:Credential, as class ids.

    uv run python docs/qrspi/credentials/build/make_properties.py
"""
import csv, json
from pathlib import Path
from golden_datasets import properties

HERE = Path(__file__).resolve().parent
SCHEMA = Path.home() / "repos/xtra-mockup/reference/ctdl/ctdl-schema.json"


def subclasses() -> list[tuple[str, str]]:
    graph = json.loads(SCHEMA.read_text())["@graph"]
    parent = {}
    label = {}
    for g in graph:
        if g.get("@type") == "rdfs:Class":
            sup = g.get("rdfs:subClassOf") or []
            parent[g["@id"]] = sup if isinstance(sup, list) else [sup]
            label[g["@id"]] = (g.get("rdfs:label") or {}).get("en-US", g["@id"])
    def under(c, seen=()):
        return any(p == "ceterms:Credential" or (p not in seen and under(p, seen + (p,))) for p in parent.get(c, []))
    return sorted((c, label[c]) for c in parent if under(c))


rows = list(csv.reader(open(HERE.parent / "credential-properties-2026-12-07.csv")))
head = rows[0]
col = {h.strip(): i for i, h in enumerate(head)}
classes = subclasses()
assert len(classes) == 48, len(classes)
for r in rows[1:]:
    if r[col["CTDL Property Label"]] == "Credential Type":
        r[col["Controlled Vocabulary"]] = "\n".join(c for c, _ in classes)
        r[col["Sample"]] = "ceterms:BachelorOfArtsDegree"
        r[col["CLI Extraction Label"]] = "@type"  # not a CTDL property: the node's JSON-LD type
web = [""] * len(head)
for k, v in {"xTRA Status": "Phase 1", "Top Level Class": "ceterms:Credential", "CTDL Property Label": "Subject Webpage",
             "CTDL Shorthand URI": "ceterms:subjectWebpage", "CLI Extraction Label": "ceterms:subjectWebpage",
             "Value Type": "xsd:anyURI", "Definition": "Webpage that describes this entity.",
             "Multiple Values": "Single", "Sample": "https://example.org/resource/123"}.items():
    web[col[k]] = v
rows.insert(5, web)  # after Description, before Life Cycle Status Type
out, warnings = properties.from_sheet(rows, "credential")
properties.write(out, "credential")
(HERE / "credential-types.json").write_text(json.dumps(dict(classes), indent=1) + "\n")
print("\n".join(warnings))
print(f"{len(out)} rows -> {properties.file_of('credential')}")
