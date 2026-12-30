# S: Spec for the review inbox

Status: spec, second draft, 2026-12-18. Waiting for the owner's review. Nothing is built or committed.

- Questions: [`01-questions.md`](01-questions.md). Research: [`02-research.md`](02-research.md). Owner's answers:
  [`answers-pass1.md`](answers-pass1.md), [`answers-pass2.md`](answers-pass2.md), and the review of the first
  draft's mockups, [`answers-pass3.md`](answers-pass3.md), which this draft follows.
- **For the owner to pick:** concept **A** or **B** for the open inbox (screens 2 and 3).
- **Open:** the "Send to SMEs" box in the comment form is described below but has no screen yet.

## What it is

Every role has an **inbox**: the Rules-tab rows that someone sent to that role to look at. An engineer who reviewed
a row can send it to the SMEs; an AI reviewer can send rows to the engineers or to the SMEs; an SME can send a row
back to the engineers. One item is one row of one rule, sent to one role.

Sending a row means leaving an ordinary comment on it, marked "Sent to SMEs" (or engineers). That comment is the
item's message, and it shows its author like every comment. There is no separate "reason" box. The person who gets
it answers with the row's usual ✓, ✕ or a reply comment.

Nothing in the inbox is AI-specific. An AI is one more sender, with the AI tag its comments already carry.

The first use: 40 rows where the AI judge and a rule found different values, sent by an AI reviewer to the SMEs as
one **batch**, sampled by property and shuffled, with the answers read back as rates.

## Why

Today, handing someone rows means sending links. Nothing shows the person what is waiting for them, what they have
done, or who wants what, and the sender has to read the rows one by one to find the answers. The Studio already
opens any row from a link (`?row=`), comments already show their author, and the answers already exist. The inbox
adds the list, the count, the sender filter and the read-back.

## What the reviewer sees

The screens are the **real Studio** running locally on the public test catalog (Cuesta), with the proposal drawn
into it by a harness ([`harness/`](harness/)). Names ("Engineer B", "Claude"), messages and catalogs other than
Cuesta are invented. The numbered parts are new; everything else is the Studio today.

### 1. Inbox closed

![The Inbox line at the top of the left column, and a row's comments one per cell](screens/1-inbox-closed.png)

- **Inbox line.** The first thing in the left column, above RULESET: inbox icon, "Inbox", and a soft red chip
  (`#e5675d`, white number) with the count of items still to review. No items: no chip. Clicking the line opens the
  inbox.
- **One cell per comment.** A row's comments become a bordered list, one cell per comment: author, role tag, time,
  then the text. Today they run together on one line joined by dots (`HistoryItem` in `rules/parts.tsx`). This
  applies to every row, in or out of an inbox; the rule-level discussion already looks like this.
- **"Sent to SMEs".** The comment that sent the row carries a small inbox icon and "Sent to SMEs" (or "Sent to
  engineers") in red ink at the end of its meta line.

### 2. Concept A: the inbox takes over the column

![Concept A: the inbox replaces the ruleset and property list while open](screens/2-concept-a.png)

While open, the inbox replaces the ruleset and property list, like a mail client's message list. × closes it
and brings them back (Esc already cancels an edit on the Rules tab, so the inbox doesn't take it). It shows about twelve items at once.

- **Header:** "Inbox", the chip, then "‹ 2 of 40 ›": plain chevrons, no button boxes, and only while the inbox is
  open. "2 of 40" counts the list as it is shown. Then ×.
- **From / To review / All:** the sender filter (screen 4). **To review** shows the items still to review;
  **All** keeps answered and read items in place, greyed, with their state icon.
- **The list**, grouped under catalog headers. Two lines per item: course (mono), property, time; then the sender
  (with the AI tag for an AI) and the first words of the sending comment. Unread items have a red dot and bold
  text. On the right: ✓, ✕ or a comment icon once answered. The open item has the accent edge. Clicking an item
  opens it; the list scrolls by itself and keeps the open item in view.
- **Keys:** `[` and `]` go to the previous and next item in the list as shown, across catalogs. Their hints join
  the footer only while the inbox is open. Tab still walks rows inside the rule.

### 3. Concept B: the inbox above the properties

![Concept B: a short scrolling inbox above the ruleset and property list](screens/3-concept-b.png)

The same inbox in a bordered box about four items tall, which scrolls. The ruleset and property list stay under
it, so review progress and comment counts stay in sight. Less of the inbox shows at once.

### 4. The From menu

![The From menu: the sender roles, and mark all from a role as read](screens/4-from-menu.png)

- **Everyone / AI / Engineers / SMEs**, by role only (no one by name), each with its count of items still to review;
  a role with no items isn't listed.
- **Mark all from AI as read**, **Mark all from engineers as read**: one confirm ("Mark 11 items from AI as read?"),
  then those items leave To review and the chip count without an answer. They stay under All as "read", and the
  sender's results count them as "read, not answered".

## Sending a row

- **From the Studio (people).** The comment form gets one checkbox under the note, like today's "Question for the
  institution" box: **Send to SMEs** for an engineer, **Send to engineers** for an SME. The role comes from the
  person's Studio profile. Saving the comment sends the row. No screen yet (open point above).
- **From the CLI (AI reviewers and scripts).** `review-inbox send` posts the same comment on each row of an items
  file, as the author given with `--by` and role `ai` or `engineer`, and writes the items as one batch.

Sending the same row to the same role again adds a comment and makes the item unread again; it doesn't add a second
item.

## States

For the people of the recipient role:

| What happened after the row was sent | State | In To review | In the chip |
|---|---|---|---|
| nothing, and you haven't opened it | **Unread** (red dot, bold) | yes | yes |
| you opened it | **Open** | yes | yes |
| anyone of the role answered with ✓ or ✕ | **Answered** | no | no |
| anyone of the role posted a comment on the row | **Replied** | no | no |
| you marked it read (one item, or "Mark all from") | **Read** | no, for you | no, for you |

Answered and replied are shared by the role: once one SME answers, the item leaves every SME's To review. Unread,
open and read are per person. Only people count as answering: an event counts if its author's role in the Studio's
profiles is the recipient role. AI events never answer an item.

## Order

The list follows the order items were sent, newest first, with consecutive items of one catalog under one catalog
header. A batch's items keep the batch's own order, set once when it is sent and the same for everyone:

1. The catalogs in a random order.
2. Inside each catalog, the items in a random order.
3. If more than 3 items in a row share a property or an AI verdict, that catalog's items are drawn again (up to 20
   tries, then kept).

Catalog blocks keep `]` in one catalog for a while, so the Studio loads a new catalog once per block, not on almost
every item (a cold load is 5 to 12 s for a big catalog). The seed is saved. With `--order given`, the file's order
is kept.

## Sampling (batches)

When the sender has more candidate rows than they want reviewed, `send --sample 40` draws the batch:

- **Strata = properties.** Each property gets its share of the 40 by its share of the candidates (proportional), at
  least 3; a property with 3 or fewer candidates is taken whole.
- Inside a property, rows are drawn round-robin over catalogs (as `strata.subject_queue` does), so catalogs and AI
  verdicts spread out. Catalog and verdict are counted in the results, not used as strata.
- The draw is seeded (`facets.shuffle`, ranked by `sha1(seed:key)`), and the batch records what's needed to weight
  answers back: each property's candidates (N) and sample (n), the floor, the seed, the sampler's version, and a hash
  of the candidates' keys.
- Without `--sample`, every row in the file is sent, and no weights are recorded.

## The items file (CLI input)

A CSV, one row per candidate. Example: [`examples/inbox-items.csv`](examples/inbox-items.csv) (test catalog,
invented messages).

| Column | Required | What |
|---|---|---|
| `catalog` | yes | catalog slug |
| `class` | yes | `course`, `learningprogram`, ... |
| `rule_id` | yes | the property rule, record locator or page rule |
| `row` | yes | anything `?row=` accepts: occurrence key, record id (`BIOL110` or `BIOL 110`), or page stem for a page rule |
| `message` | yes | the comment posted on the row; for a judge-vs-rule batch it names the judge's value |
| `ai_verdict` | no | `rule-right`, `judge-right`, `both-wrong` or `unsure`; kept for the results, never shown as a verdict |

`send` resolves every row against the catalog's latest extraction, one catalog at a time, and stores the row's key,
record id, page stem, the rule's version and the rule's value. If any row can't be resolved, nothing is sent and
every problem is listed at once.

## Storage

The sending comment lives where every comment lives: the catalog's annotation log, with one new field,
`sent_to: "sme"` (or `"engineer"`). So the row's comment cell, its author and Review order ("discussed first") work
unchanged.

So that the inbox opens without reading every catalog's log, the Studio root keeps a small index, outside the
manifest like findings:

- `review-inbox/items.jsonl`, append-only, one line per send: item id, catalog, class, rule, row key, record id,
  page stem, sender, sender's role, `to`, time, the comment's id, and the batch id if any.
- `review-inbox/reads.jsonl`, append-only: `{item, person, "opened" | "read"}`.
- `review-inbox/batches/<id>.json`, written once per batch: the batch's order, seed, sample strata and weights, the
  rule's value and AI verdict for each item, and whether its catalog had a golden dataset when it was sent.

Answered and replied states are read from the annotation logs of the catalogs that have items, and only those. An
invented line of `items.jsonl`:

```json
{"id": "it-7f3a", "catalog": "cuesta-curriqunet-com-catalog-iq-27137", "class": "course",
 "rule_id": "course-description", "row_key": "biol-110-general-biology-3f2a91@main > div:nth-of-type(2) > p:nth-of-type(1)",
 "record_id": "BIOL110", "page_stem": "biol-110-general-biology-3f2a91", "by": "Engineer B", "by_role": "engineer",
 "to": "sme", "at": "2026-12-18T18:02:11Z", "comment": "c-91d2", "batch": null}
```

## The CLI

A new `review-inbox` command group in the noun-verb style of `findings`. Agents use the CLI against storage; they
have no command to answer items.

```
$ golden-datasets review-inbox --help
Usage: golden-datasets review-inbox COMMAND

  Send Rules-tab rows to a role's inbox, and read the answers back.

Commands:
  send     Send the rows of an items file as one batch. Prints the batch id.
  show     A role's inbox, or one batch: each item's state.
  results  A batch's answers, by property, with ranges; --format json|csv for one line per item.
  list     Batches, newest first.

$ golden-datasets review-inbox send --help
Usage: golden-datasets review-inbox send --from FILE --to sme|engineer [OPTIONS]

  --from FILE          the items file (CSV, columns in the spec)
  --to sme|engineer    the inbox to send to
  --by NAME            the comments' author (default: the profile name)
  --role ai|engineer|sme   the author's role (default: from the profile)
  --title TEXT         the batch's name in list and results
  --sample N           draw N items, split by property (proportional, at least 3 each)
  --order blocks|given catalogs as random blocks, shuffled inside (default), or the file's order
  --seed N             for the sample and the order (default: random, and saved)
  --skip-golden        leave out rows on catalogs that have a golden dataset
  --dry-run            check and print what would be sent; write nothing
```

What `send` prints (invented):

```
Checked 457 rows in 12 catalogs: all found.
Sample: 40 of 457, by property: description 15, credit_value 8, name 6, prerequisite 5, code 3, language 3.
6 items are on catalogs with a golden dataset (northfield-cc, lakeside-college). A person's answer there rewrites
the golden page. Run again with --skip-golden to leave them out.
Sent 40 rows to the SME inbox as Claude (ai): batch b-20261218-judge.
```

What `results` prints for a batch (invented numbers; ranges are 95% Wilson intervals, explained under the table):

```
$ golden-datasets review-inbox results b-20261218-judge
Judge and rule disagree: 40 items. 34 answered, 3 replied, 2 read without an answer, 1 still to review.

Judge right = the reviewer marked the rule wrong (✕). Of the answered items in each property:

property       candidates  items  answered  rule right  judge right  other  judge right %  range
description           180     15        13           3           10      0             77  50-92
credit_value           95      8         6           2            4      0             67  30-90
name                   70      6         6           4            2      0             33  10-70
prerequisite           60      5         4           1            2      1             50  15-85
code                   40      3         3           2            1      0             33   6-79
language               12      3         2           0            2      0            100  34-100

Weighted by candidates (each item stands for candidates/items rows of its property):
judge right 61%, rule right 35%.

The range is where the true share probably is (95%), given how few items were checked. With 3 items, a property
says "we looked at 3"; it is not a rate.

Replies are listed with --replies. By catalog and by AI verdict: --by catalog, --by ai-verdict.
```

"Other" is a ✕ whose value is neither the rule's nor the judge's (both wrong). `--format csv|json` gives one line
per item: catalog, class, rule, course, state, verdict, the value written with ✕, who answered and when, replies,
the AI verdict, the property and the weight.

## The API

| Route | What |
|---|---|
| `GET /api/inbox?to=sme` | the role's items with sender, message start, catalog, property, time, and state for the person asking; counts per sender; no catalog load beyond reading logs |
| `POST /api/inbox/reads` | `{items: [...], kind: "opened" \| "read"}` for the person asking; "Mark all from" sends the ids it shows |

Sending from the Studio goes through today's `POST /api/catalogs/{catalog}/annotations` with `sent_to` set; the
server appends the index line. Answers go through the same route as today. A new `server/routes_inbox.py` holds the
routes; one shared function reads states for the routes and the CLI.

## Golden datasets

There is no "golden catalog". An inbox can hold rows from any catalog. Two facts the sender should know:

- A person's ✓ or ✕ on a catalog that has a golden dataset rewrites that page in the latest golden dataset, as any
  answer does today. So `send` names those items, records them in the batch, and `--skip-golden` leaves them out.
  The first batch uses `--skip-golden`.
- AI senders never answer items: the CLI has no answer command, and AI events don't count as answers. The sending
  comment is a comment, not a verdict, so it doesn't touch golden files.

No server-side guard is added.

## Not in this feature

- An inbox for one named person (items go to a role). The `to` field can take a name later.
- The reason box, "Use this value", the bar under the top bar, and the items panel overlay of the first draft.
- A new verdict for "unsure"; a blind slice; an "unsure first" ranking.
- Marking an item unread again (the reads file allows it later).
- Buttons that send rows from an AI run report, Compare or Evals.
- Telemetry. Today's spans can't see row-to-row movement; [`telemetry-baseline.md`](telemetry-baseline.md)
  section 3 is the hand-off for the separate telemetry workstream. This feature changes no telemetry code.

## Privacy (ctdl-xtra is public)

- The first batch's items file is made on a laptop from a private sample and sent with the CLI. It is never written
  under this repo.
- Tests use the `tests/minicat.py` catalog with neutral names ("SME A", "Engineer B"), always passed explicitly
  because `mark()` defaults the author to a real name.
- Screens in this folder come from a local Studio on the test catalog, with invented names and messages.

## Tests

- `send`: resolves each `row` form (key, record id with and without a space, page stem); refuses a file with unknown
  rows and lists all of them; `--dry-run` writes nothing; `--skip-golden` drops golden items; each row gets one
  comment with `sent_to`, and one index line; sending a row twice makes one item.
- Sample: proportional with floor 3, small properties taken whole, the same seed gives the same draw, weights sum to
  the candidates. Order: catalogs stay in blocks; the same seed gives the same order; no run of more than 3 when
  avoidable.
- States: ✓, ✕, ✕ taken back, a reply comment, an AI event (ignored), an author whose role isn't the recipient
  role (ignored), opened and read per person; a row whose key changed is found by record id and page stem.
- Results: counts and Wilson ranges against hand-computed values (0 of 3 gives 0-56%); read-without-answer counted
  apart.
- Web: the Inbox line and chip (no chip at zero); the open inbox (concept chosen) with From, To review and All;
  "Mark all from" with its confirm; `[` and `]` follow the shown list and respect the key guard; their hints show
  only while open; comments render one per cell with the "Sent to" tag; the Send box shows the other role.
