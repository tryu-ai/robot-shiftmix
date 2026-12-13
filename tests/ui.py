"""Headless acceptance checks. Use Playwright with a local Chrome."""

from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
example = (ROOT / "data/armnet.csv").read_text()
header = example.splitlines()[0] + "\n"


def test(p, width):
    def text(s):
        return p.locator("#" + s).inner_text()

    def click(s):
        return p.locator("#" + s).click()

    def check():
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), width

    def upload(body):
        p.locator("#file").set_input_files(
            {"name": "test.csv", "mimeType": "text/csv", "buffer": body.encode()}
        )

    p.goto((ROOT / "index.html").as_uri() + "#zh")
    assert (
        text("winner") == "π0.5"
        and text("winRate") == "47.7%"
        and text("combo") == "56.1%"
    )
    assert p.locator("td.hot").count() == 84
    check()
    p.locator('button[data-key="door"]').click()
    assert text("winner") == "Diffusion Policy" and text("winRate") == "73.3%"
    check()
    p.locator("button[data-key=clip]").click()
    assert text("winRate") == "0.0%" and "7" in text("winner")
    p.locator("button[data-key=transfer]").click()
    assert text("winRate") == "86.2%"
    check()
    click("equal")
    p.locator('button[aria-label="开粉色灯门 Diffusion Policy 22/30"]').click()
    assert "22/30" in text("detail")
    p.locator("#right").select_option("π0.5")
    assert "不同" in text("pairtag")
    click("optPair")
    p.locator("#evidence summary").click()
    assert "55.47" in text("splitTable")
    click("partial")
    assert "54.88" not in text("splitTable")
    click("lang")
    assert p.locator("html").get_attribute("lang") == "en"
    check()
    p.locator("#wage").fill("-3")
    assert p.locator("#dump").is_disabled()
    click("resetCost")
    click("enter")
    upload(header + "X,A,3,2,1,60\n")
    p.locator("#msg:not(:empty)").wait_for(state="visible")
    upload(header + "X,A,3,2,1,60\nX,B,9,1,0,125\n")
    p.locator("#modal").wait_for(state="hidden")
    assert text("winner") == "B" and text("winRate") == "90.0%"
    assert not p.locator("#evidence").is_visible()
    p.locator(".workline input[type=number]").fill("0")
    assert p.locator("#dump").is_disabled() and text("winner") == "—"
    p.locator(".workline input[type=number]").fill("2")
    assert "1.00" not in text("winRate")
    click("partial")
    assert text("winRate") == "100.0%"
    check()
    with p.expect_download() as got:
        click("dump")
    report = got.value.path().read_text()
    assert (
        "B | 100.0%" in report
        and "User supplied aggregates" in report
        and "Armnet" not in report
    )
    click("restore")
    with p.expect_download() as got:
        click("example")
    contents = got.value.path().read_text()
    assert len(contents.splitlines()) == 85
    click("enter")
    upload(contents)
    p.locator("#modal").wait_for(state="hidden")
    assert text("winRate") == "47.7%"
    check()


if __name__ == "__main__":
    errors = []
    calls = []
    with sync_playwright() as runner:
        b = runner.chromium.launch(channel="chrome", headless=True)
        for w in (1320, 765, 390, 320):
            p = b.new_page(
                viewport={"width": w, "height": 900}, locale="en-US", offline=True
            )
            p.set_default_timeout(3500)
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on(
                "request",
                lambda r: calls.append(r.url) if r.url.startswith("http") else None,
            )
            test(p, w)
            p.close()
            print(w, "OK", flush=True)
        b.close()
    assert not errors, errors
    assert not calls, calls
