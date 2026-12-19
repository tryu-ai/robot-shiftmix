"""Build a small bilingual player with four embedded runs, or a fully offline edition."""

import argparse
import base64
import hashlib
import json
import re
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import quote

from src.words import rows

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
GEOMETRY = {
    "chain": '<path d="m10 14 4-4M8 10l-3 3a4 4 0 0 0 6 6l3-3M16 14l3-3a4 4 0 0 0-6-6l-3 3"/>',
    "down": '<path d="m6 9 6 6 6-6"/>',
    "arrow": '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
    "playicon": '<path fill="currentColor" stroke="none" d="M6 3.5 21 12 6 20.5z"/>',
    "pause": '<path d="M8 5v14m8-14v14" stroke-width="4"/>',
    "reseticon": '<path d="M4 5v5h5m-5 0a8.3 8.3 0 1 1 1 6"/>',
    "logo": '<g stroke="none" transform="rotate(-12 12 12)"><path fill="#fb6732" d="M3 3h18v5H3z"/><path fill="#124940" d="M6 10h12v4H6zm4 6h4v5h-4z"/></g>',
}


def svg(v):
    return (
        '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        + v
        + "</svg>"
    )


def js(v):
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False).replace(
        "</", r"<\/"
    )


def validate(root, manifest):
    raw = json.loads(manifest.read_text())
    assert len(raw["tapes"]) == 100
    end = json.loads((manifest.parent / "finish.json").read_text())
    assert len(end["n_targets"]) == 100 and end["modes"] == [
        "as_recorded",
        "one_more",
        "to_150",
    ]
    book = dict(
        levels=raw["levels"], tapes=[], finish={k: end[k] for k in ("bytes", "sha256")}
    )
    for i, row in enumerate(raw["tapes"]):
        assert row["k"] == i and row["max_error"] < 1.0e-11
        (x, y), (r, b) = row["bounds"]
        w = int(max(r - x, b - y) + 26)
        box = [round((x + r - w) / 2), round((y + b - w) / 2), w]
        assert min(x - box[0], y - box[1], box[0] + w - r, box[1] + w - b) > 10
        book["tapes"].append(dict(bytes=row["bytes"], sha256=row["sha256"], box=box))
    return book


def obtain(path, meta):
    data = path.read_bytes()
    if len(data) != meta["bytes"] or hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError(path.name)
    return data


def pack(book, path, offline):
    levels = obtain(path / "levels.bin", book["levels"])
    out = {
        "scores": base64.b64encode(levels).decode("ascii"),
        "finish": base64.b64encode(obtain(path / "finish.bin", book["finish"])).decode(
            "ascii"
        ),
    }
    for i, row in enumerate(book["tapes"]):
        data = obtain(path / f"{i:02}.bin", row)
        if offline or i in (0, 1, 50, 65, 86):
            out[i] = base64.b64encode(data).decode("ascii")
    return out


def pane(i, tr):
    attrs = (
        'tabindex="0" role="group" aria-label="' + tr["drag"] + '"'
        if i == "b"
        else 'role="img" aria-label="' + tr["scene"] + '"'
    )
    return f"""
 <div class="frame" id="pane-{i}">
 <div class="dial">
  <div class="pos">
  <span class="tag">{i.upper()}</span>
  <div class="where"><b id="{i}-label"></b><span id="{i}-xy"></span></div>
  </div>
  <div class="count"><span id="{i}-count">—</span><span class="per"> / 100</span></div>
 </div>
 <div class="mat"><canvas id="{i}" width="770" height="770" {attrs}></canvas></div>
 <div class="current"><span class="number">#00</span><span class="current-name">{tr["what"]}</span><span id="{i}-cov">—</span><span class="held" id="{i}-held"></span><button type="button" class="best" id="{i}-peak"><span>{tr["best"]}</span> <b id="{i}-top"></b></button></div>
 </div>"""


def language(z, offline):
    d = {k: v[z] for k, v in rows.items()}
    d.update({k: svg(v) for k, v in GEOMETRY.items()})
    d["icon"] = quote(
        d["logo"].replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" '), safe=""
    )
    d["panes"] = "".join(pane(i, d) for i in "ab")
    d["groups"] = "".join(
        f'<span class="out-{k}"><i></i>{d[key]} <b id="stat-{k}">0</b></span>'
        for k, key in [(3, "both"), (1, "as"), (2, "bs"), (0, "none")]
    )
    d["lang"] = "zh-Hans" if z else "en"
    d["home"] = "#zh" if z else "#en"
    d["language"] = rows["language"][z]
    d["otherlang"] = "en" if z else "zh-Hans"
    d["other"] = (
        ("../index.html" if z else "zh/index.html")
        if not offline
        else ("sideways-en.html" if z else "sideways-zh.html")
    )
    d["root"] = "../" if z else "./"
    d["bool"] = "true" if z else "false"
    d["cover"] = "cover-zh.png" if z else "cover.png"
    d["credit"] = "\n\n".join(
        (HERE / k).read_text(encoding="utf-8").strip() for k in ("NOTICE", "LICENSE")
    )
    d["kit"] = (
        ""
        if offline
        else (
            '<a id="kit" href="'
            + d["root"]
            + 'classroom.zip" download>'
            + d["arrow"]
            + ("中英离线包 · 30.5 MB" if z else "Offline kit · 30.5 MB")
            + "</a>"
        )
    )
    assert "--" not in d["credit"]
    d["icons"] = js({"play": d["playicon"], "pause": d["pause"]})
    if offline:
        d["replicate"] = (
            "完整离线文件内置全部回放。"
            if z
            else "This file contains all 100 replays. "
        ) + d["replicate"][d["replicate"].index("<a ") :]
    return d


def page(z, out, book, embedded, offline):
    v = language(z, offline)
    v["css"] = (SRC / "screen.css").read_text()
    v["code"] = "\n".join(
        (SRC / (k + ".js")).read_text() for k in ("load", "board", "export", "main")
    )
    v["book"] = js(book)
    v["embedded"] = js(embedded)
    tpl = (SRC / "page.template").read_text()
    text = re.sub(r"\{\{([a-z]+)\}\}", lambda m: v[m[1]], tpl)
    assert "{{" not in text and text.count("</script>") == 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(out.name, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())


def build(base, out, manifest, offline):
    book = validate(base, manifest)
    payload = pack(book, base, offline)
    for z in [0, 1]:
        name = (
            ("sideways-zh.html" if z else "sideways-en.html")
            if offline
            else ("zh/index.html" if z else "index.html")
        )
        page(z, out / name, book, payload, offline)


def classroom(base, out, manifest):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        td = Path(folder)
        build(base, td, manifest, True)
        path = out / "classroom.zip"
        with zipfile.ZipFile(path, "w") as z:
            for k in ("sideways-en.html", "sideways-zh.html", "NOTICE", "LICENSE"):
                f = td / k if k.endswith(".html") else HERE / k
                info = zipfile.ZipInfo("sideways/" + k, (2026, 12, 19, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                info.create_system = 3
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, f.read_bytes(), compresslevel=6)
        print(
            path.name,
            path.stat().st_size,
            hashlib.sha256(path.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--takes", type=Path, default=HERE / "takes")
    p.add_argument("--manifest", type=Path, default=HERE / "study" / "tracks.json")
    p.add_argument("--out", type=Path)
    p.add_argument("--offline", action="store_true")
    p.add_argument(
        "--classroom",
        action="store_true",
        help="also write the two offline pages in a zip file",
    )
    opt = p.parse_args()
    if opt.offline and opt.classroom:
        p.error("choose --offline or --classroom")
    if not __debug__:
        raise ValueError("enable assertions")
    build(
        opt.takes,
        opt.out or (HERE / "offline" if opt.offline else HERE),
        opt.manifest,
        opt.offline,
    )
    if opt.classroom:
        classroom(opt.takes, opt.out or HERE, opt.manifest)
