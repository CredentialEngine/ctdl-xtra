import sys, json, glob, os
from bs4 import BeautifulSoup
d = sys.argv[1]
rows = []
for f in sorted(glob.glob(os.path.join(d, 'pages', '*.html'))):
    s = BeautifulSoup(open(f, encoding='utf-8'), 'html.parser')
    pk = s.find('meta', attrs={'name': 'page_kind'})
    canon = s.find('link', rel='canonical')
    cards = []
    for c in s.select('[data-learn-uid^="exam."]'):
        t = c.select_one('.exam-card-title')
        ps = c.select('p')
        lang = next((p.get_text(' ', strip=True) for p in ps if 'Languages:' in p.get_text()), None)
        ret = c.select_one('.retirement-date-container')
        desc = c.select_one('div.font-size-sm p')
        cards.append(dict(uid=c['data-learn-uid'], type=c.get('data-learn-type'), title=t.get_text(' ', strip=True) if t else None,
            languages=lang, retirement=ret.get_text(' ', strip=True) if ret else None,
            description=desc.get_text(' ', strip=True) if desc else None))
    rows.append(dict(file=os.path.basename(f), page_kind=pk['content'] if pk else None,
        canonical=canon['href'] if canon else None, h1=s.h1.get_text(' ', strip=True), cards=cards))
json.dump(rows, open('cards.json', 'w'), indent=1, ensure_ascii=False)
for r in rows:
    print(r['page_kind'], r['h1'][:50], '| cards:', len(r['cards']))
    for c in r['cards']:
        print('    ', c['uid'], c['type'], '|', c['title'], '|', (c['description'] or '-')[:70])
