# Screen harness

Draws the review inbox proposal into the real Studio for the screens in `../screens/`.

1. Copy `shots.html` to `web/shots.html`, and `main.tsx`, `proposal.tsx`, `proposal.css` to `web/src/shots/`.
2. Run a local Studio on a test root built from `tests/minicat.py` with two comments on BIOL110's description, by "Claude" (role ai) and "Engineer B" (role engineer) (port 8000), and `npx vite --port 5191` in `web/`.
3. `CHROME=<path to Chrome> python shoot.py OUT closed=closed,a=a,b=b,a-menu=a-menu` (each pair is `scene=file name`; scenes as in `proposal.tsx`: `closed`, concept `a`, concept `b`, `a-menu` with the From menu open). Every scene opens BIOL110 on the Description rule.
4. Delete the copies from `web/` afterwards.

The callouts and notes were drawn over the shots in a vector editor; the shots themselves are unedited.
