"""Screenshots of the local, read-only Studio (build/serve_readonly.py on port 8041): real DOM, real rules.

    uv run --with playwright python docs/qrspi/credentials/build/shoot.py name=hash[@click-selector] ...
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

EXE = os.environ.get("CHROMIUM") or None  # a cached Playwright Chromium, if `playwright install` was skipped
OUT = Path(__file__).resolve().parent.parent / "screens"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        pg = await b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, timezone_id="America/Phoenix")
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: r.method != "GET" and errs.append(f"non-GET {r.method} {r.url}"))
        for arg in sys.argv[1:]:
            name, rest = arg.split("=", 1)
            hash_, *clicks = rest.split("@")
            await pg.goto(f"http://127.0.0.1:8041/{hash_}")
            await pg.wait_for_load_state("networkidle")
            if await pg.locator("form.idn select").count():
                sel = pg.locator("form.idn select")
                opts = await sel.locator("option").all_inner_texts()
                await sel.select_option(label=next(o for o in opts if "Jared" in o) if any("Jared" in o for o in opts) else opts[1])
                await pg.click("form.idn button[type=submit]")
                await pg.wait_for_load_state("networkidle")
            await pg.wait_for_timeout(2500)
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(400)
            for c in clicks:
                await pg.click(c)
                await pg.wait_for_timeout(1200)
            if os.environ.get("MOCK_TYPE_NAMES"):  # mockup only: show each Credential Type id by its CTDL label
                labels = json.loads((Path(__file__).parent / "credential-types.json").read_text())
                await pg.evaluate("""(L) => {
                  const fix = (v) => L[v.trim()] || v;
                  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                  for (let n; (n = w.nextNode());) if (L[n.nodeValue.trim()]) n.nodeValue = fix(n.nodeValue);
                  for (const el of document.querySelectorAll('input, textarea'))
                    if (L[el.value.trim()]) { el.value = fix(el.value); el.title = 'stored as ' + Object.keys(L).find(k => L[k] === el.value); }
                }""", labels)
                await pg.wait_for_timeout(200)
            await pg.screenshot(path=str(OUT / f"{name}.png"))
            print("shot", name)
        print("errors:", errs)
        await b.close()

asyncio.run(main())
