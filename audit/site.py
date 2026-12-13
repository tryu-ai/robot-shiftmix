"""Local or hosted browser tests. Do not open external links or send imported cells."""

import argparse
import csv
import io
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = Path(__file__).resolve().parent


def verify(url, channel, shots):
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"channel": channel} if channel else {}))
        for w in (320, 360, 390, 650, 780, 990, 1340):
            for lang in ("zh", "en"):
                ctx = b.new_context(
                    viewport=dict(width=w, height=940),
                    locale="fr-FR",
                    service_workers="block",
                )
                errors = []
                http = []

                def guard(route):
                    u = route.request.url
                    if u.startswith(("http:", "https:")):
                        http.append(u)
                        if u != url:
                            return route.abort()
                    route.continue_()

                ctx.route("**/*", guard)
                p = ctx.new_page()
                p.set_default_timeout(3500)
                p.on("pageerror", lambda err: errors.append(str(err)))
                p.goto(url + "#" + lang)

                def text(key):
                    return p.inner_text("#" + key)

                def click(key):
                    p.click("#" + key)

                def layout():
                    assert not errors, errors
                    assert (
                        p.evaluate("document.documentElement.scrollWidth-innerWidth")
                        <= 1
                    ), (w, p.title())

                def save(k):
                    with p.expect_download() as h:
                        click(k)
                    return h.value.path().read_bytes()

                def upload(raw):
                    p.set_input_files(
                        "#file",
                        dict(name="private-test.csv", mimeType="text/csv", buffer=raw),
                    )

                def export():
                    out = list(csv.DictReader(io.StringIO(save("save").decode())))
                    assert len(out) == 1
                    return out[0]

                assert (
                    p.locator("#home").get_attribute("href") == "../index.html#" + lang
                )
                layout()
                assert "19.58" in text("change") and "5.77" in text("change")
                assert p.locator("#options button").count() == 7
                assert (
                    p.locator(".item .met").count() == 1
                    and p.locator(".item .miss").count() == 1
                )
                if shots and w in (390, 1340):
                    shots.mkdir(parents=True, exist_ok=True)
                    p.screenshot(path=shots / f"audit-{w}-{lang}.png", full_page=True)
                click("swap")
                assert "35.21% → 29.44%" in text("score")
                p.locator("#options button").nth(3).click()
                assert "18.06% → 26.67%" in text("score") and "14.58% → 26.67%" in text(
                    "pool"
                )
                p.select_option("#method", "pooled")
                assert p.locator(".item .met").count() == 2
                p.select_option("#next", p.input_value("#base"))
                assert p.is_disabled("#save")
                click("clean")
                assert "72.00% → 80.00%" in text("score") and "11.11%" in text("change")
                a = export()
                assert (
                    a["relative_check"] == "met"
                    and a["points_check"] == "miss"
                    and a["coverage"] == "counts_complete"
                )
                click("unclear")
                assert "79.00–81.00%" in text("score")
                p.select_option("#unit", "points")
                p.locator(".detail summary").click()
                assert p.locator("tr.low").count() == 1
                a = export()
                assert (
                    a["unit"] == "points"
                    and a["coverage"] == "hold"
                    and a["pending"] == "2"
                    and a["relative_check"] == "uncertain"
                )
                layout()
                for key, invalid, valid in [
                    ("expected", "301", "2"),
                    ("floor", "101", "80"),
                    ("minimum", "0", "50"),
                    ("lift", "10.001", "10"),
                ]:
                    p.fill("#" + key, invalid)
                    assert p.is_disabled("#save")
                    p.fill("#" + key, valid)
                    assert not p.is_disabled("#save")
                click("own")
                assert not p.is_visible("#work") and not text("raw")
                sample = save("sample")
                top = sample.splitlines()[0] + b"\n"
                upload(sample)
                expect(p.locator("#work")).to_be_visible()
                assert p.is_disabled("#save") and not p.input_value("#expected")
                p.fill("#expected", "2")
                assert export()["aggregation"] == "weighted"
                click("lang")
                layout()
                assert "79.00–81.00%" in text("score")
                upload(top + b"709814,2,70,30,0,799999,200001,0\n")
                expect(p.locator("#score")).to_have_text("70.00% → 80.00%")
                p.fill("#expected", "1")
                assert "79.9999%" in text("reports")
                proof = export()
                assert (
                    "709814" not in str(proof)
                    and "private" not in str(proof)
                    and proof["points_check"] == "miss"
                )
                layout()
                upload(top + b"1,1,0,5,0,1,4,0")
                expect(p.locator("#score")).to_have_text("0.00% → 20.00%")
                p.fill("#expected", "1")
                assert export()["relative_check"] == "undefined"
                for bad in [
                    b"\xff",
                    b"bad",
                    top + b"2,1,1,1,1,1,0,\n",
                    top + b"=,1,2,2,0,1,2,0",
                    top + b"1,1,1,1,1,1,1,1\n1,1,2,2,0,3,1,0",
                ]:
                    upload(bad)
                    expect(p.locator("#status")).not_to_be_empty()
                    assert not p.is_visible("#work") and not text("raw")
                upload(sample)
                expect(p.locator("#work")).to_be_visible()
                click("forget")
                assert p.evaluate("file===null && latest===null")
                click("real")
                click("lang")
                assert "29.44% → 35.21%" in text("score")
                layout()
                assert len(http) == int(url.startswith("http")), http
                assert not errors
                print(w, lang, "pass", len(http), "requests", flush=True)
                ctx.close()
        b.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--url", default=(BASE / "index.html").as_uri())
    cli.add_argument("--channel")
    cli.add_argument("--shots", type=Path)
    opt = cli.parse_args()
    verify(opt.url, opt.channel, opt.shots)
