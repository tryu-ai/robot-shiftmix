"""Exercise local pages or deployed HTTPS pages with Playwright."""

from pathlib import Path
from time import monotonic, sleep
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlsplit, urljoin
import argparse
import csv
import io
import json

BASE = Path(__file__).resolve().parents[1]
STUDY = BASE / "study"
COUNTS = json.loads((STUDY / "facts.json").read_text(encoding="utf-8"))
SOURCES = json.loads((STUDY / "sources.json").read_text(encoding="utf-8"))


def payload(x, name="e.json"):
    return {
        "name": name,
        "mimeType": "application/json",
        "buffer": x if isinstance(x, bytes) else json.dumps(x).encode(),
    }


def take(page, button):
    # Pace explicit clicks. Chromium can suppress the 11th download in a burst.
    mark = getattr(page, "_trial_download", 0.0)
    pause = 0.2 - (monotonic() - mark)
    if pause > 0:
        sleep(pause)
    page._trial_download = monotonic()
    with page.expect_download(timeout=8000) as capture:
        page.locator(button).click()
    down = capture.value
    assert not down.failure()
    return down.path().read_text(encoding="utf-8")


def csv_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def report(rows):
    return {
        "per_task": [
            {
                "task_group": "private_copy",
                "task_id": 7,
                "metrics": {
                    "per_episode": [
                        {"seed": s, "episode_ix": j, "success": ok} for s, j, ok in rows
                    ]
                },
            }
        ]
    }


def old(successes):
    return {
        "per_task": [
            {
                "task_group": "private_copy",
                "task_id": 7,
                "metrics": {"successes": successes},
            }
        ]
    }


def wait(page):
    page.locator("#result").wait_for(state="visible")
    assert page.locator("#status").inner_text()


def compare(page, a, b):
    page.locator("#clear").click()
    page.locator("#left").set_input_files(payload(a, "private_file.json"))
    page.locator("#right").set_input_files(payload(b, "copy.json"))
    wait(page)


def check_size(page):
    w, s = page.evaluate("[innerWidth,document.documentElement.scrollWidth]")
    assert s <= w + 1, (w, s)


def local_features(page, zh):
    q = page.locator
    assert q("#graph .tiles .gained").count() == 22
    assert q("#graph .tiles .lost").count() == 13
    assert q("#sourceA").get_attribute("href") == SOURCES["files"]["86"]["source"]
    assert len(q("#case-table tbody tr").all()) == 10
    for k in ("tie", "old", "nine"):
        q(f"[data-case={k}]").click()
        page.wait_for_selector(f'[data-case={k}][aria-current="true"]')
        if k == "old":
            assert q(".interval").count() == 6
            assert "3" in q("h1").inner_text() and "15" in q("h1").inner_text()
        elif k == "tie":
            assert q("#graph .tiles .lost").count() == 10
            assert q("#graph .tiles .kept").count() == 72
            assert "100" in q("#condition").inner_text()
        check_size(page)
    q("#rows").click()
    assert q("#case-table").is_visible()
    q("#details").click()
    assert not q("#case-table").is_visible()
    assert "5,385" in q("#seed-pixels").inner_text()
    assert "6,862" in q("#row-pixels").inner_text()
    assert q("#repeat-pairs").inner_text() == "0 / 100"
    assert q("#seed-pairs").inner_text() == "100 / 100"
    assert "2,006" in q("#reading").inner_text()
    q("#exact").click()
    assert (
        "9,087" in q("#seed-pixels").inner_text()
        and "7,617" in q("#row-pixels").inner_text()
    )
    q("#one").click()
    q("#demo").click()
    wait(page)
    assert q("#outcome li strong").all_text_contents() == ["2", "2", "3", "1"]
    assert q("#task-table tbody tr").count() == 3
    q("#inspect summary").click()
    assert q("#lost tbody tr").count() == 3
    assert q("#lost").is_visible()
    q("#swap").click()
    assert q("#outcome li strong").all_text_contents() == ["2", "3", "2", "1"]
    q("#by").select_option("state")
    got = csv_rows(take(page, "#export"))
    assert len(got) == 8 and all(r["A_episode"] == r["B_episode"] for r in got)
    assert all(r["A_state_id"] == r["B_state_id"] and r["key"] == "state" for r in got)
    demo = json.loads(take(page, "#brief"))
    assert demo["synthetic"] and demo["total"]["lost"] == 2
    check_size(page)
    a = report([(8, 0, True), (8, 1, False), (None, 2, True), (7, 4, False)])
    b = report([(8, 0, False), (8, 1, True), (9, 2, True), (6, 4, False)])
    q("#left").set_input_files(payload(a))
    expect(q("#fileA")).to_contain_text("e.json")
    assert q("#result").is_hidden()  # never compare one demo file and a new real input
    compare(page, a, b)
    assert q("#outcome li strong").all_text_contents() == ["0", "1", "1", "0"]
    assert q("#unresolved tbody tr").count() == 2
    brief = take(page, "#brief")
    assert "private" not in brief and "name" not in brief
    assert json.loads(brief)["total"]["paired"] == 2
    q("#by").select_option("seed")
    assert q("#outcome li").count() == 0 and q("#inspect").is_hidden()
    summary = json.loads(take(page, "#brief"))
    assert summary["total"]["lost"] is None and summary["total"]["duplicateA"] == 2
    q("#by").select_option("slot")
    assert len(csv_rows(take(page, "#export"))) == 4
    summary = json.loads(take(page, "#brief"))
    assert summary["total"]["conflicts"] == 1 and summary["total"]["paired"] == 4
    q("#by").select_option("state")
    assert q("#outcome li").count() == 0
    compare(page, old([True, True, False]), old([True, False, False]))
    brief = json.loads(take(page, "#brief"))
    assert (brief["bounds"]["minLost"], brief["bounds"]["maxLost"]) == (1, 2)
    assert q("#outcome li").count() == 0
    assert q("#inspect").is_hidden()
    assert len(csv_rows(take(page, "#export"))) == 6
    compare(page, a, b)
    for v in (b'{"per_task":', b"\x81\x82", b'{"a":1,"a":2}', report([(0, 0, 1)])):
        q("#right").set_input_files(payload(v))
        page.wait_for_selector("#status.warn")
        assert q("#result").is_hidden()
        assert not q("#task-table").inner_text()
        assert q("#swap").is_disabled()
        q("#right").set_input_files(payload(b))
        wait(page)
    q("#clear").click()
    assert q("#result").is_hidden() and not q("#status").inner_text()
    q(".help summary").first.click()
    assert (
        json.loads(take(page, "#before"))["per_task"][0]["metrics"]["per_episode"][0][
            "seed"
        ]
        == 100
    )
    assert (
        json.loads(take(page, "#after"))["per_task"][0]["metrics"]["per_episode"][0][
            "seed"
        ]
        == 103
    )
    check_size(page)
    # Changing files quickly or clearing them must invalidate an outstanding read.
    page.evaluate("""()=>{window.hold=[];window.orig=File.prototype.arrayBuffer;
      File.prototype.arrayBuffer=function(){const a=this;return new Promise(r=>window.hold.push(()=>window.orig.call(a).then(r)))};}""")
    q("#left").set_input_files(payload(a))
    q("#right").set_input_files(payload(b))
    q("#clear").click()
    page.evaluate(
        """async()=>{File.prototype.arrayBuffer=window.orig;await Promise.all(window.hold.map(f=>f()))}"""
    )
    assert q("#result").is_hidden() and not q("#status").inner_text()
    page.evaluate(
        """([a,b])=>{let dataTransfer=new DataTransfer();
       for(let d of [a,b])dataTransfer.items.add(new File([JSON.stringify(d)],'trial.json',{type:'application/json'}));
       const drop=new Event('drop',{bubbles:true,cancelable:true});
       Object.defineProperty(drop,'dataTransfer',{value:dataTransfer});
       document.querySelector('label.drop').dispatchEvent(drop);}""",
        [a, b],
    )
    wait(page)
    assert q("#outcome li strong").all_text_contents() == ["0", "1", "1", "0"]
    q("#clear").click()
    assert q("#by").input_value() == "both"
    assert page.locator("html").get_attribute("lang") == ("zh-Hans" if zh else "en")


def private_examples(page, folder):
    # Optional local checks against public source files. No network.
    assert urlsplit(page.url).scheme == "file"
    page.locator("#clear").click()
    for name, (a, b) in SOURCES["cases"].items():
        for id_, field in ((a, "left"), (b, "right")):
            page.locator("#" + field).set_input_files(
                folder / (SOURCES["files"][str(id_)]["blob"] + ".json")
            )
            expect(
                page.locator("#fileA" if field == "left" else "#fileB")
            ).to_contain_text(".json")
        wait(page)
        for rule in ("both", "slot", "seed", "state"):
            page.locator("#by").select_option(rule)
            brief = json.loads(take(page, "#brief"))
            exp = COUNTS[name][rule]
            if isinstance(exp, str):
                exp = COUNTS[name][exp]
            assert brief["total"] == exp["total"] and brief["bounds"] == exp["bounds"]
        page.locator("#clear").click()
    with (STUDY / "sample.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            page.locator("#left").set_input_files(folder / (row["git_blob"] + ".json"))
            expect(page.locator("#fileA")).to_contain_text(row["git_blob"])
    assert "warn" not in page.locator("#status").get_attribute("class")


def journey(browser, url, zh, width, folder=None, slow=False):
    context = browser.new_context(
        viewport={"width": width, "height": 840}, accept_downloads=True
    )
    page = context.new_page()
    page.set_default_timeout(12000 if slow else 4500)
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console", lambda e: errors.append(e.text[:120]) if e.type == "error" else None
    )
    page.on(
        "request",
        lambda r: (
            requests.append(r.url)
            if urlsplit(r.url).scheme in ("http", "https")
            else None
        ),
    )
    page.goto(url, wait_until="load", timeout=30000)
    context.set_offline(True)
    local_features(page, zh)
    if folder:
        private_examples(page, folder)
    assert not errors, errors[:2]
    assert all(s == url for s in requests), requests[:3]
    context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--channel", choices=["chrome", "firefox", "webkit"], default="chrome"
    )
    parser.add_argument("--site")
    parser.add_argument("--reports", type=Path)
    a = parser.parse_args()
    assert not (a.site and a.reports)
    with sync_playwright() as pw:
        browser = (
            pw.chromium.launch(channel="chrome")
            if a.channel == "chrome"
            else getattr(pw, a.channel).launch()
        )
        for zh in (False, True):
            url = (
                urljoin(a.site, "zh/" if zh else "")
                if a.site
                else (BASE / ("zh/" if zh else "") / "index.html").as_uri()
            )
            for w in (1320, 390, 320):
                journey(
                    browser, url, zh, w, a.reports if not zh and w == 1320 else None
                )
                print(a.channel, "zh" if zh else "en", w, "OK", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
