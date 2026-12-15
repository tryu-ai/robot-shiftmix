"""Render the original fixture at the same time in both runs. Chrome + Playwright."""

from base64 import b64encode
from pathlib import Path
from zipfile import ZipFile
import json
import time
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
STYLE = """
*{box-sizing:border-box} body{margin:0;font:23px/1.35 -apple-system,system-ui,'PingFang SC',sans-serif;color:#f6f9f3;background:#092528}
main{width:1200px;height:630px;padding:39px 59px}
header,article,section,footer,header div,.caption{display:flex;align-items:center;justify-content:space-between}
header{height:37px;font-weight:680}header div{gap:15px} i{height:27px;width:26px;display:block;background:linear-gradient(90deg,#d8fb79 42%,transparent 42% 54%,#8febc8 54%);transform:skew(-12deg);border-radius:3px}
header small,footer{font-size:18px;color:#bdd3cc}
h1{font-size:54px;letter-spacing:-1.9px;line-height:1.12;margin:22px 0 24px;white-space:nowrap}
:lang(zh) h1{font-size:52px;letter-spacing:-.6px}
article{background:#18373c;flex-direction:column;width:530px;border:1px solid #496267;border-radius:17px;overflow:hidden}
.caption{height:49px;width:100%;padding:0 20px;font-size:21px}
.caption b{color:#a0f5d6}article+article .caption b{color:#ffaa83}
.caption span{font-size:18px;font-weight:570;color:#d1dedb}
video{width:528px;height:303px;object-fit:cover;background:#192f3e;border-top:1px solid #34585d}
footer{margin-top:23px;font-weight:520}
footer b{font-size:21px;color:#d8fb79}
small{font-size:18px;font-weight:570}
"""


def card(z, zh):
    def localize(c, e):
        return c if zh else e

    trace = json.loads(z.read("trace.json"))
    title = localize(
        "两轮都过了两关，丢了哪一关？", "Same score. Which win disappeared?"
    )
    parts = []
    for m in [trace[0], trace[4]]:
        k = m["side"]
        src = b64encode(z.read(k + "/videos/puck_0/eval_episode_0.mp4")).decode()
        label = localize("成功", "Pass") if m["success"] else localize("失败", "Miss")
        parts.append(f"""<article><div class="caption"><b>{k}　{label}</b>
    <span>{localize("末帧误差", "Final error")}　{m["end_mm"]:.1f} mm</span></div>
    <video playsinline muted preload="auto" src="data:video/mp4;base64,{src}"></video></article>""")
    return f"""<!doctype html><html lang="{"zh" if zh else "en"}"><style>{STYLE}</style>
    <main><header><div><i></i>Trial Pairs　/　Replay</div><small>{localize("原创仿真　·　A、B 各 2 / 4", "Scripted simulation　·　A and B each passed 2 / 4")}</small></header>
    <h1>{title}</h1><section>{"".join(parts)}</section><footer>
    <span>{localize("同一任务、种子和试次　·　回看第 1.6 秒", "Same task, seed and episode　·　1.60 s")}</span>
    <b>{localize("打开 LeRobot 文件夹，离线对照 ↗", "Replay LeRobot folders offline ↗")}</b></footer></main></html>"""


def until(page, test):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if page.evaluate(test):
            return
        page.wait_for_timeout(50)
    raise AssertionError(test)


if __name__ == "__main__":
    with ZipFile(BASE / "demo/runs.zip") as z, sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        page = b.new_page(viewport={"width": 1200, "height": 630}, offline=True)
        for zh in [False, True]:
            page.set_content(card(z, zh))
            until(
                page,
                "[...document.querySelectorAll('video')].every(v=>v.readyState>=2)",
            )
            page.evaluate(
                "document.querySelectorAll('video').forEach(v=>v.currentTime=1.6)"
            )
            until(
                page,
                "[...document.querySelectorAll('video')].every(v=>v.readyState>=2&&v.currentTime>1.59&&!v.seeking)",
            )
            page.evaluate(
                "new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))"
            )
            assert page.evaluate(
                "document.querySelector('footer').getBoundingClientRect().bottom<616 && document.body.scrollWidth===1200"
            )
            page.screenshot(path=str(BASE / ("cover-zh.png" if zh else "cover.png")))
        b.close()
