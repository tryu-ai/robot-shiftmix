"""Open the download without a server. Read every recording in both languages."""

import json
from pathlib import Path
import sys
import tempfile
import zipfile
from playwright.sync_api import sync_playwright
from browser import ROOT, controls, files, wait, fitting


def run(context, path):
    p = context.new_page()
    p.set_default_timeout(8000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)[:140]))
    p.on(
        "request",
        lambda r: (
            errors.append(r.url[:112])
            if r.url.startswith(("http:", "https:", "ws:", "wss:"))
            else None
        ),
    )
    p.goto(path.as_uri())
    wait(p, "document.querySelector('#a-count').textContent==='87'")
    assert not p.locator("#kit").count()
    controls(p)
    fitting(p)
    png = files(p)
    result = p.evaluate("""async()=>{
      let count=0,holds=0;
      for(let k=0;k<100;k++){
        if(!embedded(k))throw Error('Missing');
        const d=await getTrack(k);
        for(let i=0;i<961;i++){
          const a=pose(d,i,0),b=pose(d,i,150);
          if(a.x!==185+dx(i)||a.y!==327+dy(i)||b.step!==d.n[i])throw Error('Fail');
          if(levels[k*961+i]===3)holds++;
          count++;
        }
      }
      return [count,holds,tapeMemo.size]
    }""")
    assert result == [96100, 4124, 5], result
    p.locator("#choose").select_option("72")
    wait(p, "document.querySelector('#pane-a .number').textContent==='#72'")
    p.locator("#lang").click()
    wait(p, "document.querySelector('#pane-a .number').textContent==='#72'")
    assert p.url.split("#")[0] != path.as_uri()
    p.close()
    assert not errors, errors[:2]
    return dict(
        language=path.stem.split("-")[-1],
        widths=10,
        records=result[0],
        passes=result[1],
        png=png,
        external=0,
    )


def main():
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t)
        with zipfile.ZipFile(ROOT / "classroom.zip") as z:
            assert not z.comment and z.testzip() is None
            assert z.namelist() == [
                "sideways/" + k
                for k in ("sideways-en.html", "sideways-zh.html", "NOTICE", "LICENSE")
            ]
            for s in z.infolist():
                assert s.external_attr >> 16 == 0o100644
                assert not s.extra and not s.comment
            z.extractall(folder)
        for name in ("LICENSE", "NOTICE"):
            assert (folder / "sideways" / name).read_bytes() == (
                ROOT / name
            ).read_bytes()
        devices = sys.argv[1:] or ["chrome", "firefox", "webkit"]
        summary = []
        with sync_playwright() as pw:
            for key in devices:
                b = (
                    pw.chromium.launch(channel="chrome")
                    if key == "chrome"
                    else getattr(pw, key).launch()
                )
                try:
                    for suffix in ("en", "zh"):
                        context = b.new_context(
                            offline=True, viewport={"width": 1150, "height": 920}
                        )
                        try:
                            v = run(
                                context,
                                folder / "sideways" / ("sideways-" + suffix + ".html"),
                            )
                            summary.append(dict(browser=key, version=b.version, **v))
                        finally:
                            context.close()
                finally:
                    b.close()
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    main()
