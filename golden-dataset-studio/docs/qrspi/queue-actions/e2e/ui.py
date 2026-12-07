"""Drive the real Studio (Vite on 5191, overlay server on 8000, fake K2) through every queue and run bar action, and
check what K2 was asked to do. python ui.py <shots folder> <k2 log> <avc run> <marshall run> <wvu run>"""
import asyncio
import json
import re
import sys
import urllib.request

from playwright.async_api import async_playwright, expect

OUT, K2LOG, AVC, MAR, WVU = sys.argv[1:6]
EXE = ("/Users/eric/Library/Caches/ms-playwright/chromium-1254/chrome-mac-arm64/Google Chrome for Testing.app/"
       "Contents/MacOS/Google Chrome for Testing")
BASE = "http://localhost:5191/"
ok: list[str] = []
_q = json.load(urllib.request.urlopen("http://localhost:8000/api/agent-runs/queue", timeout=60))
RULE = {r["run"]: r["rules"][0] for r in _q["working"] + _q["waiting"]}
AVC_RULE, MAR_RULE, WVU_RULE = RULE[AVC], RULE[MAR], RULE[WVU]


def check(cond, what):
    if not cond:
        raise AssertionError(what)
    ok.append(what)
    print("PASS", what, flush=True)


def kills():
    try:
        return [json.loads(x) for x in open(K2LOG) if '"kill"' in x]
    except FileNotFoundError:
        return []


def spawned(run):
    return any(json.loads(x).get("run") == run for x in open(K2LOG) if '"spawn"' in x)


async def shot(pg, name):
    await pg.screenshot(path=f"{OUT}/{name}.png")


async def open_queue(pg):
    await pg.get_by_role("button", name="AI runs:").click()
    await expect(pg.get_by_test_id("queue-working")).to_be_visible()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE)
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                  timezone_id="America/Phoenix")
        # runs in every frame, the sandboxed catalog preview too, where localStorage throws
        await ctx.add_init_script("try{localStorage.setItem('studio.reviewer','\"Eric Riddoch\"');"
                                  "localStorage.setItem('studio.role','\"engineer\"');"
                                  "localStorage.setItem('studio.tour.seen','1')}catch(e){}")
        pg = await ctx.new_page()
        errs, dialogs = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        bad = []  # the Studio's own failed calls; the preview pane shows real catalog pages, whose errors aren't ours
        pg.on("response", lambda r: r.status >= 400 and "localhost" in r.url and bad.append(f"{r.status} {r.url}"))

        async def on_dialog(d):
            dialogs.append(d.message)
            await d.accept()
        pg.on("dialog", lambda d: asyncio.ensure_future(on_dialog(d)))

        # 1. The run bar on AVC Course, where Jared's run went quiet 32 min ago
        await pg.goto(BASE + "#/c/avc/course/rules/course-content-description")
        bar = pg.get_by_test_id("run-bar")
        await expect(bar).to_contain_text("isn't responding", timeout=120000)
        t = await bar.inner_text()
        check("Jared Diener's run" in t and re.search(r"started 3\d min ago", t), f"run bar names the run and the real gap: {t!r}")
        check("Mark as ended" not in t, "run bar has no Mark as ended")
        await expect(bar.get_by_role("button", name="AI runs: 2 working, 1 waiting")).to_be_visible()
        check(True, "run bar counts every catalog: AI runs: 2 working, 1 waiting")
        await shot(pg, "e2e-1-run-bar-quiet")

        # 1b. Watch from the run bar opens the run in the AI runs panel: the top bar, the warning, No word, both actions
        await bar.get_by_role("button", name="Watch").click()
        panel = pg.locator(".runs-panel")
        back = panel.locator(".nav-bar .nav-up")
        await expect(panel.locator(".nav-bar .nav-parent")).to_have_text("AI runs: 2 working, 1 waiting")
        check(await back.get_attribute("aria-label") == "Back to AI runs", "Watch opens the run under the top bar: AI runs: 2 working, 1 waiting")
        await expect(panel.locator(".q-lead")).to_contain_text("No word from Claude since it started")
        t = await panel.locator(".nav-title").inner_text()
        check(t.startswith("AI run on ") and t != "AI run on ", f"the bar titles the run: {t!r}")
        check(await panel.locator(".run-facts dd").first.inner_text() == "No word", "quiet run's State says No word")
        check(await panel.locator(".ac-foot button").all_inner_texts() == ["Cancel run", "Mark as ended"],
              "foot has Cancel run and Mark as ended")
        red = await panel.locator(".ac-foot .q-cancel").evaluate("e => getComputedStyle(e).color")
        check(red == "rgb(196, 50, 10)", f"Cancel run is danger red: {red}")
        await pg.mouse.move(5, 890)
        rest = await back.evaluate("e => getComputedStyle(e).borderColor + '|' + getComputedStyle(e).backgroundColor")
        check(rest == "rgba(0, 0, 0, 0)|rgba(0, 0, 0, 0)", f"no circle round the arrow at rest: {rest}")
        await shot(pg, "e2e-1b-watch-from-bar")
        await back.hover()
        await pg.wait_for_timeout(300)
        hov = await back.evaluate("e => getComputedStyle(e).borderColor")
        check(hov != "rgba(0, 0, 0, 0)", f"the circle shows on hover: {hov}")
        await shot(pg, "e2e-1c-arrow-hover")
        await back.click()

        # 2. The queue, opened from the Watch view's way back
        await expect(pg.get_by_test_id("queue-working")).to_be_visible()
        check(True, "← AI runs opens the queue")
        avc, mar, wvu = (pg.locator(f".q-item[data-run='{r}']") for r in (AVC, MAR, WVU))
        await expect(avc).to_contain_text("No word")
        check("it may have stopped" in await avc.inner_text(), "quiet AVC row says No word, may have stopped")
        check("1 min left" not in await avc.inner_text(), "quiet AVC row never says 1 min left")
        check(await mar.locator(".q-shimmer").count() == 1, "Marshall row (Claude wrote) has the animated Working label")
        check(await avc.locator(".q-shimmer").count() == 0, "quiet AVC row holds still")
        check(await wvu.locator(".q-watch").count() == 0 and await wvu.locator(".q-cancel").count() == 1,
              "waiting WVU row has Cancel only")
        check(await avc.locator("a.q-cat").get_attribute("href") == f"#/c/avc/course/rules/{AVC_RULE}",
              "AVC catalog link goes to its rule")
        await shot(pg, "e2e-2-queue")

        # 3. Watch a run on another catalog (Marshall), from the AVC page
        await mar.locator(".q-watch").click()
        live = pg.get_by_test_id("run-live")
        await expect(live).to_contain_text("Read 6 open annotations")
        check(True, "Watch opens Marshall's live run with Claude's note, from the AVC page")
        await expect(live.locator("a.q-cat")).to_have_attribute("href", f"#/c/marshall/course/rules/{MAR_RULE}")
        check(await pg.locator(".q-lead").count() == 0, "no quiet warning on a run Claude is reporting on")
        await shot(pg, "e2e-3-watch-marshall")
        check("Marshall Course:" in await pg.locator(".runs-panel .nav-title").inner_text(), "queue's run view titles the run")
        await pg.locator(".runs-panel .nav-up").click()

        # 4. Watch the quiet run: the amber box, then Cancel run from the detail
        await avc.click()
        await expect(pg.locator(".q-lead")).to_be_visible()
        check(True, "row click opens the quiet AVC run with the amber warning")
        await shot(pg, "e2e-4-watch-quiet")
        await pg.get_by_test_id("run-live").locator("xpath=..").get_by_role("button", name="Cancel run").click()
        await pg.wait_for_timeout(1500)
        check(dialogs[-1].startswith("Cancel Jared Diener's run on AVC Course"), f"detail Cancel asks: {dialogs[-1]!r}")
        for _ in range(60):
            if any(k["run"] == AVC for k in kills()):
                break
            await pg.wait_for_timeout(1000)
        check(any(k["run"] == AVC for k in kills()), "K2 was told to kill AVC's session")

        # 5. Cancel from a row: Marshall (Seth's), then WVU should start
        await pg.get_by_role("button", name="Close").click()
        await pg.goto(BASE + f"#/c/marshall/course/rules/{MAR_RULE}")
        await expect(bar).to_contain_text("Seth Alt", timeout=60000)
        check("Claude is working on" in await bar.inner_text(), f"Marshall run bar: {await bar.inner_text()!r}")
        await open_queue(pg)
        await expect(pg.locator(f".q-item[data-run='{AVC}']")).to_have_count(0, timeout=30000)
        check(True, "cancelled AVC run left the queue")
        await pg.locator(f".q-item[data-run='{MAR}'] .q-cancel").click()
        await pg.wait_for_timeout(1500)
        check(dialogs[-1].startswith("Cancel Seth Alt's run on Marshall Course"), f"row Cancel asks: {dialogs[-1]!r}")
        for _ in range(60):
            if any(k["run"] == MAR for k in kills()) and spawned(WVU):
                break
            await pg.wait_for_timeout(1000)
        check(any(k["run"] == MAR for k in kills()), "K2 was told to kill Marshall's session")
        check(spawned(WVU), "WVU took the freed place and was sent to K2")
        wv = pg.locator(f".q-item[data-run='{WVU}']")
        await expect(pg.get_by_test_id("queue-working").locator(f".q-item[data-run='{WVU}']")).to_be_visible(timeout=30000)
        check("(yours)" in await wv.inner_text(), "WVU row, now working, is marked (yours)")
        await shot(pg, "e2e-5-after-cancels")

        # 6. The catalog link navigates and closes the panel
        await wv.locator("a.q-cat").click()
        await pg.wait_for_timeout(1500)
        check(pg.url.endswith(f"#/c/wvu/course/rules/{WVU_RULE}"), f"catalog link opened WVU: {pg.url}")
        check(await pg.locator(".runs-panel").count() == 0, "panel closed after the catalog link")
        await expect(bar).to_contain_text("Claude is working on", timeout=30000)
        t = await bar.inner_text()
        check("your run" in t or "for you" in t or "Eric" not in t, f"run bar on WVU: {t!r}")
        await shot(pg, "e2e-6-wvu-run-bar")

        # 7. Cancel from the run bar
        await bar.get_by_role("button", name="Cancel").click()
        await pg.wait_for_timeout(1500)
        check(dialogs[-1].startswith("Cancel your run on WVU Course: "), f"run bar Cancel asks: {dialogs[-1]!r}")
        for _ in range(60):
            if any(k["run"] == WVU for k in kills()):
                break
            await pg.wait_for_timeout(1000)
        check(any(k["run"] == WVU for k in kills()), "K2 was told to kill WVU's session")

        check(not errs, f"no uncaught page errors: {errs}")
        print("Studio responses >= 400:", bad)
        check(not [b for b in bad if "/api/" in b], "no failed Studio API call")
        await b.close()
    print(f"\n{len(ok)} checks passed")

try:
    asyncio.run(main())
except Exception:
    print(f"FAILED after {len(ok)} checks")
    raise
