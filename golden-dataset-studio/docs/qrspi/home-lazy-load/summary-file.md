# The home page's summary file

`home-table.json` in the Studio's root holds the home page's numbers for every catalog and class
(`src/golden_datasets/home_table.py`). A visit reads it from memory: no annotation log, no extraction.

| | Before | With the file |
|---|---|---|
| Stats for the first 20 rows, 4 classes, fresh server | 77 s | 0.3 s |
| `/api/catalogs` | 2.2 s | 0.13 s |
| Server memory after that | 5.7 GB | 100 MB |

Measured on 141 catalogs (113 of them research) with 1.3 million annotation lines, on a busy laptop.

While the server warms its rule lists after a restart, `/api/catalogs` took 5.3 s and now takes 0.03 s: a card's counts
come from the file, only catalogs experts label are warmed, and Python hands its lock over sooner.

What is traded away: the numbers can be old.

- A label in the Studio: about a minute, plus the count itself. The save only marks the catalog as due.
- A log written by something else: found by a check every 5 minutes.
- A published dataset, a score or a changed role: up to an hour, for catalogs experts label.
- A catalog not counted yet shows as loading, and goes to the front of the line.

Counts run in a separate low-priority process, eight catalogs at a time, so their memory is returned.

The first count of all 534 catalog and class pairs took 2 min 36 s with four workers. Do it before a first deploy,
with `golden-datasets home-table --workers 4`. After that only what changed is counted.
