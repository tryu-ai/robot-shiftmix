"""Render two 1200 x 630 link previews from the comparison data."""

import sys
from html import escape
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from build import SIMPLE, items


def preview(zh):
    def L(en, cn):
        return escape(cn if zh else en)

    data = items()
    keyed = {(d["agent"], d["course"]): d["records"] for d in data}
    names = sorted({x["course"] for x in data}, key=lambda c: (c[-2:], c))
    common = [c for c in names if all(len(keyed.get((a, c), ())) == 3 for a in SIMPLE)]
    assert len(common) == 11
    rows = ""
    for a in list(SIMPLE)[:2]:
        blocks = ""
        tally = 0
        for i, c in enumerate(common):
            m = keyed[(a, c)]
            wins = sum(row["mark"] == "P" for row in m)
            tally += wins == 3
            dots = "".join(
                '<i class="P">✓</i>' if row["mark"] == "P" else '<i class="F">×</i>'
                for row in m
            )
            tone = "met" if wins == 3 else "mixed" if wins else "out"
            blocks += f'<div class="tile {tone}">{dots}</div>'
        assert sum(any(r["mark"] == "P" for r in keyed[(a, c)]) for c in common) == 8
        rows += f'<div class="row"><div class="who">{escape(SIMPLE[a])}<div><b>{tally}</b> / 11</div></div>{blocks}</div>'
    return f"""<!doctype html><html lang="{"zh" if zh else "en"}">
    <meta charset="utf-8">
    <style>
    *{{box-sizing:border-box}}body{{margin:0;padding:42px 62px;background:#f6f6f0;color:#132e36;
    font:600 24px/1.23 -apple-system,BlinkMacSystemFont,Arial,'PingFang SC',sans-serif}}
    header,.row,footer,span{{display:flex;align-items:center}}header,footer{{justify-content:space-between}}
    .label{{color:#006e61;gap:11px}}.logo{{font:bold 20px/1 Arial;background:#13363c;padding:9px 11px;
    border-radius:12px;color:#e4fa86;letter-spacing:2px}}small{{font-size:20px;color:#50666d}}
    h1{{font-size:{64 if zh else 60}px;letter-spacing:-2.5px;line-height:1.23;margin:24px 0 25px}}
    em{{margin-left:{"0" if zh else "12px"};font-family:{"inherit" if zh else "Georgia"};font-style:{"normal" if zh else "italic"};color:#006e61;font-weight:{700 if zh else 500}}}
    main{{border:1px solid #cddcd7;background:#fff;padding:24px 32px;border-radius:22px}}
    .row{{gap:10px;justify-content:space-between}}.row+.row{{margin-top:19px}}
    .who{{width:204px}}.who div{{font-size:28px;color:#50666d;font-weight:500}}b{{font-size:55px;color:#132e36;letter-spacing:-2px}}
    .tile{{display:flex;align-items:center;justify-content:center;flex-direction:column;
    gap:5px;border-radius:12px;border:1.6px solid #d9e1db;background:#f7f8f5;flex:1;height:120px}}
    .met{{background:#e3f5ed;border-color:#58a99b}}.mixed{{background:#fff1e6;border:3px solid #b85536}}
    i{{display:grid;place-items:center;width:26px;height:26px;font:bold 22px/1 Arial;border-radius:6px}}
    .P{{background:#006e61;color:white}}.F{{background:#fee1d4;color:#9c3e28}}footer{{font-size:21px;margin-top:20px}}
    </style>
    <header><span class="label"><span class="logo">III</span> ShiftMix　/　{L("Three Tries", "三次都过吗")}</span>
    <small>{L("Real robot trials", "真机试验")}　·　RoboBuilder</small></header>
    <h1>{L("Both cleared 8 of 11.", "同样过了 8 关，")} <em>{L("All three tries?", "三次都过呢？")}</em></h1>
    <main>{rows}</main>
    <footer><span>{L("Three wins required　·　Two results change", "三次全过才算　·　两关改变判定")}</span>
    <small>{L("11 shared courses", "11 个共同关卡")}　/　{L("Nehme et al. · CC BY 4.0", "Nehme 等 · CC BY 4.0")}</small></footer>
    </html>"""


if __name__ == "__main__":
    with sync_playwright() as w:
        b = w.chromium.launch(channel="chrome")
        p = b.new_page(viewport={"width": 1200, "height": 630}, offline=True)
        for zh in [False, True]:
            p.set_content(preview(zh))
            p.evaluate("document.fonts.ready")
            assert p.evaluate(
                "document.querySelector('footer').getBoundingClientRect().bottom < 615 && document.body.scrollWidth<=1200"
            )
            p.screenshot(path=str(BASE / ("cover-zh.png" if zh else "cover.png")))
        b.close()
