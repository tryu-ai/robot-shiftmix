"""Use only test-server URLs and real offline files. Nothing is submitted."""

import argparse
import csv
import io
import re
import struct
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://example.invalid/sideways/"
WIDTHS = [320, 375, 390, 540, 741, 900, 940, 1024, 1220, 1366]


def wait(p, expr):
    from time import monotonic

    deadline = monotonic() + 9
    while monotonic() <= deadline:
        if p.evaluate(expr):
            return
        p.wait_for_timeout(45)
    raise AssertionError((expr, p.locator("#loading").inner_text()))


def download(p, button):
    with p.expect_download(timeout=7000) as done:
        p.locator(button).click()
    d = done.value
    data = d.path().read_bytes()
    d.delete()
    return data


def controls(p):
    def t(s):
        return p.locator(s).inner_text()

    assert t("#a-count") == "87" and t("#b-count") == "0"
    assert p.locator("#changed button").all_inner_texts() == [
        "08",
        "11",
        "18",
        "34",
        "44",
        "46",
        "50",
        "71",
        "94",
        "96",
        "98",
    ]
    p.locator("#example").click()
    wait(p, "document.querySelector('#choose').value==='50'")
    assert t("#a-cov") == "94.68%" and t("#time").startswith("7.1 / 7.1")
    p.locator('[data-end="1"]').click()
    assert t("#a-cov") == "96.84%" and t("#time").startswith("7.2 / 7.2")
    assert t("#a-count") == "98" and t("#b-count") == "0"
    assert (
        p.locator("#lang")
        .get_attribute("href")
        .endswith("#v2=10,-10,10,10,50,95,72,1,1")
    )
    p.locator('[data-end="0"]').click()
    assert t("#a-cov") == "94.68%" and t("#a-count") == "87"
    p.locator('[data-end="2"]').click()
    assert t("#a-cov") == "96.84%" and t("#time").startswith("15.0 / 15.0")
    p.locator('[data-tape="0"]').click()
    wait(p, "document.querySelector('#choose').value==='0'")
    assert t("#stat-0") == "2" and t("#stat-1") == "98"
    assert p.locator(".strips button").count() == 100
    p.locator("#last").click()
    assert t("#a-cov") == "95.02%" and t("#b-cov") == "49.34%"
    p.locator("[data-tape='86']").click()
    wait(p, "document.querySelector('#choose').value==='86'")
    p.locator("#a-peak").click()
    assert t("#a-cov") == "94.83%" and t("#time").startswith("8.5 ")
    p.locator("#last").click()
    assert t("#a-cov") == "92.80%"
    p.locator("#cut").select_option("1")
    assert t("#a-count") == "100" and t("#b-count") == "0"
    p.locator("[data-pos='-10,10']").click()
    assert t("#b-count") == "89"
    p.locator("#keep").click()
    assert t("#a-count") == "89" and t("#stat-3") == "89"
    p.locator("#cut").select_option("3")
    assert t("#a-count") == "52"
    p.locator("#map").press("ArrowRight")
    assert "-8" in t("#b-xy").replace("−", "-")
    p.locator("#b").press("ArrowDown")
    assert "12" in t("#b-xy")
    p.locator("#reset").click()
    wait(p, "document.querySelector('#choose').value==='0'")
    assert t("#a-count") == "87"
    p.locator('[data-end="2"]').click()
    p.locator("[data-tape='65']").click()
    wait(p, "document.querySelector('#choose').value==='65'")
    p.locator("#touch").click()
    assert t("#time").startswith("3.0 ")
    p.locator("#a-peak").click()
    assert t("#a-cov") == "94.55%"
    p.locator("[data-tape='1']").click()
    wait(p, "document.querySelector('#choose').value==='1'")
    p.locator("#rate").click()
    assert "4" in t("#rate")
    p.locator("#begin").click()
    p.locator("#play").click()
    wait(p, "Number(document.querySelector('#seek').value)>0")
    p.locator("#play").click()
    p.locator("#last").click()
    assert t("#a-cov") == "95.06%" and t("#b-cov") == "50.74%"
    p.locator("#trail").uncheck()
    href = p.locator("#lang").get_attribute("href")
    assert href.endswith("#v2=10,-10,10,10,1,95,150,0,2")
    p.locator("#choose").select_option("0")
    wait(p, "document.querySelector('#pane-a .number').textContent==='#00'")
    p.locator("#trail").check()
    p.locator("#map").scroll_into_view_if_needed()
    box = p.locator("#map").bounding_box()
    p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    assert t("#b-count") == "100"
    p.locator("#b").scroll_into_view_if_needed()
    box = p.locator("#b").bounding_box()
    x = box["x"] + box["width"] * 0.5
    y = box["y"] + box["height"] * 0.5
    p.mouse.move(x, y)
    p.mouse.down()
    p.mouse.move(x + box["width"] * 0.25, y - box["height"] * 0.22, steps=4)
    p.mouse.up()
    assert t("#b-xy") == "+30, −30"
    p.locator("#reset").click()
    wait(p, "document.querySelector('#b-xy').textContent==='+10, +10'")
    assert p.locator("#share").is_enabled()


def files(p):
    short = list(csv.DictReader(io.StringIO(download(p, "#csv").decode())))
    assert len(short) == 100 and all(x["ending"] == "as_recorded" for x in short)
    assert sum(int(x["passed_a"]) for x in short) == 87
    assert sum(int(x["a_plus_one"]) for x in short) == 98
    assert sum(int(x["a_to_150"]) for x in short) == 98
    assert all(x["passed_a"] == x["a_stop"] for x in short)
    assert short[50]["recorded_steps"] == "71" and short[50]["frame_url"].endswith(
        "#v2=10,-10,10,10,50,95,150,1,0"
    )
    for mode, sums in enumerate(
        ((17485, 8393, 3241), (17619, 8756, 3864), (17660, 8857, 4124))
    ):
        p.locator(f'[data-end="{mode}"]').click()
        out = list(csv.DictReader(io.StringIO(download(p, "#data").decode())))
        assert (
            tuple(sum(int(row["above_" + str(t)]) for row in out) for t in (80, 90, 95))
            == sums
        )
    csv1 = list(csv.DictReader(io.StringIO(download(p, "#csv").decode())))
    assert len(csv1) == 100 and all(r["passed_b"] == "0" for r in csv1)
    assert [i for i, r in enumerate(csv1) if r["passed_a"] == "0"] == [65, 86]
    assert csv1[65]["frame_url"].endswith("#v2=10,-10,10,10,65,95,150,1,2")
    csv2 = list(csv.DictReader(io.StringIO(download(p, "#data").decode())))
    with (ROOT / "study/summary.csv").open() as f:
        expected = list(csv.DictReader(f))
    assert len(csv2) == len(expected) == 961
    for u, v in zip(csv2, expected, strict=True):
        assert (u["dx"], u["dy"]) == (v["x"], v["y"])
        for k in ["above_80", "above_90", "above_95"]:
            assert u[k] == v[k]
    png = download(p, "#save")
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", png[16:24]) == (
        1560,
        1180,
    )
    return len(png)


def fitting(p):
    p.evaluate("window.scrollTo(0,0)")
    for w in WIDTHS:
        p.set_viewport_size({"width": w, "height": 880})
        result = p.evaluate("""()=> {
        const overflow=[...document.querySelectorAll('.shell button,.current,.dial,.legend, .headlinks,.take-pick,.transport, .where,.rowlead,.strips button')]
           .filter(n=>n.scrollWidth>n.clientWidth+1&&n.clientWidth)
           .map(n=>[n.nodeName,n.id||n.className,n.scrollWidth-n.clientWidth]);
        const doc=document.documentElement;
        return {overflow,width:doc.scrollWidth}}
        """)
        assert result["width"] <= w and not result["overflow"], (w, result)


def example(b, lang, both=True):
    p = b.new_page(viewport={"width": 1150, "height": 920})
    p.set_default_timeout(8000)
    errors = []
    net = []
    p.on("pageerror", lambda t: errors.append(str(t)[:140]))
    p.on(
        "request",
        lambda r: (
            net.append(r.url[:136])
            if not r.url.startswith(("file:", "data:", "blob:"))
            else None
        ),
    )
    p.goto((ROOT / lang / "index.html").as_uri())
    wait(p, "document.querySelector('#desk').getAttribute('aria-busy')==='false'")
    controls(p)
    length = files(p) if both else 0
    fitting(p)
    p.locator("#lang").click()
    wait(p, "document.querySelector('#a-count').textContent==='98'")
    assert p.locator("#time").inner_text().startswith("5.0 ")
    assert not errors and not net, (errors, net)
    p.close()
    print("offline", lang or "en", len(WIDTHS), length, flush=True)


def served(b, complete):
    p = b.new_page(viewport={"width": 375, "height": 900}, has_touch=True)
    p.set_default_timeout(8000)
    errors = []
    tracks = []

    def resolve(route):
        u = route.request.url
        if not u.startswith(BASE):
            errors.append(u[:120])
            route.abort()
            return
        path = u[len(BASE) :].split("#")[0]
        if path in ("index.html", "zh/index.html"):
            route.fulfill(path=ROOT / path, content_type="text/html; charset=utf-8")
        elif re.fullmatch(r"takes/\d\d\.bin", path):
            tracks.append(path)
            route.fulfill(path=ROOT / path, content_type="application/octet-stream")
        else:
            errors.append(path)
            route.abort()

    p.route("**/*", resolve)
    p.on("pageerror", lambda t: errors.append(str(t)[:140]))
    p.goto(BASE + "zh/index.html#v1=0,0,-10,10,65,95,150,1")
    wait(p, "document.querySelector('#b-count').textContent==='52'")
    assert p.locator("#a-count").inner_text() == "100"
    assert not tracks
    p.locator("#reset").tap()
    wait(p, "document.querySelector('#b-count').textContent==='0'")
    p.locator("#choose").select_option("42")
    wait(p, "document.querySelector('#pane-a .number').textContent==='#42'")
    assert tracks == ["takes/42.bin"]
    p.locator("[data-pos='0,0']").tap()
    assert p.locator("#b-count").inner_text() == "100"
    p.locator("#b").tap()
    assert p.locator("#seek").input_value() == "0"
    if complete:
        # Every browser-side cell, including quantized poses, is checked below.
        output = p.evaluate("""async()=> {
         let count=0,home=0;
         const levels=scoreBook.all[2]; const passes=[0,0,0];
         for(let k=0;k<100;k++){
           const d=await getTrack(k);
           if(d.id!==k)throw Error("id");
           for(let m=0;m<3;m++){
             const s=windowed(d,m,scoreBook);
             for(let i=0;i<961;i++){
               const p=pose(s,i,s.peak[i]),end=pose(s,i,150);
               if(p.step>s.n[i]||end.step!==s.n[i] || s.start[i]>s.n[i])throw Error("prefix");
               if(s.n[i]!==Math.min(d.n[i],m===2?150:scoreBook.lengths[k]+m))throw Error("length");
               const L=scoreBook.all[m][k*961+i];
               for (let c=1;c<=3;c++){
                 const margin=p.coverage-threshold[c]/100;
                 if((L>=c && margin<-.00001)||(L<c && margin>.00001))throw Error("level");
               }
               passes[m]+=Number(L===3);
             }
           }
           for(let i=0;i<961;i++){
             const q=pose(d,i,0),end=pose(d,i,150),next=pose(d,i,d.peak[i]);
             if(q.x!==185+dx(i)||q.y!==327+dy(i)||q.px!==327||q.py!==185)throw Error("begin");
             if(end.step!==d.n[i]||next.coverage+1.e-10<end.coverage)throw Error("end");
             if((levels[k*961+i]>=3)&&next.coverage<.94999)throw Error("pass");
             if((levels[k*961+i]<3)&&next.coverage>.95001)throw Error("miss");
             if(i===480&&levels[k*961+i]===3)home++;
             count++;
           }
         }
         return [count,home,tapeMemo.size,...passes];
        }""")
        assert output == [96100, 100, 5, 3241, 3864, 4124] and len(set(tracks)) == 95, (
            output
        )
    assert not errors, errors
    print("served", len(set(tracks)), flush=True)
    p.close()


def run(name, complete):
    with sync_playwright() as pw:
        b = (
            pw.chromium.launch(channel="chrome", headless=True)
            if name == "chrome"
            else getattr(pw, name).launch(headless=True)
        )
        try:
            print(name, b.version, flush=True)
            for lang in ["", "zh"]:
                example(b, lang)
            served(b, complete)
        finally:
            b.close()


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("assertions are required")
    ap = argparse.ArgumentParser()
    ap.add_argument("browser", nargs="*", default=["chromium", "firefox", "webkit"])
    ap.add_argument(
        "--all",
        action="store_true",
        help="open every recording in every requested browser",
    )
    a = ap.parse_args()
    for name in a.browser:
        run(name, a.all)
