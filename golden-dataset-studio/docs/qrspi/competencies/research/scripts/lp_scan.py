import json, sys, urllib.request, concurrent.futures, time
U = "https://credentialengineregistry.org/ce-registry/search?envelope_ctdl_type=ceterms:LearningProgram&per_page=200&page=%d"
def get(p):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(U % p, headers={"User-Agent": "research-script"}), timeout=180) as r: return json.load(r)
        except Exception: time.sleep(4)
    return []
out = open(sys.argv[1], "w")
def scan(d):
    rows = []
    for e in d:
        m = e["decoded_resource"]; m = m.get("@graph", [m])[0]
        hits = []
        def walk(x, path):
            if isinstance(x, dict):
                if "ceterms:targetNode" in x and "credentialengineregistry.org" in str(x.get("ceterms:targetNode")):
                    hits.append({"path": path, "framework": x.get("ceterms:framework"), "frameworkName": x.get("ceterms:frameworkName")})
                for k, v in x.items(): walk(v, path + "/" + k if not k.startswith("@") else path)
            elif isinstance(x, list):
                for v in x: walk(v, path)
        walk(m, "")
        if hits:
            rows.append({"ctid": m.get("ceterms:ctid"), "name": m.get("ceterms:name"), "owned_by": e.get("owned_by"),
                         "subjectWebpage": m.get("ceterms:subjectWebpage"), "paths": sorted({h["path"] for h in hits}),
                         "frameworks": sorted({str(h["framework"]) for h in hits}), "frameworkNames": [h["frameworkName"] for h in hits[:2]]})
    return rows
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for d in ex.map(get, range(1, int(sys.argv[2]) + 1)):
        for r in scan(d): out.write(json.dumps(r) + "\n")
