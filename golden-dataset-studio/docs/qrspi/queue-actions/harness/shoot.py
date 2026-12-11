import asyncio, sys
from playwright.async_api import async_playwright
OUT = sys.argv[1]
SCENES = [x.split("=") for x in sys.argv[2].split(",")]
EXE = "/Users/eric/Library/Caches/ms-playwright/chromium-1254/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        pg = await b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, timezone_id="America/Phoenix")
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        for s, name in SCENES:
            await pg.goto(f"http://localhost:5191/shots.html?s={s}#/c/avc/learningprogram/rules/learningprogram-page")
            await pg.wait_for_selector(".run-bar", timeout=120000); await pg.wait_for_timeout(6000)
            await pg.wait_for_timeout(2500)
            await pg.screenshot(path=f"{OUT}/{name}.png")
        print(errs)
        await b.close()
asyncio.run(main())
