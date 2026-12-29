"""`golden-datasets review-inbox send | show | results | list` (inbox.py). Agents use these against storage; there is
no command to answer an item."""

from __future__ import annotations

import csv
import json
import sys

from . import inbox
from .log import FRESH
from .storage import open_root


def _events_of(root):
    from .context import Ctx
    from .review import LOADER

    return lambda catalog, cls: LOADER.log(Ctx(root, catalog, cls=cls)).events(FRESH)


def _roles(root) -> dict[str, str]:
    from .profiles import roles

    return roles(root)


def cmd_send(args) -> int:
    root = open_root(args.root)
    cands = inbox.read_items_file(args.file)
    doc = inbox.send(root, cands, args.to, args.by, args.role, title=args.title, n=args.sample, order=args.order,
                     seed=args.seed, skip_golden=args.skip_golden, dry_run=args.dry_run)
    _print_sent(doc, args)
    return 0


def _print_sent(doc: dict, args) -> None:
    n, word = len(doc["items"]), inbox.ROLE_WORD[args.to]
    cats = len({x["catalog"] for x in doc["items"]})
    head = "Would send" if args.dry_run else "Sent"
    print(f"{head} {n} row{'' if n == 1 else 's'} from {cats} catalog{'' if cats == 1 else 's'} to {word}"
          + (f" (sampled from {doc['candidates']})" if doc["strata"] else "") + ".")
    if doc["golden_named"]:
        verb = "left out" if args.skip_golden else "included; a person's answer rewrites their golden pages"
        print(f"{doc['golden_named']} row{'' if doc['golden_named'] == 1 else 's'} in catalogs with a golden dataset: {verb}.")
    for p, s in sorted((doc["strata"] or {}).items()):
        print(f"  {p:<32} {s['n']:>3} of {s['N']:<4} weight {s['weight']:.2f}")
    print(f"seed {doc['seed']}")
    if not args.dry_run:
        print(doc["id"])


def cmd_show(args) -> int:
    root = open_root(args.root)
    if args.batch:
        res = inbox.results(root, args.batch, _events_of(root), _roles(root))
        for x in res["items"]:
            print(f"{x['state']:<10} {x['catalog'][:40]:<40} {x['rule_id']:<28} {x.get('record_id') or x['page_stem']}")
        return 0
    if not args.to:
        print("say --to sme|engineer or --batch ID", file=sys.stderr)
        return 2
    box = inbox.inbox(root, args.to, args.person, _events_of(root), _roles(root))
    print(f"{inbox.ROLE_WORD[args.to]}: {len(box['items'])} items, {box['to_review']} to review")
    for x in box["items"]:
        print(f"{x['state']:<9} {x['at']}  {x['catalog'][:36]:<36} {x['rule_id']:<26} "
              f"{x.get('record_id') or x['page_stem']:<14} {x['from']:<8} {(x.get('note') or '')[:50]}")
    return 0


def cmd_results(args) -> int:
    root = open_root(args.root)
    res = inbox.results(root, args.batch, _events_of(root), _roles(root))
    if args.format == "json":
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.format == "csv":
        _print_csv(res)
        return 0
    _print_table(res)
    return 0


def _print_csv(res: dict) -> None:
    cols = ["catalog", "class", "rule_id", "row", "record_id", "page_stem", "ai_verdict", "golden", "state", "verdict", "by"]
    w = csv.DictWriter(sys.stdout, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(res["items"])


def _print_table(res: dict) -> None:
    b, c = res["batch"], res["counts"]
    print(f"{b.get('title') or b['id']}: {len(res['items'])} items. " + ", ".join(f"{n} {s}" for s, n in sorted(c.items())))
    print(f"{'property':<30} {'items':>5} {'answered':>8} {'correct':>7}  range (95%)")
    for p, s in sorted(res["properties"].items()):
        r = s["correct_range"]
        rng = f"{round(100 * r[0])}-{round(100 * r[1])}%" if r else "-"
        print(f"{p:<30} {s['items']:>5} {s['answered']:>8} {s['correct']:>7}  {rng}")


def cmd_list(args) -> int:
    root = open_root(args.root)
    for b in inbox.batches(root):
        print(f"{b['id']}  {b['at']}  to {b['to']:<8} {len(b['items']):>4} items  by {b['by']}  {b.get('title') or ''}")
    return 0
