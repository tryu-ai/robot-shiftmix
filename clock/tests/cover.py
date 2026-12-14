# SPDX-License-Identifier: Apache-2.0
"""Render the actual controls and scores as an offline link preview."""

from pathlib import Path
import os
from playwright.sync_api import sync_playwright

D = Path(__file__).resolve().parents[1]
RENDER = """zh=>{
 const get=s=>document.querySelector(s);
 function el(tag,txt="",cls=""){
  const e=document.createElement(tag);e.textContent=txt;e.className=cls;return e;
 }
 const head=el("header");
 head.append(get(".logo"),el("b",zh?"机械臂装配   /   公开真机记录":"ROBOT ASSEMBLY   /   RELEASED TRIALS"));
 const title=el("h1",zh?"最终都是 5 / 5，限时 10 分钟呢？":"Both went 5 for 5. Within 10 minutes?");
 const key=el("div","","key");
 for(const [i,id] of ["left","right"].entries()){
    const name=get("#"+id).selectedOptions[0].textContent;
    key.append(el("span","AB"[i],i?"who other":"who"),el("b",name));
 }
 const paper=el("p",zh?"按最终成功且该事件在时限内计数。记录无法证明动作何时完成。":"Counts require final success and a timely event. Physical completion time is unknown.");
 const foot=el("footer");
 foot.append(el("b","Agent as Policy  ·  Jia et al.  ·  CC BY 4.0"),el("span","tryu-ai.github.io/robot-shiftmix/clock/"+(zh?"zh/":"")));
 document.body.replaceChildren(head,title,key,get("#cards"),paper,foot);
}"""

STYLE = """
body{display:grid;grid-template-rows:55px 99px 61px 249px 65px 45px;padding:23px 51px 33px;background:var(--dark);color:#f6f9f3;height:630px}
header,.key,footer,.logo{display:flex;align-items:center}
header,footer{justify-content:space-between}
header b{font-size:19px;letter-spacing:.075em;color:var(--green)}
.logo{font-size:26px;color:inherit}
h1{display:flex;align-items:center;font-size:59px;line-height:1.1;letter-spacing:-.045em;margin:0}
h1:lang(zh-Hans){font-size:62px;letter-spacing:-.032em}
.key{gap:12px;font-size:24px;padding-bottom:14px}
.key b{margin-right:33px}
.who{width:29px;height:29px;font-size:18px}
.key .who{background:#8bdfbf;color:#0c322b}
.key .other{background:#ffab83;color:#4c2215}
#cards{gap:18px;margin:0}
.metric{padding:19px 23px}
.metricHead h2{font-size:24px}
.metricHead .number{font-size:15px}
.tally strong{font-size:31px}
.fraction{margin:14px 0}
.gap{font-size:20px;padding-top:8px}
p{font-size:21px;font-weight:550;color:#e6f2e9;align-self:center}
footer{margin:0;width:100%;padding:15px 0 0;border-color:#50726b;color:#d9e9dd;font-size:18px}
footer span{color:var(--green);font:600 19px var(--mono)}
"""


def main():
    with sync_playwright() as w:
        channel = os.environ.get("CLOCK_CHROMIUM_CHANNEL", "chrome")
        b = w.chromium.launch(**({"channel": channel} if channel else {}))
        for zh in (False, True):
            p = b.new_page(offline=True, viewport=dict(width=1200, height=630))
            p.goto((D / ("zh" if zh else "") / "index.html").as_uri())
            assert p.locator(".tally strong").all_text_contents() == [
                "5 / 5",
                "4 / 5",
                "4 / 5",
                "4 / 5",
                "3 / 5",
                "4 / 5",
            ]
            p.evaluate(RENDER, zh)
            p.add_style_tag(content=STYLE)
            assert p.evaluate(
                "document.body.scrollHeight===630 && document.body.scrollWidth===1200"
            )
            assert p.evaluate(
                "Array.from(document.querySelectorAll('h1,.metric,footer')).every(n=>n.scrollHeight<=n.clientHeight+1)"
            )
            p.screenshot(path=D / ("cover-zh.png" if zh else "cover.png"))
            p.close()
        b.close()


if __name__ == "__main__":
    main()
