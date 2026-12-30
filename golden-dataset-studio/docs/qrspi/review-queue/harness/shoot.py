"""Shoot the review inbox proposal: python shoot.py OUT scene=name[,scene=name...] (Studio on :8000, vite on :5191)."""
import asyncio, os, sys
from playwright.async_api import async_playwright
OUT = sys.argv[1]
SCENES = [x.split("=") for x in sys.argv[2].split(",")]
EXE = os.environ.get("CHROME")  # optional: a Chromium binary; Playwright's own when unset
CAT = "cuesta-curriqunet-com-catalog-iq-27137"
ROUTES = {
    "x": f"#/c/{CAT}/course/rules/course-description?row=BIOL110",
}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        pg = await b.new_page(viewport={"width": 1440, "height": 860}, device_scale_factor=2)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        for s, name in SCENES:
            route = ROUTES["x"]
            await pg.goto(f"http://localhost:5191/shots.html?s={s}{route}")
            await pg.wait_for_timeout(5000)
            await pg.screenshot(path=f"{OUT}/{name}.png")
        print(errs)
        await b.close()
asyncio.run(main())
