# Retired implementations

This folder is not part of the active CLI. Keep historical code and its tests
here rather than adding it back to `src/` or `tests/`.

| Folder | Contents |
| --- | --- |
| `legacy-engine/` | Original flat Python extraction engine (`src/lib/`), import bridge, matching historical tests, test doubles, and shared fixture snapshot. |
| `legacy-openai/` | Previous TypeScript/OpenAI implementation, documentation and historical fixtures, moved from `docs/legacy-openai/`. |
| `retired-python/` | Reverse-applicable unified diff of obsolete inline cleaning branches and the superseded scoring table renderer, including its retired tests/assertions. |

The CLI still needs visible-text HTML normalization, CTDL mapping for
`catalog transform`, and the browser user agent. These have been preserved in
the active implementations; the original versions remain in the historical
engine. No active command should import the archive.

Default pytest discovery, coverage, Ruff checks, installed package discovery
and Docker build context exclude this folder. The archived Python tests have
their own pytest configuration and fixture snapshot for historical inspection.
They are not part of the supported test suite and have not been revalidated in
their new location. If needed, use a separate process and the original
dependencies (including pytest and httpx2) to run them from
`archive/legacy-engine/`; do not add that engine to the active CLI's path.

The retired patch records the changes from the old files to the active files.
Use `git apply --reverse --check archive/retired-python/inline-cleaning-and-old-score.patch`
from the CLI root to check whether those specific edits can be restored against
a checkout. Do not reverse it as part of normal CLI operation.
