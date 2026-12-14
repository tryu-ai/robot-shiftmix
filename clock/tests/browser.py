# SPDX-License-Identifier: Apache-2.0
"""Exercise both standalone files in a fully offline browser context."""

from pathlib import Path
import json
import os

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
HEADER = "group,success,first_s,last_s,end_s\n"


def check_width(p):
    excess = p.evaluate("""() => [document.documentElement.scrollWidth-innerWidth,
      ...Array.from(document.querySelectorAll('section, article, .team, .metric, table, th, td, .stamp, .tally, #shortcuts'),
        n=>n.scrollWidth-n.clientWidth)]""")
    assert max(excess) <= 1, (p.viewport_size, max(excess))


def summary(p):
    p.click("#export")
    report = json.loads(p.inner_text("#dump"))
    p.click("#close")
    expect(p.locator("#dump")).to_be_empty()
    return report


def file(p, v):
    p.set_input_files("#file", dict(name="fixture.csv", mimeType="text/csv", buffer=v))


def download(p, sel):
    with p.expect_download() as d:
        p.click(sel)
    f = d.value
    data = f.path().read_bytes()
    f.delete()
    return data


def scores(p):
    return p.locator("#cards .tally strong").all_text_contents()


def run(b, zh):
    p = b.new_page(
        accept_downloads=True, offline=True, viewport={"width": 390, "height": 830}
    )
    p.set_default_timeout(9500)
    err = []
    p.on(
        "request",
        lambda req: (
            err.append("unexpected request")
            if req.url.startswith(("http:", "https:"))
            else None
        ),
    )
    p.on("pageerror", lambda e: err.append(str(e)[:100]))
    path = ROOT / ("zh" if zh else "") / "index.html"
    p.goto(path.as_uri())
    assert p.locator("html").get_attribute("lang") == ("zh-Hans" if zh else "en")
    assert not p.is_visible("#offline") and p.is_visible("#seconds")
    assert p.inner_text("#timer") == "10:00"
    initial = ["5 / 5", "4 / 5", "4 / 5", "4 / 5", "3 / 5", "4 / 5"]
    assert scores(p) == initial
    assert "9:51" in p.inner_text("#guide") and "10:14" in p.inner_text("#guide")
    assert p.locator(".point").count() == 30
    assert p.locator("#benchmarks tbody tr").count() == 5
    assert "66.7%" in p.inner_text("#beforeAfter") and "58.3%" in p.inner_text(
        "#extension"
    )
    assert p.locator("#mixTable tr:last-child td").last.inner_text() == "4 / 5"
    assert p.locator("#mixTable tbody tr").count() == 3
    p.press("#share", "End")
    assert summary(p)["common_mix"]["comparison"] == 0
    p.click("#even")
    assert summary(p)["common_mix"]["comparison"] == 1
    assert p.locator("#events tr[data-split] .rowname b").all_text_contents() == [
        "A02",
        "A04",
    ]
    for width in [320, 390, 512, 700, 920, 990, 1440]:
        p.set_viewport_size({"width": width, "height": 850})
        check_width(p)
    p.click("#splitRows")
    assert p.locator(".rowname b").all_text_contents() == ["A02", "A04"]
    assert scores(p) == initial
    p.locator("#events .point").first.click()
    assert p.input_value("#seconds") == "591"
    p.click("#minus")
    assert p.input_value("#seconds") == "590"
    p.click("#plus")
    assert p.input_value("#range") == "591"
    p.click("#jump button:first-child")
    assert p.input_value("#seconds") == "590"
    p.click("#jump button")
    assert p.input_value("#seconds") == "602"
    p.click("#jump button:last-child")
    assert p.input_value("#seconds") == "615"
    assert scores(p)[4] == "4 / 5"
    p.click('button[data-seconds="660"]')
    assert scores(p)[0::2] == ["5 / 5"] * 3
    assert p.locator("#events .rowname").count() == 0
    p.click("#allRows")
    p.click('button[data-seconds="600"]')
    p.click("#swap")
    assert scores(p)[::2] == ["4 / 5"] * 3
    p.select_option("#left", "0")
    assert scores(p) == initial
    p.click("#lang")
    assert scores(p) == initial and p.locator("html").get_attribute("lang") == (
        "en" if zh else "zh-Hans"
    )
    p.click("#lang")
    p.select_option("#right", "2")
    assert "9:42" in p.inner_text("#guide")
    p.check("#taskOrigin")
    assert "9:41" in p.inner_text("#guide")
    assert p.locator("#sourceLine").is_visible()
    assert "task" in summary(p)["origin"]
    p.uncheck("#taskOrigin")
    p.select_option("#right", "3")
    assert p.is_visible("#mix") and not p.is_visible("#share")
    assert summary(p)["common_mix"]["supported"] is False
    p.select_option("#right", "5")
    assert not p.is_visible("#mix")
    assert scores(p)[1::2] == ["0–4 / 5", "0–4 / 5", "0–1 / 5"]
    p.click("#openRows")
    assert p.locator(".rowname b").all_text_contents() == ["B01", "B02", "B03", "B05"]
    p.select_option("#right", "7")
    assert p.locator(".rowname b").all_text_contents() == ["B04", "B05"]
    assert scores(p)[1::2] == ["0–2 / 5"] * 3
    p.click("#mine")
    assert not p.is_visible("#work") and not p.is_visible("#study")
    assert download(p, "#example") == (ROOT / "arm-example.csv").read_bytes()
    p.click("#fill")
    assert scores(p) == initial
    assert "Agent as Policy" in summary(p)["source"]
    file(
        p,
        (
            "group,success,first_s,last_s,end_s,stratum\nA,1,1,1,2,DepotX\nA,1,1,1,2,DepotY\nB,1,1,1,2,DepotX\nB,?,1,1,2,DepotY"
        ).encode(),
    )
    expect(p.locator("#mixTable")).to_contain_text("DepotX")
    obj = summary(p)
    assert obj["common_mix"]["comparison"] is None and "DepotX" not in json.dumps(obj)
    p.click("#clear")
    assert "DepotX" not in p.content()
    p.fill("#paste", HEADER + "one,1,0,0,1\none,1,0,0,1.000001")
    assert not p.is_visible("#work")
    p.click("#apply")
    assert not p.is_visible("#right") and not p.is_visible("#swap")
    assert p.inner_text("#timer") == "0:02"
    p.click("#minus")
    assert scores(p) == ["2 / 2", "2 / 2", "1 / 2"]
    p.fill("#seconds", "0")
    p.press("#seconds", "Enter")
    assert p.is_disabled("#minus")
    p.fill("#seconds", "604800")
    p.press("#seconds", "Enter")
    assert p.is_disabled("#plus")
    p.fill("#seconds", "604801")
    p.press("#seconds", "Enter")
    assert p.input_value("#seconds") == "604800"
    p.fill("#paste", HEADER + "x,0,2,1,3")
    p.click("#apply")
    assert p.is_visible("#error") and not p.is_visible("#work")
    assert not p.inner_text("#events").strip()
    file(p, b"\xff\xff")
    p.wait_for_selector("#error")
    expect(p.locator("#apply")).to_be_enabled()
    assert not p.is_visible("#work")
    file(p, b"A" * (2097152 + 1))
    expect(p.locator("#error")).to_contain_text("MiB")
    assert p.input_value("#paste") == ""
    file(
        p, (HEADER + "SecretGroup,1,0,?,3\n" + "B,?,1,2,?").replace(",", "\t").encode()
    )
    p.wait_for_selector("#work")
    assert p.inner_text("#timer") == "0:03"
    p.click("#minus")
    p.click("#export")
    saved = download(p, "#save")
    assert b"SecretGroup" not in saved and b"fixture.csv" not in saved
    obj = json.loads(saved)
    assert (
        obj["source"] == "local"
        and obj["groups"][0]["split"] == 1
        and obj["groups"][0]["open"] == 1
    )
    assert obj == json.loads(p.inner_text("#dump"))
    p.click("#close")
    p.click("#clear")
    assert p.input_value("#paste") == "" and "SecretGroup" not in p.content()
    p.set_viewport_size({"width": 320, "height": 810})
    stress = (
        HEADER
        + "G" * 40
        + ",1,1,1,604800\n"
        + ("A,?,?,?,?\n" * 9999)
        + ("B,1,0,1,1\n" * 10000)
    )
    file(p, stress.encode())
    p.wait_for_selector("#work")
    p.select_option("#left", "2")
    assert scores(p)[0::2] == ["10000 / 10000"] * 3
    assert p.locator(".rowname").count() == 24
    check_width(p)
    p.click("#more")
    assert p.locator(".rowname b").first.inner_text() == "A13"
    p.click("#prior")
    p.click("#openRows")
    assert p.locator(".rowname b").first.inner_text() == "B01"
    p.click("#paper")
    assert p.input_value("#paste") == "" and scores(p) == initial
    p.goto(path.as_uri() + "#eleven")
    p.reload()
    assert p.input_value("#seconds") == "660"
    p.goto(path.as_uri() + "#own")
    p.reload()
    assert p.is_visible("#paste") and not p.is_visible("#work")
    assert not err, err
    p.close()


def main():
    with sync_playwright() as w:
        for engine in [w.chromium, w.firefox, w.webkit]:
            channel = (
                os.environ.get("CLOCK_CHROMIUM_CHANNEL", "chrome")
                if engine == w.chromium
                else ""
            )
            b = engine.launch(**({"channel": channel} if channel else {}))
            for zh in [False, True]:
                run(b, zh)
                print(
                    engine.name,
                    "zh" if zh else "en",
                    "offline, import, timing, review and exports OK",
                    flush=True,
                )
            b.close()


if __name__ == "__main__":
    main()
