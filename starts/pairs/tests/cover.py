"""Render 1200 by 630 preview cards using the actual case and its counts."""

from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CSS = """
*{box-sizing:border-box}
body{margin:0;background:#092323;color:#f3faf6;font:20px/1.35 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",Arial,sans-serif}
main{width:1200px;height:630px;display:grid;grid-template-columns:625px 1fr;padding:49px 65px;gap:30px;align-items:center}
header,.rule,footer,article,ul{display:flex;align-items:center}
header{font-weight:710;font-size:31px;letter-spacing:-.023em;gap:15px}
header b{font-size:20px;letter-spacing:.02em;color:#a7c9c3;border-left:1px solid #51867c;padding-left:20px;margin-left:9px;font-weight:480}
header i{height:11px;display:block;width:11px;border-radius:3px;background:#d5fc72;box-shadow:15px 0 #ffac91,0 15px #92f0d6,15px 15px #4b7874;margin-right:12px;margin-bottom:15px}
h1{font-size:86px;font-weight:730;letter-spacing:-.031em;margin:56px 0 40px;line-height:1.06}
h1 em{color:#ffac91;font-style:normal}
:lang(zh) h1{line-height:1.15;font-size:82px}
.rule{font-size:31px;gap:20px;letter-spacing:-.01em}
.rule span{color:#d5fc72;font-weight:650}
footer{margin-top:48px;color:#b2d1cc;gap:16px;font-size:21px}
aside{padding:26px;border-radius:22px;background:#143334;border:1px solid #3d5b5b}
.tiles{display:grid;grid-template-columns:repeat(10,1fr);gap:5px}
.tiles i{display:grid;place-items:center;aspect-ratio:1;color:#082b28;font-style:normal;font-weight:750;border-radius:6px;font-size:20px;line-height:1}
.kept{background:#92f0d6}.gained{background:#d5fc72}.lost{background:#ffac91}.tiles .missed{background:#46615e;color:#fff}
ul{list-style:none;padding:20px 0 0;margin:0;display:grid;grid-template-columns:1fr 1fr;gap:10px 26px}
li{display:grid;grid-template-columns:22px 1fr auto;gap:9px;align-items:center;font-size:19px}
li b{width:22px;height:22px;border-radius:5px;display:grid;place-items:center;color:#092323;font-size:16px}
li b.missed{color:white}
strong{font:650 24px ui-monospace,"SFMono-Regular",Consolas,monospace}
"""


def build(pw):
    browser = pw.chromium.launch(channel="chrome")
    for zh in (False, True):
        page = browser.new_page(
            viewport={"width": 1200, "height": 630}, device_scale_factor=1
        )
        page.goto((ROOT / ("zh/index.html" if zh else "index.html")).as_uri())
        page.context.set_offline(True)
        assert page.locator(".tiles i").count() == 100
        title = page.locator("h1").inner_html()
        graph = page.locator(".matrix").inner_html()
        rule = "任务 · 种子 · 序号" if zh else "Task · seed · index"
        foot = (
            "拖入两份 LeRobot 评测报告，本地对比。"
            if zh
            else "Drop in two LeRobot reports. Compare locally."
        )
        lang = "zh-Hans" if zh else "en"
        # The published page pins its own stylesheet. Start a separate blank
        # document for the preview and never relax that policy on the tool.
        page.close()
        offline = browser.new_context(
            viewport={"width": 1200, "height": 630}, device_scale_factor=1, offline=True
        )
        page = offline.new_page()
        page.set_content(f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>{CSS}</style></head><body><main>
        <section><header><i></i>Trial Pairs <b>LIBERO-SPATIAL</b></header><h1>{title}</h1>
        <div class="rule"><span>73 → 82 / 100</span> {rule}</div><footer>{foot}</footer></section>
        <aside>{graph}</aside></main></body></html>""")
        page.evaluate("document.fonts.ready")
        assert page.locator("main").evaluate("e=>getComputedStyle(e).display") == "grid"
        assert page.locator("aside").bounding_box()["height"] > 480
        assert page.evaluate("document.documentElement.scrollHeight") == 630
        assert page.locator("h1").bounding_box()["height"] < 210
        page.screenshot(path=ROOT / ("cover-zh.png" if zh else "cover.png"))
        offline.close()
    browser.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        build(p)
