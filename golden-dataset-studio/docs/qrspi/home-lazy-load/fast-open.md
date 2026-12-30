# Opening a catalog fast

The Rules tab's list used to wait for every rule's counts, which needs the whole extraction and the one before it.

- **Rule counts are saved** (`rule_counts.py`, `<catalog>/<class>/rule-counts.json`, about 10 KB). They are exact: saved
  under the extraction, the one before it and each rule's own live events. A rule labelled since is worked out again.
  The home table's background process writes them; saving a label does nothing here.
- **The previous run is not loaded** to review a catalog. Only its row keys are asked for ("new in this version"), and
  they come from two columns (`PreviousRun`).
- **The extraction starts loading with the header**, and loads faster: Arrow shares repeated strings and sorts, and the
  garbage collector waits.
- **The inbox reads only what was added** to its index, skips the logs of catalogs its recipients never labelled, and
  sends the newest 200 items per sender (to review, and the rest) with counts of all. With 107,000 items an expert's
  inbox was 143 MB and took 9 s, every minute.

Before a deploy that changes `review.py` or `rule_counts.py`, run `golden-datasets home-table --workers 4` with the new
version: counts from other code are not used, and until they are written again catalogs open as slowly as before.

The cost: Compare is the one tab that needs the previous extraction, and now loads it itself. On WVU the first Compare
takes about a second longer.
