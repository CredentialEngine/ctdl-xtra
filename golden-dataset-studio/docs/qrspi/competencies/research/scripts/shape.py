import json,collections,re,statistics,sys
names=json.load(open('org-names.json'))
L=[json.loads(l) for l in open('frameworks.jsonl')]
by=collections.defaultdict(list)
for x in L: by[x['owned_by']].append(x)
def shape(s):
    if not s: return s
    s=re.sub(r'\b[A-Z]{2,5}[ -]?\d{1,4}[A-Z]?\b','<CODE>',s)
    s=re.sub(r'\b(19|20)\d\d\s*[-–]\s*(19|20)?\d\d\b','<YEARS>',s)
    return s
for o in sys.argv[1:]:
    fs=by[o]; nm=names[o]['name']
    print('='*100); print(nm,o,'frameworks',len(fs))
    # name suffix after em dash / dash
    suf=collections.Counter()
    for f in fs:
        n=f['name'] or ''
        m=re.split(r'\s[—–-]\s|:\s',n)
        suf[m[-1] if len(m)>1 else '(no separator)']+=1
    print(' name tails',suf.most_common(6))
    print(' names ex',[f['name'] for f in fs[:4]])
    # description template
    tmpl=collections.Counter()
    for f in fs:
        d=f['description'] or ''; n=f['name'] or ''
        base=re.split(r'\s[—–-]\s',n)[0]
        t=d.replace(n,'<NAME>').replace(base,'<BASE>') if d else '(none)'
        tmpl[shape(t)[:140]]+=1
    print(' desc templates (top)',tmpl.most_common(4)); print(' distinct desc templates',len(tmpl))
    print(' inLanguage',collections.Counter(json.dumps(f['inLanguage']) for f in fs))
    print(' publisher==owner',collections.Counter(bool(f['publisher']) and all(o in p for p in f['publisher']) for f in fs),
          ' creator==owner',collections.Counter(bool(f['creator']) and all(o in p for p in f['creator']) for f in fs))
    print(' publisherName',collections.Counter(json.dumps(f['publisherName'])[:60] for f in fs).most_common(2))
    src=collections.Counter()
    for f in fs:
        s=f['source'] or []
        src[re.sub(r'^(https?://[^/]+).*',r'\1',s[0]) if s else '(none)']+=1
    print(' source hosts',src.most_common(4))
    print(' fw props',collections.Counter(p for f in fs for p in f['fw_props']).most_common())
    cat=collections.Counter()
    for f in fs: cat.update(f['categories'])
    print(' competencyCategory',cat.most_common(8))
    dep=collections.Counter()
    for f in fs: dep.update(f['depth'])
    print(' depth',dict(dep))
    n=[f['n_comp'] for f in fs]; print(' comps per fw median',statistics.median(n),'mean',round(statistics.mean(n),1),'max',max(n),'min',min(n),'total',sum(n))
    print(' listID ex',[f['listIDs'][:4] for f in fs[:3]])
    print(' comp props',collections.Counter({k:v for f in fs for k,v in f['comp_props'].items()}).most_common() if False else
          sorted({k for f in fs for k in f['comp_props']}))
    print(' sample texts',fs[0]['sample_text'][:2])
