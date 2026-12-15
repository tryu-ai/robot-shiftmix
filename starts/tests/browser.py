"""Exercise both languages against local portable pages or their published URLs.

Install Playwright and its browsers before running. Test image inputs are built in memory.
"""

import argparse
from contextlib import contextmanager
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from struct import pack
import sys
import tempfile
from threading import Thread
from urllib.parse import urlparse
import zlib
from playwright.sync_api import sync_playwright, expect

BASE = Path(__file__).resolve().parents[1]


class Silent(SimpleHTTPRequestHandler):
    def handle(self):
        # Browsers may close an unused speculative localhost connection.
        try:
            super().handle()
        except ConnectionResetError:
            self.close_connection = True

    def log_message(self, *args):
        pass


@contextmanager
def origin(where):
    if where:
        yield where.rstrip("/") + "/"
        return
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Silent, directory=str(BASE.parent))
    )
    job = Thread(target=server.serve_forever, daemon=True)
    job.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/starts/"
    finally:
        server.shutdown()
        server.server_close()
        job.join()


def png(rows, w=2, h=2, color=2, animated=False):
    def chunk(k, body):
        return pack(">I", len(body)) + k + body + pack(">I", zlib.crc32(k + body))

    header = pack(">IIBBBBB", w, h, 8, color, 0, 0, 0)
    ac = chunk(b"acTL", pack(">II", 1, 0)) if animated else b""
    data = b"".join(b"\x00" + bytes(row) for row in rows)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + ac
        + chunk(b"IDAT", zlib.compress(data))
        + chunk(b"IEND", b"")
    )


def supply(page, key, data):
    ext, mime = ("png", "image/png") if key.startswith("#pic") else ("csv", "text/csv")
    page.locator(key).set_input_files(
        {"name": "private-fixture." + ext, "mimeType": mime, "buffer": data}
    )


def export(p, button):
    with p.expect_download() as capture:
        p.locator(button).click()
    return capture.value.path().read_bytes()


def range_to(p, sel, value):
    p.locator(sel).evaluate(
        "(e,n)=>{e.value=n;e.dispatchEvent(new Event('input',{bubbles:true}));}", value
    )


def nooverflow(p):
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), p.url


def check_gallery(p, zh):
    q = p.locator
    expect(q("#meter")).to_have_text("7,590 / 65,536")
    expect(q("#poseFact")).to_contain_text("15.62")
    expect(q("#rgbFact")).to_contain_text("11.58")
    p.get_by_role("button", name="下一个例子" if zh else "Next case").click()
    expect(q("#meter")).to_have_text("9 / 65,536")
    assert q("#switch").get_attribute("href").endswith("#tiny")
    range_to(p, "#level", 1)
    expect(q("#meter")).to_have_text("0 / 65,536")
    expect(q("#caption")).to_contain_text("1")
    q("#back").click()
    expect(q("#meter")).to_have_text("7,590 / 65,536")
    range_to(p, "#level", 1)
    expect(q("#meter")).to_have_text("3,309 / 65,536")
    for name, count in [
        ("quiet", "0"),
        ("control", "0"),
        ("far", "4,018"),
        ("pixels", "17,987"),
        ("first", "7,590"),
    ]:
        q(f'[data-demo="{name}"]').click()
        expect(q("#meter")).to_have_text(count + " / 65,536")
        nooverflow(p)
    for key, cells in [
        ("secondary", [2, 27, 16, 11]),
        ("primary", [2, 6, 10, 6]),
        ("all", [4, 33, 26, 17]),
    ]:
        q(f'[data-panelset="{key}"]').click()
        assert q(".matrix td").all_text_contents() == list(map(str, cells))
    for d in p.locator("#evidence summary").all():
        d.click()
        nooverflow(p)
    assert p.evaluate(
        "!document.querySelectorAll('script[src],iframe,img[src],form').length"
    )
    assert p.evaluate(
        "document.querySelectorAll('[id]').length===new Set([...document.querySelectorAll('[id]')].map(e=>e.id)).size"
    )
    nooverflow(p)


def check_pics(p):
    q = p.locator
    q(".heroActions .bright").click()
    q("#samplePics").click()
    expect(q("#pixelTotal")).to_have_text("7,590 / 65,536")
    q('[data-cut="1"]').click()
    expect(q("#pixelTotal")).to_have_text("3,309 / 65,536")
    q("#clearPics").click()
    expect(q("#comparePane")).to_be_hidden()
    z = [[0] * 6, [0] * 6]
    a, b = png(z), png([[0, 0, 0, 0, 0, 1], [4, 2, 8, 255, 0, 0]])
    supply(p, "#picA", a)
    supply(p, "#picB", b)
    expect(q("#pixelTotal")).to_have_text("3 / 4")
    q('[data-cut="1"]').click()
    expect(q("#pixelTotal")).to_have_text("2 / 4")
    q('[data-cut="8"]').click()
    expect(q("#pixelTotal")).to_have_text("1 / 4")
    range_to(p, "#cut", 255)
    expect(q("#pixelTotal")).to_have_text("0 / 4")
    counts = list(csv.DictReader(StringIO(export(p, "#saveCounts").decode("ascii"))))
    assert len(counts) == 256
    assert [int(r["pixels_above"]) for r in counts] == [3] + [2] * 7 + [1] * 247 + [0]
    assert {r["peak_delta"] for r in counts} == {"255"}
    for other in (
        b"bad",
        png([[1, 2, 3]], 1, 1),
        png(z, w=4097),
        png(z, w=4000, h=4000),
        png(z, animated=True),
        png([[0] * 8, [0] * 8], color=6),
        png(z, color=3),
    ):
        supply(p, "#picB", other)
        expect(q("#picMessage.bad")).to_have_count(1)
        expect(q("#comparePane")).to_be_hidden()
        expect(q("#pixelTotal")).to_be_empty()
        assert q("#localMap").evaluate("e=>e.width*e.height") == 1
    supply(p, "#picB", png([[0, 0], [0, 0]], color=0))
    expect(q("#pixelTotal")).to_have_text("0 / 4")
    supply(p, "#picB", a)
    q("#clearPics").click()
    expect(q("#comparePane")).to_be_hidden()
    for el in ("#picA", "#picB"):
        assert q(el).input_value() == ""
    nooverflow(p)


def check_logs(p):
    q = p.locator
    q('[data-tool="logs"]').click()
    q("#load80").click()
    expect(q("#tdata tr")).to_have_count(80)
    for key, n in [("changed", 50), ("unknown", 0), ("match", 4), ("state_only", 26)]:
        q(f'[data-filter="{key}"]').click()
        expect(q("#tdata tr")).to_have_count(n)
        nooverflow(p)
    shipped = [
        (BASE / "examples" / (k + ".csv")).read_text().encode()
        for k in ["left", "right", "plan"]
    ]
    expected = export(p, "#saveRows")
    assert len(expected.splitlines()) == 81 and b"private-fixture" not in expected
    assert export(p, "#savePlan") == shipped[2]
    q("#clearLogs").click()
    for sel, data in zip(("#left", "#right", "#plan"), shipped):
        supply(p, sel, data)
    expect(q("#tdata tr")).to_have_count(80)
    assert export(p, "#saveRows") == expected
    supply(p, "#plan", shipped[2] + b"demo,1,4,0\n")
    expect(q('[data-filter="unknown"]')).to_contain_text("1")
    q('[data-filter="unknown"]').click()
    expect(q("#tdata tr")).to_have_count(1)
    assert b"no_left|no_right" in export(p, "#saveRows")
    for data in [
        b"bad",
        shipped[2] + shipped[2].splitlines()[1] + b"\n",
        b"\xef\xbb\xbf" * 2 + shipped[2],
        b"\xff" + shipped[2],
    ]:
        supply(p, "#plan", data)
        expect(q("#logMessage.bad")).to_have_count(1)
        expect(q("#pairs")).to_be_hidden()
        expect(q("#tdata")).to_be_empty()
    supply(p, "#plan", b"\xef\xbb\xbf" + shipped[2])
    expect(q("#tdata tr")).to_have_count(80)
    q("#clearLogs").click()
    expect(q("#pairs")).to_be_hidden()
    for el in ("#left", "#right", "#plan"):
        assert q(el).input_value() == ""
    nooverflow(p)


def check_bank(p):
    q = p.locator
    q('[data-tool="banks"]').click()
    expect(q("#suite option")).to_have_count(16)
    expect(q("#task option")).to_have_count(10)
    expect(q("#zeros button")).to_have_count(4)
    for b in q("#zeros button").all():
        b.click()
        expect(q("#inventory.bad")).to_have_count(1)
        expect(q("#filename")).to_contain_text(".pruned_init")
        nooverflow(p)
    q("#suite").select_option("libero_spatial_swap")
    q("#task").select_option("1")
    q("#seed").fill("157")
    expect(q("#bankStatus")).to_contain_text("7")
    assert "7" in q("#bankStatus").inner_text().split("157")[-1]
    q("#seed").fill("2147483648")
    expect(q("#inventory.bad")).to_have_count(1)
    q("#seed").fill("0")
    expect(q("#inventory.bad")).to_have_count(0)
    q('[data-tool="kit"]').click()
    nooverflow(p)
    expect(q("#zip")).to_be_visible()


def tour(browser, origin, zh, port, mobile):
    code = "zh/" if zh else ""
    url = origin + code
    allowed = {url, url + "index.html", origin + "startcheck.zip"}
    errors = []
    external = []
    ctx = browser.new_context(
        viewport={"width": 390 if mobile else 1320, "height": 846},
        accept_downloads=True,
    )

    def guard(route):
        link = route.request.url.split("#")[0]
        if link.startswith(("blob:", "file:", "data:")) or link in allowed:
            route.continue_()
        else:
            external.append(link)
            route.abort()

    ctx.route("**/*", guard)
    p = ctx.new_page()
    p.on("pageerror", lambda exc: errors.append(str(exc)[:120]))
    p.on(
        "console",
        lambda msg: (
            errors.append(msg.text[:180])
            if msg.type == "error" and not "favicon" in msg.text
            else None
        ),
    )
    p.set_default_timeout(9000)
    res = p.goto(url, timeout=45000)
    assert res.ok, res.status
    part = BASE / code / "index.html"
    assert res.body() == part.read_bytes()
    saved = export(p, "#save")
    assert saved == part.read_bytes()
    check_gallery(p, zh)
    check_pics(p)
    check_logs(p)
    check_bank(p)
    if not port:
        assert export(p, "#zip") == (BASE / "startcheck.zip").read_bytes()
    p.go_back()
    expect(p.locator('[data-panel="banks"]')).to_be_visible()
    p.go_forward()
    expect(p.locator('[data-panel="kit"]')).to_be_visible()
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "report-local.html"
        f.write_bytes(saved)
        ctx.set_offline(True)
        p.goto(f.as_uri() + "#logs")
        expect(p.locator('[data-panel="logs"]')).to_be_visible()
        expect(p.locator("#save")).to_be_hidden()
        assert p.locator("#switch").get_attribute("href").startswith("https://")
        expect(p.locator("#meter")).to_have_text("7,590 / 65,536")
        check_logs(p)
        check_pics(p)
        check_bank(p)
        for w in (320, 375, 430, 820, 1080, 1440):
            p.set_viewport_size({"width": w, "height": 800})
            nooverflow(p)
    ctx.close()
    assert not external, external
    assert not errors, errors
    print(
        browser.browser_type.name,
        code or "en",
        "mobile" if mobile else "desktop",
        "web + saved offline OK",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--origin",
        help="Default serves locally. Provide an https URL to also verify a deployment.",
    )
    parser.add_argument(
        "--channel", help="Use a specific Chromium channel, e.g. chrome"
    )
    parser.add_argument(
        "--engine", nargs="+", default=["chromium", "firefox", "webkit"]
    )
    parser.add_argument("--both-sizes", action="store_true")
    parser.add_argument("--skip-kit", action="store_true")
    args = parser.parse_args()
    if args.origin and urlparse(args.origin).scheme != "https":
        sys.exit("use an https URL")
    with origin(args.origin) as src, sync_playwright() as pw:
        for name in args.engine:
            browser = getattr(pw, name).launch(
                **(
                    {"channel": args.channel}
                    if name == "chromium" and args.channel
                    else {}
                )
            )
            for zh in (False, True):
                for mobile in (zh, not zh) if args.both_sizes else (zh,):
                    tour(browser, src, zh, args.skip_kit, mobile)
            browser.close()


if __name__ == "__main__":
    main()
