import asyncio, sys
from playwright.async_api import async_playwright
OUT, FR = sys.argv[1], sys.argv[2]
EXE = "/Users/eric/Library/Caches/ms-playwright/chromium-1254/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        pg = await b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, timezone_id="America/Phoenix")
        await pg.goto("http://localhost:5191/shots.html?s=queue#/c/avc/learningprogram/rules/learningprogram-page")
        await pg.wait_for_selector("aside.run-watch .q-item", timeout=120000)
        await pg.wait_for_timeout(2000)
        await pg.screenshot(path=f"{OUT}/1-queue-actions.png")
        sec = pg.locator("aside.run-watch .runs-sec").first
        for i in range(40):  # 2 s at 20 fps: one sweep of the shimmer, about one and a half pulses
            await sec.screenshot(path=f"{FR}/f{i:03d}.png", animations="allow")
            await pg.wait_for_timeout(50)
        await b.close()
asyncio.run(main())
