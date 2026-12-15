"""Offline integration and responsive checks. Use Python with Playwright."""

import csv
from io import StringIO
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
expect = list(csv.DictReader((BASE / "study/thresholds.csv").read_text().splitlines()))


def row_count(p, selector):
    return list(map(int, p.locator(selector + " .count b").all_text_contents()))


def save(p, b):
    with p.expect_download() as info:
        p.locator(b).click()
    f = info.value
    assert not f.failure()
    text = f.path().read_text(encoding="utf-8-sig")
    return list(csv.DictReader(StringIO(text)))


def summary(p):
    with p.expect_download() as event:
        p.locator("#save-note").click()
    f = event.value
    assert f.suggested_filename.endswith(".md")
    return f.path().read_text(encoding="utf-8-sig")


def sample(p, n):
    assert p.locator("#duel .tile").count() == n * 2
    for i in range(3):
        p.locator("#threshold button").nth(i).click()
        sample = p.locator("#sample").input_value()
        actual = p.locator("#four table tr").all_text_contents()
        assert len(actual) == 5
        for j in range(1, 5):
            a, m, u, l, total = (
                p.locator("#four table tr").nth(j).locator("td,th").all_text_contents()
            )
            line = next(
                item
                for item in expect
                if item["cohort"] == sample
                and item["agent"] == a
                and int(item["required"]) == i + 1
            )
            assert (m, u, l, total) == tuple(
                line[k] for k in ("met", "open", "ruled_out", "designs")
            )
            if j < 3:
                assert p.locator("#duel .score b").nth(j - 1).inner_text() == m
        q = p.locator(".agent-row:first-child .mini")
        for sel in (0, n - 1):
            q.locator("button").nth(sel).click()
            assert p.locator("#peek").is_visible()
            assert p.locator("#peek .evidence").count() == 2
            p.locator("#peek button").click()


def setup(p, lang):
    p.goto((BASE / lang / "index.html").as_uri())
    assert p.locator("#duel button").count() == 22
    assert p.locator("#duel .score b").all_text_contents() == ["8", "8"]
    assert row_count(p, "#main-stats") == [37, 6, 6]


def exercise(p, lang):
    setup(p, lang)
    for s, n in [("complete", 11), ("consecutive_ids", 9), ("shared", 13)]:
        p.select_option("#sample", s)
        sample(p, n)
    p.select_option("#sample", "complete")
    assert p.locator(".tile.change").count() == 2
    p.locator("#callout button").nth(0).click()
    assert len(p.locator("#peek a").all_text_contents()) == 6
    assert "try_3.mp4" in p.locator("#peek a").nth(2).get_attribute("href")
    p.locator("#peek button").click()
    p.locator("#expanded summary").click()
    assert p.locator("#four table").is_visible()
    c = save(p, "#public-save")
    assert len(c) == 6 and sum(int(row["empty_slots"]) for row in c) == 10
    assert {v["status"] for v in c} == {"open"}
    p.locator(".case-detail summary").first.click()
    assert p.locator(".case-detail").first.locator("a").first.is_visible()
    p.uncheck("#passed")
    for k, states in enumerate(([49, 16, 2], [41, 21, 5], [37, 24, 6]), 1):
        p.locator("#audit-rule button").nth(k - 1).click()
        assert row_count(p, "#main-stats") == states
        p.locator("#case-list .list-head button").click()
        assert p.locator("#case-list li").count() == 10
        assert p.locator("#case-list .pager button").count() == 1
        p.locator("#case-list .pager button").first.click()
        assert p.locator("#case-list .pager button").count() == 2
    exported = save(p, "#public-save")
    assert len(exported) == 67 and len({r["case_id"] for r in exported}) == 67
    raw = save(p, "#raw-study")
    assert len(raw) == 67 and sum(len(r["records"].split(",")) for r in raw) == 188
    p.locator("#source-to-mine").click()
    assert row_count(p, "#own-stats") == [37, 24, 6]
    assert len(p.locator("#raw").input_value().splitlines()) == 189
    pub = save(p, "#save-my")
    assert pub == [{**r, "case_id": r["case_id"].replace(".", "_")} for r in exported]
    for i, stats in enumerate(([49, 16, 2], [41, 21, 5], [37, 24, 6])):
        p.locator("#own-rule button").nth(i).click()
        assert row_count(p, "#own-stats") == stats
    p.locator("#clear").click()
    p.locator("#demo").click()
    assert row_count(p, "#own-stats") == [1, 3, 2]
    p.locator("#own-stats [data-option=open]").click()
    assert p.locator("#own-table li").count() == 2
    assert len(save(p, "#save-my")) == 6
    p.locator("#plan").fill("5")
    p.locator("#check").click()
    assert p.locator("#error").is_visible() and p.locator("#own").is_hidden()
    p.locator("#plan").fill("8")
    p.locator("#check").click()
    assert "1/8" in p.locator("#coverage").inner_text()
    note = summary(p)
    assert "1/8" in note and not any("C0" + str(i) in note for i in range(1, 7))
    p.locator("#mode [data-mode=flow]").click()
    assert not p.locator("#own").is_visible()
    p.locator("#demo").click()
    assert row_count(p, "#own-stats") == [5, 1, 1, 1, 1, 1]
    assert len(save(p, "#template")) == 16
    assert len(save(p, "#save-my")) == 10
    p.locator("#plan").fill("12")
    p.locator("#check").click()
    note = summary(p)
    assert "8/12" in note and not any("J0" + str(i) in note for i in range(1, 10))
    assert "J10" not in note
    p.locator("#raw").fill("job_id,step,route,result\nX,1,primary,pass\nX,2,human,pass")
    assert p.locator("#own").is_hidden()
    p.locator("#check").click()
    assert p.locator("#error").is_visible()
    assert (
        "3" in p.locator("#error").inner_text()
        and "2" in p.locator("#error").inner_text()
    )
    p.locator("#mode [data-mode=repeat]").click()
    assert (
        "C01" in p.locator("#raw").input_value()
        and p.locator("#plan").input_value() == "8"
    )
    p.locator("#clear").click()
    p.locator("#mode [data-mode=flow]").click()
    assert p.locator("#raw").input_value() == ""
    p.set_input_files("#upload", str(BASE / "flow.csv"))
    p.locator("#own").wait_for(state="visible")
    assert row_count(p, "#own-stats") == [5, 1, 1, 1, 1, 1]
    p.set_input_files(
        "#upload",
        {"name": "test.tsv", "mimeType": "text/plain", "buffer": b"\xff\xff\xfe"},
    )
    p.locator("#error").wait_for(state="visible")
    assert p.locator("#own").is_hidden()
    p.locator("#mode [data-mode=repeat]").click()
    p.locator("#raw").fill(
        "样本编号\t记录号\t结果\nRT1\t1\t失败\nRT1\t2\t通过\nRT2\t2\t未知"
    )
    p.locator("#check").click()
    assert row_count(p, "#own-stats") == [0, 1, 1]
    p.locator("#raw").fill("case_id,record,result\nQ9,01,pass\nQ9,1,fail")
    p.locator("#check").click()
    assert p.locator("#error").is_visible() and p.locator("#own").is_hidden()
    p.locator("#clear").click()
    assert p.locator("#error").is_hidden()
    assert p.evaluate("!location.hash")
    return 10


def layout(p, lang):
    setup(p, lang)

    def fits(label):
        size = p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]")
        assert size[0] <= size[1] + 1, (label, size)
        bad = p.evaluate(
            """()=>Array.from(document.querySelectorAll('button, .mini, .case-row,.sequence, .evidence, .bar, h1, p, #four, .step, summary')).filter(e=>e.clientWidth>5 && e.scrollWidth>e.clientWidth+2).map(n=>[n.className,n.scrollWidth,n.clientWidth,n.textContent.slice(0,48)])"""
        )
        assert not bad, (label, size, bad[:3])

    p.locator("#expanded summary").click()
    p.locator(".case-detail summary").first.click()
    p.locator("#mode [data-mode=flow]").click()
    p.locator("#demo").click()
    p.locator("#mine details summary").click()
    total = 0
    for w in [
        320,
        345,
        375,
        390,
        430,
        500,
        640,
        712,
        768,
        812,
        960,
        1024,
        1180,
        1350,
        1600,
    ]:
        p.set_viewport_size(dict(width=w, height=885))
        for s in ["complete", "consecutive_ids", "shared"]:
            p.select_option("#sample", s)
            p.locator("#callout button").first.evaluate("e=>e.click()")
            fits(s)
            total += 1
    p.locator("#mode [data-mode=repeat]").click()
    p.locator("#raw").fill(
        "case_id,record,result\n" + "ABC" * 13 + ",2,pass\n" + "ABC" * 13 + ",4,fail"
    )
    p.locator("#check").click()
    for w in (320, 400, 720, 1040):
        p.set_viewport_size(dict(width=w, height=774))
        fits("long case")
        total += 1
    return total


def main():
    with sync_playwright() as w:
        for engine in ["chromium", "webkit", "firefox"]:
            app = getattr(w, engine).launch(
                **({"channel": "chrome"} if engine == "chromium" else {})
            )
            for lang in ["", "zh"]:
                page = app.new_page(offline=True, accept_downloads=True)
                page.set_default_timeout(5000)
                bad = []
                page.on("pageerror", lambda e: bad.append(str(e)))
                page.on(
                    "request",
                    lambda r: (
                        bad.append(r.url[:90])
                        if r.url.startswith(("http:", "https:"))
                        else None
                    ),
                )
                n = exercise(page, lang)
                count = layout(page, lang)
                assert not bad, bad
                print(
                    engine,
                    lang or "en",
                    n,
                    "downloads",
                    count,
                    "layouts, no requests",
                    flush=True,
                )
                page.close()
            app.close()


if __name__ == "__main__":
    main()
