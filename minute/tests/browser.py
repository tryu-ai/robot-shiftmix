# SPDX-License-Identifier: Apache-2.0
"""Exercise offline controls, downloads, clip replacement and blob-only processing."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent.parent


def expect(x, why="Assertion failed"):
    if not x:
        raise ValueError(why)


def run_download(page, selector, dest):
    with page.expect_download(timeout=12000) as event:
        page.locator(selector).click()
    item = event.value
    expect(not item.failure(), "Download failure")
    item.save_as(dest)
    expect(dest.stat().st_size > 15 and "sentinelX9Zj95" not in item.suggested_filename)


def verify(path, n, w, h):
    streams = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-count_frames",
                "-of",
                "json",
                str(path),
            ]
        )
    )["streams"]
    expect(len(streams) == 1)
    v = streams[0]
    expect(
        int(v["nb_read_frames"]) == n
        and v["codec_name"] == "h264"
        and (v["width"], v["height"]) == (w, h)
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-loglevel",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def render(page):
    page.locator("#make").click()
    page.wait_for_function(
        "() => !document.getElementById('make').hidden", timeout=45000
    )
    expect(
        page.locator("#download").is_visible(),
        page.locator("#error").text_content() or "No output",
    )


def layout(page):
    width = page.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]")
    expect(width[0] <= width[1] + 1, f"Width {width}")


def check(browser, locale, width, scratch):
    src = HERE / locale / "index.html"
    page = browser.new_page(
        viewport=dict(width=width, height=940), accept_downloads=True
    )
    page.set_default_timeout(6500)
    traffic = []
    faults = []
    page.on("pageerror", lambda err: faults.append(str(err)[:150]))
    page.on(
        "request",
        lambda req: (
            traffic.append(req.url.split(":")[0])
            if not req.url.startswith(("blob:", "file:", "data:"))
            else None
        ),
    )
    page.on(
        "console", lambda m: faults.append(m.text[:160]) if m.type == "error" else None
    )
    page.context.set_offline(True)
    page.goto(src.as_uri())
    one = page.locator

    def get(s):
        return one(s).text_content()

    page.wait_for_function("()=>document.querySelector('video').readyState>=2")
    expect("#study" not in page.locator("#lang").get_attribute("href"))
    page.locator("#play").click()
    page.wait_for_function("()=>document.querySelector('video').currentTime>0")
    page.locator("#before").click()
    page.wait_for_function(
        "()=>Math.abs(document.querySelector('video').duration-2.6)<.003"
    )
    layout(page)
    render(page)
    path = scratch / "sample.mp4"
    run_download(page, "#download", path)
    verify(path, 33, 512, 370)
    one('[data-mode="label"]').click()
    expect(one("#download").is_hidden())
    one("#factor").fill("0")
    one("#make").click()
    one("#error").wait_for()
    one("#factor").fill("1.5")
    one("#clip").set_input_files(
        dict(
            name="sentinelX9Zj95-clip.mp4",
            mimeType="video/mp4",
            buffer=path.read_bytes(),
        )
    )
    expect(not one("#sim").is_checked())
    expect("sentinelX9Zj95" not in get("body"))
    one("#sim").check()
    render(page)
    path2 = scratch / "labeled.mp4"
    run_download(page, "#download", path2)
    verify(path2, 33, 512, 420)
    one("[data-mode=times]").click()
    one("#table").set_input_files(
        dict(
            name="sentinelX9Zj95-log.csv",
            mimeType="text/csv",
            buffer=b"frame_index,capture_s\n0,1\n2,4\n",
        )
    )
    one("#fps").fill("25")
    one("#srt").click()
    one("#error").wait_for()
    valid = (
        "frame_index,capture_s\n"
        + "\n".join(f"{i},{i / 25 + (3 if i >= 5 else 0)}" for i in range(33))
    ).encode()
    one("#table").set_input_files(
        dict(name="sentinelX9Zj95-log.csv", mimeType="text/csv", buffer=valid)
    )
    page.wait_for_function(
        "()=>document.getElementById('raw').value.includes('32,4.28')"
    )
    one("#fps").fill("30")
    one("#make").click()
    one("#error").wait_for()
    one("#fps").fill("25")
    expect("4.280" in get("#reading"))
    layout(page)
    for kind in ["srt", "vtt"]:
        sub = scratch / ("new." + kind)
        run_download(page, "#" + kind, sub)
        txt = sub.read_text()
        expect(
            txt.count("-->") == 33
            and txt.count("Capture +") == 33
            and "sentinelX9Zj95" not in txt
            and "#32" in txt
        )
    render(page)
    path3 = scratch / "timed.mp4"
    run_download(page, "#download", path3)
    verify(path3, 33, 512, 420)
    # Different footage can have the same frame count and fps.
    one("#clip").set_input_files(path2)
    expect(not one("#download").is_visible())
    expect(not one("#raw").input_value() and not one("#fps").input_value())
    expect(bool(get("#message")))
    one("#raw").fill("frame_index,capture_s\n0,10\n1,10.04")
    one("#fps").fill("25")
    expect(("设备" if locale else "device") in get("#reading"))
    one("#clear").click()
    expect("sentinelX9Zj95" not in page.content())
    expect(not one("#download").is_visible())
    expect(one("#sim").is_checked() and one("#factor").input_value() == "2")
    one("#clip").set_input_files(
        dict(name="bad.txt", mimeType="text/plain", buffer=b"secret-sentinelX9Zj95")
    )
    one("#error").wait_for()
    expect("secret-sentinelX9Zj95" not in page.content())
    one("#format>summary").click()
    one("#next>summary").click()
    layout(page)
    expect([get("#count" + str(i)) for i in range(3)] == ["869", "207", "89"])
    one("#robot").select_option("franka")
    expect([get("#count" + str(i)) for i in range(3)] == ["163", "13", "6"])
    one('[data-s="90"]').click()
    franka = [get("#count" + str(i)) for i in range(3)]
    expect(one("#share").get_attribute("href").endswith("#study/franka/90"))
    expect("sentinelX9Zj95" not in page.url)
    one("#robot").select_option("pooled")
    one('[data-s="60"]').click()
    chart = scratch / "counts.png"
    run_download(page, "#picture", chart)
    expect(chart.read_bytes().startswith(b"\x89PNG"))
    page.goto(src.as_uri() + "#study/franka/90")
    page.wait_for_function("()=>document.getElementById('seconds').value==='90'")
    expect([get("#count" + str(i)) for i in range(3)] == franka)
    layout(page)
    for w in (320, 360, 390, 640, 736, 800, 1024, 1380):
        page.set_viewport_size(dict(width=w, height=940))
        layout(page)
    expect(not traffic, str(traffic))
    expect(not faults, str(faults))
    print(browser.browser_type.name, locale or "en", width, "passed", flush=True)
    page.close()


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        for k in ["chromium", "firefox", "webkit"]:
            bt = getattr(pw, k)
            browser = bt.launch(**({"channel": "chrome"} if k == "chromium" else {}))
            try:
                for loc, width in (("zh", 390), ("", 1250)):
                    check(browser, loc, width, Path(tmp))
            finally:
                browser.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        HERE = Path(sys.argv[1]).resolve()
    main()
