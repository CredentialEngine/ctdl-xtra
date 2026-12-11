# For one owner: fetch its Course, LearningProgram and credential records (not competencies) and list
# every place they point at a Registry competency or framework.
import json, sys, urllib.request, collections, math, time
owner, outdir, classfile = sys.argv[1], sys.argv[2], sys.argv[3]
types = ["ceterms:Course", "ceterms:LearningProgram", "ceterms:LearningOpportunityProfile", "ceterms:AssessmentProfile"] + open(classfile).read().split()
B = "https://credentialengineregistry.org/ce-registry/search?owned_by=%s&envelope_ctdl_type=%s&per_page=200&page=%d"
def get(t, p):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(B % (owner, t, p), headers={"User-Agent": "research-script"}), timeout=180) as r:
                return json.load(r), int(r.headers.get("X-Total", 0))
        except Exception:
            time.sleep(3)
    raise SystemExit("failed " + t)
recs = []; counts = {}
for t in types:
    d, tot = get(t, 1)
    if not tot: continue
    counts[t] = tot; recs += d
    for p in range(2, math.ceil(tot / 200) + 1): recs += get(t, p)[0]
out = []
for e in recs:
    res = e["decoded_resource"]; main = res.get("@graph", [res])[0]
    hits = []
    def walk(x, path):
        if isinstance(x, dict):
            if "ceterms:targetNode" in x and "credentialengineregistry.org" in str(x.get("ceterms:targetNode")):
                hits.append({"path": path, "framework": x.get("ceterms:framework"), "frameworkName": x.get("ceterms:frameworkName"),
                             "targetNode": x.get("ceterms:targetNode"), "targetNodeName": x.get("ceterms:targetNodeName")})
            for k, v in x.items(): walk(v, path + "/" + k if not k.startswith("@") else path)
        elif isinstance(x, list):
            for v in x: walk(v, path)
        elif isinstance(x, str) and "credentialengineregistry.org/resources" in x and path.split("/")[-1] in ("ceterms:teaches", "ceterms:targetCompetency", "ceterms:assesses"):
            hits.append({"path": path, "uri": x})
    walk(main, "")
    if hits:
        out.append({"ctid": main.get("ceterms:ctid"), "type": main.get("@type"), "name": main.get("ceterms:name"),
                    "subjectWebpage": main.get("ceterms:subjectWebpage"), "hits": hits})
json.dump({"owner": owner, "type_counts": counts, "linking_records": out}, open(f"{outdir}/links-{owner}.json", "w"), indent=1)
print(owner, counts)
c = collections.Counter((o["type"], h["path"]) for o in out for h in o["hits"])
for k, v in c.most_common(): print("  ", k, v)
fws = collections.defaultdict(set)
for o in out:
    for h in o["hits"]:
        if h.get("framework"): fws[h["framework"]].add((o["type"], o["ctid"]))
print("  frameworks linked:", len(fws), " from >1 record:", sum(1 for s in fws.values() if len(s) > 1),
      " from records of different kinds:", sum(1 for s in fws.values() if len({t for t, _ in s}) > 1))
for f, s in [(f, s) for f, s in fws.items() if len({t for t, _ in s}) > 1][:8]: print("    ", f, sorted(s))
