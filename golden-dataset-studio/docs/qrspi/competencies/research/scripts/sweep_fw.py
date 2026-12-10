import json, sys, urllib.request, concurrent.futures, collections, time
OUT = sys.argv[1]
U = "https://credentialengineregistry.org/ce-registry/search?@type=ceasn:CompetencyFramework&per_page=100&page=%d"
def val(x):
    if isinstance(x, dict): return next(iter(x.values()), None)
    return x
def lang_keys(x):
    return list(x.keys()) if isinstance(x, dict) else None
def get(p):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(U % p, headers={"User-Agent": "research-script"}), timeout=120) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(3)
    return []
def compact(e):
    g = e["decoded_resource"].get("@graph", [])
    fw = next((n for n in g if n.get("@type") == "ceasn:CompetencyFramework"), {})
    comps = [n for n in g if n.get("@type") == "ceasn:Competency"]
    cats = collections.Counter(str(val(n.get("ceasn:competencyCategory"))) for n in comps)
    def depth(n):
        return "top" if n.get("ceasn:isTopChildOf") else ("child" if n.get("ceasn:isChildOf") else "none")
    dep = collections.Counter(depth(n) for n in comps)
    props = collections.Counter(k for n in comps for k in n)
    return {
        "ctid": fw.get("ceterms:ctid"), "owned_by": e.get("owned_by"), "published_by": e.get("published_by"),
        "name": val(fw.get("ceasn:name")), "name_lang_keys": lang_keys(fw.get("ceasn:name")),
        "description": val(fw.get("ceasn:description")), "inLanguage": fw.get("ceasn:inLanguage"),
        "publisher": fw.get("ceasn:publisher"), "publisherName": fw.get("ceasn:publisherName"),
        "creator": fw.get("ceasn:creator"), "source": fw.get("ceasn:source"),
        "fw_props": sorted(fw.keys()), "n_comp": len(comps), "n_topchild": len(fw.get("ceasn:hasTopChild", []) or []),
        "categories": dict(cats), "depth": dict(dep), "comp_props": dict(props),
        "sample_text": [val(n.get("ceasn:competencyText")) for n in comps[:3]],
        "listIDs": [n.get("ceasn:listID") for n in comps[:6]],
        "comp_ctids": [n.get("ceterms:ctid") for n in comps],
        "comp_texts": [val(n.get("ceasn:competencyText")) for n in comps],
        "comp_ispartof": [n.get("ceasn:isPartOf") for n in comps],
        "updated_at": e.get("node_headers", {}).get("updated_at"),
    }
pages = int(sys.argv[2])
with open(OUT, "w") as f, concurrent.futures.ThreadPoolExecutor(6) as ex:
    for d in ex.map(get, range(1, pages + 1)):
        for e in d:
            try: f.write(json.dumps(compact(e)) + "\n")
            except Exception as ex2: print("err", ex2, file=sys.stderr)
