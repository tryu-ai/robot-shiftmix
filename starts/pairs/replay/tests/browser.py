# SPDX-License-Identifier: Apache-2.0
"""Offline test of both pages, real folder inputs and saved reviews. Requires Playwright."""

from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]


def wait(page, expression, label, seconds=10):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if page.evaluate(expression):
            return
        page.wait_for_timeout(55)
    raise AssertionError(
        (
            label,
            page.locator("#status").text_content()[:140],
            page.locator("#coverage").text_content()[:150],
            page.locator("#headline").text_content()[:110],
        )
    )


def viewport(page, width):
    page.set_viewport_size({"width": width, "height": 910})
    delta = page.evaluate("document.documentElement.scrollWidth-innerWidth")
    assert delta <= 1, (width, delta)


def save(page, button, path):
    with page.expect_download() as d:
        page.click("#" + button)
    d.value.save_as(path)
    assert path.is_file()
    d.value.delete()
    return path.read_text(encoding="utf-8")


def run(browser, lang, folder, source):
    errors = []
    context = browser.new_context(offline=True, viewport={"width": 1220, "height": 926})
    context.add_init_script(
        """window.violations=[];window.addEventListener("securitypolicyviolation",e=>window.violations.push([e.violatedDirective,e.blockedURI]));"""
    )
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: (
            errors.append("Network request")
            if r.url.startswith(("http://", "https://"))
            else None
        ),
    )
    page.set_default_timeout(9000)
    page.goto((source / lang / "index.html").resolve().as_uri())
    wait(
        page,
        "document.querySelectorAll('video').length===2 && [...document.querySelectorAll('video')].every(v=>!v.seeking && v.currentTime>1.45 && v.readyState>=2)",
        "preview",
    )
    click = page.click
    val = page.input_value
    txt = page.inner_text
    attr = page.get_attribute
    assert len(page.locator("#rows button").all()) == 4
    assert attr("#stateTag", "data-state") == "lost"
    for width in [320, 390, 705, 768, 900, 941, 1060, 1366]:
        viewport(page, width)
    click("#play")
    wait(
        page,
        "[...document.querySelectorAll('video')].every(v=>!v.paused && v.currentTime>0.12 && v.currentTime<1.56)",
        "simultaneous play",
    )
    click("#play")
    wait(page, "[...document.querySelectorAll('video')].every(v=>v.paused)", "pause")
    assert (
        page.evaluate(
            "Math.abs(document.querySelectorAll('video')[0].currentTime-document.querySelectorAll('video')[1].currentTime)"
        )
        < 0.25
    )
    page.locator("#seek").evaluate(
        """el=>{ el.value='0.72'; el.dispatchEvent(new Event('input')) }"""
    )
    click("#nextStep")
    wait(
        page,
        "[...document.querySelectorAll('video')].every(v=>Math.abs(v.currentTime-.82)<.044 && !v.seeking)",
        "elapsed seek",
    )
    click("#prevStep")
    click(".panelTail button")
    assert page.locator("#panes.singleVideo .pane:visible").count() == 1
    click(".panelTail button:visible")
    assert page.locator("#panes .pane:visible").count() == 2
    click("#rows button:nth-child(2)")
    assert attr("#stateTag", "data-state") == "gained"
    page.select_option("#filter", "lost")
    assert page.locator("#rows button").count() == 1
    click("#checkAll")
    wait(
        page,
        "document.querySelector('#coverage').innerText.includes('8 first frames') || document.querySelector('#coverage').innerText.includes('已读首帧 8')",
        "eight clips",
    )
    click("#open")
    for width in [320, 390, 1024]:
        viewport(page, width)
    assert page.is_disabled("#folderB")

    def choose(kind, side, files):
        page.set_input_files("#input" + kind + side, files)

    choose("folder", "A", folder / "A")
    wait(
        page,
        "document.querySelector('#filter').value==='fail' && document.querySelectorAll('video').length===1 && !document.querySelector('#play').disabled",
        "folder A",
    )
    assert page.locator("#rows button").count() == 2
    assert not page.is_disabled("#folderB")
    click('[data-verdict="matches"]')
    wait(
        page,
        "!document.querySelector('#save').disabled && document.querySelector('[aria-pressed=true][data-verdict=matches]')!==null",
        "mark A",
    )
    choose("folder", "B", folder / "B")
    wait(
        page,
        "document.querySelector('#filter').value==='lost' && document.querySelectorAll('video').length===2 && !document.querySelector('#play').disabled",
        "folder B",
    )
    assert not page.is_disabled("#save")
    assert (
        attr("#stateTag", "data-state") == "lost"
        and page.locator("#rows button").count() == 1
    )
    assert "puck_0" in txt("#meta")
    page.locator("#seek").evaluate(
        """el=>{ el.value='1.36'; el.dispatchEvent(new Event('input')) }"""
    )
    wait(
        page,
        "[...document.querySelectorAll('video')].every(v=>v.currentTime>1.31 && !v.seeking)",
        "both seek",
    )
    click('#checks article:last-child [data-verdict="dispute"]')
    wait(
        page,
        "document.querySelector('[aria-pressed=true][data-verdict=dispute]')!==null && !document.querySelector('#save').disabled",
        "mark B",
    )
    saved = folder / "saved.json"
    report = save(page, "save", saved)
    assert "puck" not in report and ".mp4" not in report and str(folder) not in report
    marks = json.loads(report)["marks"]
    assert len(marks) == 2
    item = next(r for r in marks if r["label"] == "dispute")
    media = Path("videos/puck_0/eval_episode_0.mp4")
    assert abs(item["time"] - 1360) < 44
    assert (
        item["video"] == hashlib.sha256((folder / "B" / media).read_bytes()).hexdigest()
    )
    assert (
        item["report"]
        == hashlib.sha256((folder / "B" / "eval_info.json").read_bytes()).hexdigest()
    )
    summary = save(page, "table", folder / "list.tsv")
    packed = folder / "picked.zip"
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            str(BASE / "collect.py"),
            str(folder / "list.tsv"),
            "--a",
            str(folder / "A"),
            "--b",
            str(folder / "B"),
            "--write",
            str(packed),
        ],
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout.decode().splitlines()[0])["found"] == 2
    with zipfile.ZipFile(packed) as z:
        assert set(z.namelist()) == {
            k + "/" + f for k in "AB" for f in ["eval_info.json", media.as_posix()]
        }
        assert all((folder / f).read_bytes() == z.read(f) for f in z.namelist())
        z.extractall(folder / "picked")
    assert (
        len(summary.strip().splitlines()) == 3
        and "dispute" in summary
        and str(folder) not in summary
        and "puck_0" in summary
    )
    click("#swap")
    assert val("#filter") == "lost" and "puck_1" in txt("#meta")
    page.select_option("#filter", "gained")
    assert "puck_0" in txt("#meta")
    wait(
        page,
        "!document.querySelector('#play').disabled && document.querySelector('#checks article:first-child [aria-pressed=true][data-verdict=dispute]')!==null",
        "swap keeps mark",
    )
    click(".at")
    wait(
        page,
        "[...document.querySelectorAll('video')].every(v=>Math.abs(v.currentTime-1.36)<.044)",
        "recall",
    )
    click("#clear")
    assert not page.is_visible("#desk") and not page.locator("video").count()
    choose("folder", "A", folder / "A")
    wait(page, "document.querySelector('#filter').value==='fail'", "reload A")
    choose("folder", "B", folder / "B")
    wait(page, "document.querySelector('#filter').value==='lost'", "reload B")
    page.set_input_files("#restore", saved)
    wait(
        page,
        "document.querySelector('#marked').innerText.startsWith('2') && document.querySelector('.at')!==null",
        "restore two",
    )
    click("#clear")
    alt = folder / "replaced"
    shutil.copytree(folder / "B", alt)
    shutil.copyfile(folder / "A" / media, alt / media)
    choose("folder", "A", alt)
    wait(
        page,
        "!document.querySelector('#play').disabled && !document.querySelector('#desk').hidden",
        "changed clip",
    )
    page.set_input_files("#restore", saved)
    wait(
        page,
        "document.querySelector('#status').dataset.error==='true' && !document.querySelector('#load').disabled",
        "reject wrong clip",
    )
    assert page.is_disabled("#save") and not page.locator(".at").count()
    diff = folder / "renamed"
    shutil.copytree(folder / "B", diff)
    p = diff / "eval_info.json"
    p.write_bytes(p.read_bytes() + b" ")
    choose("folder", "A", diff)
    wait(
        page,
        "document.querySelector('#status').dataset.error==='false' && !document.querySelector('#play').disabled",
        "byte change",
    )
    page.set_input_files("#restore", saved)
    wait(
        page,
        "document.querySelector('#status').dataset.error==='true' && !document.querySelector('#load').disabled",
        "reject changed report",
    )
    assert page.is_disabled("#save")
    choose("folder", "A", folder / "picked/A")
    wait(
        page,
        "document.querySelector('#status').dataset.error==='false' && !document.querySelector('#desk').hidden",
        "small A",
    )
    choose("folder", "B", folder / "picked/B")
    wait(
        page,
        "document.querySelector('#filter').value==='lost' && !document.querySelector('#play').disabled && document.querySelectorAll('video').length===2",
        "reopen filtered ZIP",
    )
    assert "puck_0" in txt("#meta") and page.locator("#rows button").count() == 1
    page.select_option("#filter", "incomplete")
    assert page.locator("#rows button").count() == 3
    page.click("#jumpRemote")
    assert page.locator("#remote").get_attribute("open") is not None
    # A correct video with the wrong task folder name must not stand in for a missing one.
    new = folder / "partial"
    shutil.copytree(folder / "B", new)
    (new / media).unlink()
    (new / "videos/puck_3/eval_episode_0.mp4").write_bytes(b"not a media file")
    choose("folder", "A", new)
    wait(
        page,
        "document.querySelector('#coverage').innerText.includes('3 files') || document.querySelector('#coverage').innerText.includes('匹配 3')",
        "partial files",
    )
    page.select_option("#filter", "incomplete")
    assert page.locator("video").count() == 0 and "puck_0" in txt("#task")
    click("#checkAll")
    wait(
        page,
        "document.querySelector('#coverage').innerText.includes('1 unreadable') || document.querySelector('#coverage').innerText.includes('1 个无法读取')",
        "broken clip",
        28,
    )
    wait(
        page, "document.querySelector('#filter [value=unread]')!==null", "unread filter"
    )
    page.select_option("#filter", "unread")
    assert "puck_3" in txt("#task")
    # A rejected file keeps the previous input.
    bad = folder / "bad.json"
    bad.write_text('{"invalid"', encoding="utf8")
    choose("report", "A", bad)
    wait(
        page,
        "document.querySelector('#status').dataset.error==='true'",
        "invalid report",
    )
    assert "puck_3" in txt("#task")
    choose("report", "A", folder / "A" / "eval_info.json")
    wait(
        page,
        "document.querySelector('#filter').value==='fail' && !document.querySelector('video')",
        "report only",
    )
    assert not page.locator("video").count()
    assert "eval_episode_0.mp4" in txt("#meta")
    partial = json.loads((folder / "A" / "eval_info.json").read_text(encoding="utf8"))
    partial["per_task"][1]["metrics"]["video_paths"] = []
    sparse = folder / "sparse.json"
    sparse.write_text(json.dumps(partial), encoding="utf8")
    choose("report", "A", sparse)
    wait(
        page,
        "!document.querySelector('#pathFilter').hidden && document.querySelector('#linkedTotal').textContent==='(1/2)'",
        "partial coverage in A",
    )
    viewport(page, 320)
    assert page.locator("#rows button").count() == 2
    page.check("#linked")
    assert page.locator("#rows button").count() == 1 and "puck_3" in txt("#task")
    one = save(page, "table", folder / "sparse.tsv")
    assert len(one.splitlines()) == 2 and "videos/puck_3/" in one
    viewport(page, 1150)
    choose("report", "B", folder / "B" / "eval_info.json")
    wait(
        page,
        "!document.querySelector('#linked').checked && document.querySelector('#filter').value==='lost'",
        "reset coverage filter",
    )
    page.select_option("#filter", "gained")
    page.check("#linked")
    assert page.locator("#rows button").count() == 0 and page.is_disabled("#table")
    page.select_option("#filter", "all")
    assert page.locator("#rows button").count() == 3
    six = save(page, "table", folder / "partial-pairs.tsv")
    assert len(six.splitlines()) == 7 and "puck_1" not in six
    click("#dots button:nth-child(2)")
    assert "libero_spatial_1/eval_episode_1.mp4" in txt("#pathHint")
    click("#demo")
    wait(
        page,
        "document.querySelectorAll('#panes video').length===2 && !document.querySelector('#play').disabled",
        "demo again",
    )
    click("#open")
    click("#clear")
    assert not page.locator("video").count()
    assert not errors, errors[:3]
    assert page.evaluate("window.violations") == [], page.evaluate("window.violations")
    assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
    context.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--channel",
        choices=("chrome", "chromium", "firefox", "webkit"),
        default="chromium",
    )
    p.add_argument("--pages", type=Path, default=BASE)
    args = p.parse_args()
    archive = BASE / "demo/runs.zip"
    assert (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        == "a91a2f714d83e182e5b5fc3df6d2a40fc55c545b8d40a80cfeec5350c8729ff0"
    )
    with sync_playwright() as pw:
        br = (
            pw.chromium.launch(channel="chrome")
            if args.channel == "chrome"
            else getattr(pw, args.channel).launch()
        )
        try:
            for lang in ["", "zh"]:
                with tempfile.TemporaryDirectory() as temp:
                    folder = Path(temp)
                    with zipfile.ZipFile(archive) as z:
                        z.extractall(folder)
                    run(br, lang, folder, args.pages)
                    print(
                        args.channel,
                        lang or "en",
                        "offline scenarios passed",
                        flush=True,
                    )
        finally:
            br.close()


if __name__ == "__main__":
    main()
