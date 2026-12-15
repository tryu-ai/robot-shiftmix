"""Render a link preview with actual channel differences from the first case."""

import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
CSS = """
*{box-sizing:border-box}body {background:#092323;color:#f1f9f2;margin:0;font:20px -apple-system, BlinkMacSystemFont,"Segoe UI","PingFang SC",Arial,sans-serif}
main {width:1200px;height:630px;padding:48px 60px 45px;display:grid;grid-template-columns:1fr 453px;gap:34px;align-items:center;}
header,.small,footer,.stats,.brand{display:flex;align-items:center;}
header{gap:19px; margin-bottom:54px;}
.brand{color:white;font-size:29px;font-weight:720;letter-spacing:-.045em}
.brand svg {width:45px;margin-right:12px;--lime:#d5fc72;}
.brand span,em{font-style:normal;color:#d5fc72}
aside{align-self:center;border:1px solid #466563;background:#102f2e;padding:21px 20px 17px;border-radius:20px}
.small,footer{color:#d2e9e5;font-size:19px;justify-content:space-between;}
header small{font-size:19px;padding-left:18px;border-left:1px solid #75928d;color:#b2ceca;}
h1{font-size:77px;font-weight:720;letter-spacing:-.052em;line-height:1.04;margin:0 0 40px}
:lang(zh) h1 {font-size:83px;letter-spacing:-.04em;line-height:1.13;}
.stats{gap:42px;margin-bottom:57px;}
.stats div+div{border-left:1px solid #45615d;padding-left:42px}
.stats span{display:block;color:#bad2cc;font-size:20px;}
strong{font-weight:640;font-size:46px;letter-spacing:-.04em;line-height:1.2}
code{font:19px "SFMono-Regular",Consolas,"Liberation Mono",monospace;}
.canvas{margin:15px 0;position:relative;height:410px;overflow:hidden;outline:1px solid #36534f}
img{display:block;width:100%;height:100%;image-rendering:pixelated;}
.canvas::after{content:"";inset:0;position:absolute;background-image:linear-gradient(90deg,#8aece318 1px,transparent 1px),linear-gradient(#8aece318 1px,transparent 1px);background-size:12.5% 12.5%;}
.tag {color:#97f5d2;font-size:18px;letter-spacing:.02em}
footer code{color:#d5fc72;}
"""


def preview(browser, zh):
    p = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    p.goto((BASE / ("zh" if zh else "") / "index.html").as_uri())
    assert p.locator("#meter").text_content() == "7,590 / 65,536"
    url = p.locator("#map").evaluate("e=>e.toDataURL()")
    brand = p.locator(".brand").inner_html()
    data = p.locator("#keyfacts").evaluate(
        "e=>[...e.children].map(d=>[...d.children].map(t=>t.innerText))"
    )
    assert len(data) == 2
    title = p.locator("h1").inner_html()
    stats = "".join(f"<div><span>{k}</span><strong>{v}</strong></div>" for k, v in data)
    tag = "LIBERO-PRO　/　Spatial Swap 01　/　" + ("种子 4" if zh else "Seed 4")
    caption = "主相机差异" if zh else "Main camera difference"
    desc = "有差异的像素" if zh else "Changed pixels"
    lang = "zh-Hans" if zh else "en"
    frame = f"""<!doctype html><html lang="{lang}"><meta charset="utf-8"><style>{CSS}</style>
    <main><section>
    <header><div class="brand">{brand}</div><small>ShiftMix</small></header>
    <h1>{title}</h1><div class="stats">{stats}</div><code class="tag">{tag}</code>
    </section>
    <aside><div class="small">{caption}<code>256 × 256</code></div>
    <div class="canvas"><img src="{url}" alt=""></div>
    <footer><span>{desc}</span><code>7,590 / 65,536</code></footer></aside>
    </main></html>"""
    p.set_content(frame)
    p.evaluate("document.fonts.ready")
    assert p.evaluate(
        "document.body.scrollHeight===630 && document.body.scrollWidth===1200 && document.images[0].naturalWidth===256"
    )
    p.screenshot(path=BASE / ("cover-zh.png" if zh else "cover.png"))
    p.close()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--channel")
    a = cli.parse_args()
    with sync_playwright() as w:
        browser = w.chromium.launch(channel=a.channel)
        for zh in (False, True):
            preview(browser, zh)
        browser.close()


if __name__ == "__main__":
    main()
