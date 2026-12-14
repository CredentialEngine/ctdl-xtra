"""The PR's two images: a Studio screenshot with numbered outlines, and below it the golden JSON with the same numbers
on the values they became. Runs against a local Studio on port 8043 (see shoot.py).

    ../xtra-cli/.venv/bin/python -I docs/qrspi/assessment-profiles/tools/annotate.py
"""
import asyncio
import html
import json
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

STUDIO = "http://127.0.0.1:8043/#/c/mslearn/assessmentprofile/records/"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "images"
TMP = Path(tempfile.mkdtemp())  # the plain screenshots and the pages that frame them
COLORS = {1: "#7c3aed", 2: "#c2410c", 3: "#1d4ed8", 4: "#15803d"}
W, H = 1440, 900


async def open_record(pg, rec: str) -> None:
    await pg.goto(STUDIO + rec)
    await pg.wait_for_load_state("networkidle")
    if await pg.locator("form.idn select").count():
        sel = pg.locator("form.idn select")
        opts = await sel.locator("option").all_inner_texts()
        await sel.select_option(label=next((o for o in opts if "Jared" in o), opts[1]))
        await pg.click("form.idn button[type=submit]")
        await pg.wait_for_load_state("networkidle")
    await pg.wait_for_timeout(3000)
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(500)


def frame(pg):
    return next(f for f in pg.frames if "/render" in f.url)


async def box(loc, pad: float = 3) -> dict:
    b = await loc.bounding_box()
    return {"x": b["x"] - pad, "y": b["y"] - pad, "w": b["width"] + 2 * pad, "h": b["height"] + 2 * pad}


async def common_box(pg, selector: str, pad: float = 4) -> dict:
    """The box of the nearest element that holds every match of `selector`."""
    b = await pg.evaluate("""(s) => {
      const els = [...document.querySelectorAll(s)];
      let a = els[0].parentElement;
      while (!els.every((e) => a.contains(e))) a = a.parentElement;
      const r = a.getBoundingClientRect();
      return {x: r.x, y: r.y, width: r.width, height: r.height};
    }""", selector)
    return {"x": b["x"] - pad, "y": b["y"] - pad, "w": b["width"] + 2 * pad, "h": b["height"] + 2 * pad}


def badge(n: int, x: float, y: float) -> str:
    return (f'<g><circle cx="{x}" cy="{y}" r="11" fill="{COLORS[n]}" stroke="#fff" stroke-width="2"/>'
            f'<text x="{x}" y="{y + 4.5}" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">{n}</text></g>')


def overlay(marks: list[tuple[int, dict]]) -> str:
    out = []
    for n, b in marks:
        out.append(f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" rx="4" fill="none" '
                   f'stroke="{COLORS[n]}" stroke-width="2.5"/>')
        out.append(badge(n, b["x"], b["y"]))
    return f'<svg class="ov" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{"".join(out)}</svg>'


def hl(n: int, text: str) -> str:
    return f'<span class="hl" style="border-color:{COLORS[n]}">{html.escape(text)}</span>'


def code(lines: list[tuple[int | None, str]]) -> str:
    """Lines of JSON; a line with a number gets that badge in the gutter."""
    rows = []
    for n, h in lines:
        g = (f'<span class="gb" style="background:{COLORS[n]}">{n}</span>' if n else "")
        rows.append(f'<div class="ln"><span class="g">{g}</span><span class="t">{h}</span></div>')
    return "".join(rows)


PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
html, body {{ overflow-x: hidden; }}
body {{ margin: 0; background: #f6f7f9; font-family: Inter, -apple-system, system-ui, sans-serif; color: #111827; width: {w}px; }}
.shot {{ position: relative; width: {w}px; height: {h}px; border-bottom: 1px solid #e5e7eb; }}
.shot img {{ width: {w}px; height: {h}px; display: block; }}
.ov {{ position: absolute; inset: 0; }}
.below {{ padding: 22px 36px 30px; }}
h2 {{ font-size: 21px; margin: 0 0 6px; }}
p.sub {{ margin: 0 0 18px; color: #4b5563; font-size: 15px; line-height: 1.45; }}
.cols {{ display: grid; grid-template-columns: {cols}; gap: 28px; }}
.cap {{ font: 600 14px/1.4 Inter, system-ui, sans-serif; color: #374151; margin: 0 0 6px 34px; }}
.ln {{ display: flex; font: 12.5px/1.75 ui-monospace, Menlo, monospace; white-space: pre-wrap; }}
.cols > div {{ min-width: 0; }}
.g {{ width: 34px; flex: none; position: relative; }}
.gb {{ position: absolute; left: 2px; top: 1px; width: 20px; height: 20px; border-radius: 50%; color: #fff;
       font: 700 12px/20px Inter, system-ui, sans-serif; text-align: center; }}
.hl {{ border: 2px solid; border-radius: 4px; padding: 0 3px; }}
</style></head><body>
<div class="shot"><img src="{img}">{overlay}</div>
<div class="below"><h2>{title}</h2><p class="sub">{sub}</p><div class="cols">{cols_html}</div></div>
</body></html>"""


def field(prop: str, value_html: str, n: int | None = None, tail: str = ", …},") -> tuple[int | None, str]:
    return n, f'  {{"ctdl_property": "{prop}", "value": {value_html}{tail}'


async def mb240(pg) -> str:
    """One exam page: eight languages, eight Language fields."""
    await open_record(pg, "MB-240")
    await pg.locator("span.item-v").first.click()
    await pg.wait_for_timeout(1500)
    fr = frame(pg)
    marks = [
        (1, await box(fr.locator("a.exam-card-title"))),
        (2, await box(fr.locator("p:has(> strong:text-is('Languages:'))"))),
        (2, await common_box(pg, "span.item-v")),
        (3, await box(pg.locator(".valbox", has_text="Ceased"), 2)),
    ]
    langs = await pg.locator("span.item-v").all_inner_texts()
    await pg.mouse.move(W - 1, H - 1)
    await pg.screenshot(path=str(TMP / "shot-mb240.png"))
    q = lambda s: json.dumps(s, ensure_ascii=False)  # noqa: E731
    lines = [(None, "[{"), (1, f'  "golden_record_id": {hl(1, q("MB-240"))},'), (None, '  "fields": [')]
    lines += [field("ceterms:identifier", hl(1, q("MB-240")), 1),
              (None, '  {"ctdl_property": "ceterms:name",'),
              (None, '   "value": "Microsoft Dynamics 365 Field Service Functional Consultant", …},'),
              field("ceterms:description", q("This exam measures your ability to…")),
              (None, '  {"ctdl_property": "ceterms:subjectWebpage",'),
              (None, '   "value": "https://learn.microsoft.com/…/exams/mb-240/", …},'),
              field("ceterms:lifeCycleStatusType", hl(3, q("Ceased")), 3)]
    lines += [field("ceterms:inLanguage", hl(2, q(lang)), 2 if i == 0 else None) for i, lang in enumerate(langs)]
    lines += [(None, "]}]")]
    loc = [(None, '<span style="color:#6b7280">// every field also says where on the page it came from:</span>'),
           (None, '{"ctdl_property": "ceterms:inLanguage",'),
           (None, ' "property": "Language",'),
           (None, ' "value": "Japanese",'),
           (None, ' "source_url": "https://learn.microsoft.com/…/exams/mb-240/",'),
           (None, ' "location": {"css_path": "article … > p:nth-of-type(1)",'),
           (None, '              "char_start": 38, "char_end": 46}}')]
    cols = (f'<div><div class="cap">Golden file for the MB-240 exam page (one record)</div>{code(lines)}</div>'
            f'<div><div class="cap">One Language field in full</div>{code(loc)}</div>')
    return PAGE.format(w=W, h=H, img="shot-mb240.png", overlay=overlay(marks), cols="1.25fr 1fr", cols_html=cols,
                       title="An exam in eight languages is eight Language fields",
                       sub="The Language rule splits the card's Languages line. Each language is reviewed on its own "
                           "(left) and written as its own <code>ceterms:inLanguage</code> field. Life Cycle Status "
                           "Type reads the page's Warning, \"This exam retired…\", above the card.")


async def office(pg) -> str:
    """One certification page, three exam cards, three records."""
    await open_record(pg, "MO-100")
    await pg.locator(".valbox", has_text="MO-100").first.click()
    await pg.wait_for_timeout(1200)
    zoom_out = pg.locator("button[aria-label*='oom out' i], button[title*='oom out' i]").first
    for _ in range(3):
        await zoom_out.click()
        await pg.wait_for_timeout(900)
    fr = frame(pg)
    titles = fr.locator("a.exam-card-title")
    marks = [(i + 1, await box(titles.nth(i))) for i in range(await titles.count())]
    marks.append((1, await box(pg.locator(".valbox", has_text="MO-100").first, 2)))
    await pg.mouse.move(W - 1, H - 1)
    await pg.screenshot(path=str(TMP / "shot-office.png"))
    records = json.loads((HERE.parent / "examples" /
                          "golden-mslearn-certification-office-specialist-associate-2019.json").read_text())
    q = lambda s: json.dumps(s, ensure_ascii=False)  # noqa: E731
    cols = []
    for i, r in enumerate(records, 1):
        f = {x["ctdl_property"]: x["value"] for x in r["fields"]}
        n_lang = sum(x["ctdl_property"] == "ceterms:inLanguage" for x in r["fields"])
        lines = [(i, f'{{"golden_record_id": {hl(i, q(r["golden_record_id"]))},'), (None, ' "fields": [')]
        lines += [(None, '  {"ctdl_property": "ceterms:name",'),
                  (None, f'   "value": {q(f["ceterms:name"])}, …}},'),
                  (None, '  {"ctdl_property": "ceterms:lifeCycleStatusType",'),
                  (None, f'   "value": {q(f["ceterms:lifeCycleStatusType"])}, …}},'),
                  (None, '  {"ctdl_property": "ceterms:subjectWebpage",'),
                  (None, f'   "value": "…/exams/{r["golden_record_id"].lower()}/", …}},'),
                  (None, f'  <span style="color:#6b7280">… External Identifier, Description,</span>'),
                  (None, f'  <span style="color:#6b7280">  {n_lang} Language fields</span>'),
                  (None, " ]},")]
        cols.append(f'<div><div class="cap">Record {i}</div>{code(lines)}</div>')
    return PAGE.format(w=W, h=H, img="shot-office.png", overlay=overlay(marks), cols="1fr 1fr 1fr",
                       cols_html="".join(cols),
                       title="One certification page, three exams, three records in one golden file",
                       sub="The Office Specialist Associate (Office 2019) page prints an exam card for each exam it "
                           "requires. Each card is a record, keyed by its exam code; the file is "
                           "<code>…/microsoft-office-specialist-associate-2019.json</code>.")


async def main():
    OUT.mkdir(exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2, timezone_id="America/Phoenix")
        pages = {"assessment-languages": await mb240(pg), "assessment-three-cards": await office(pg)}
        for name, doc in pages.items():
            src = TMP / f"{name}.html"
            src.write_text(doc)
            await pg.set_viewport_size({"width": W, "height": 400})
            await pg.goto(src.as_uri())
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
            print("wrote", OUT / f"{name}.png")
        await b.close()

asyncio.run(main())
