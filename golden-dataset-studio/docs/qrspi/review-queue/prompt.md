# Original prompt (owner, 2026-12-18)

> Start a QRSPI for a new Golden Rules Studio feature: "records of interest", also called a review queue. Do the
> Questions phase only, then stop for the owner's review.
>
> Need: engineers and AI agents often want a person to look at a specific set of records: disagreements between the
> judge and the rules, spot-check samples, AI "unsure" items, regressions after a ruleset publish. Today the only way
> is a list of deep links (`#/c/<catalog>/<class>/rules/<rule>?row=<occurrence_key>`), which is clunky for 40 items.
> The owner thinks this has broad use. First real use case: 40 sampled judge-vs-rule disagreements on research
> catalogs, 4 of them still unsure. They are in the private knowledge repo (read for the shape of the data only; never
> copy its contents into this public repo).
>
> Possibly tie in: read-only use of the Studio's telemetry (OTel) to see how reviewers actually move through the UI.
> Telemetry work lives in its own separate workspace; only reference it, don't do that work here.

Follow-up the same evening:

> Consider stratification when a queue is built from a sample (by property, catalog, verdict), and a shuffle or
> randomised order so reviewers don't see items in a biased order.
