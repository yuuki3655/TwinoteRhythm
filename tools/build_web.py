#!/usr/bin/env python3
"""Build a web player: the page, the emulator and one ROM, as a static site.

Usage: build_web.py ROM OUT_DIR [EXPANSION_DIR]

web/page.toml fills in the page. An expansion's page uses EXPANSION_DIR's
web/page.toml instead: without one it has no page, so that nothing is ever put
on a page that its owner didn't write one for (docs/web-player.md).
"""
import html
import pathlib
import re
import shutil
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
REQUIRED = {"title": str, "heading": str, "description": str, "notice": str}
OPTIONAL = {"subtitle": str, "banner": str, "download": bool, "files": dict}
RAW = {"notice", "banner"}             # these are HTML, the rest is text
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

DOWNLOAD = """<p><a id="download" href="{rom}" download>Download the ROM</a>
    ({size}) to play it offline in your own emulator or from a flash cartridge. It
    is for the Game Boy Color only (MBC5, with battery save). Results saved in
    this browser stay here.</p>"""


class PageError(Exception):
    pass


def load_page(folder: pathlib.Path) -> dict:
    path = folder / "web" / "page.toml"
    if not path.is_file():
        raise PageError(f"no {path}: this expansion has no web page (see docs/web-player.md)")
    page = tomllib.loads(path.read_text(encoding="utf-8"))
    for key, kind in REQUIRED.items():
        if not isinstance(page.get(key), kind) or not page[key]:
            raise PageError(f"{path}: {key} must be a {kind.__name__}")
    for key, value in page.items():
        if key in REQUIRED:
            continue
        if key not in OPTIONAL:
            raise PageError(f"{path}: unknown key {key}")
        if not isinstance(value, OPTIONAL[key]):
            raise PageError(f"{path}: {key} must be a {OPTIONAL[key].__name__}")
    return page


def extra_files(page: dict, folder: pathlib.Path) -> dict[str, pathlib.Path]:
    """The page's own files (licenses): published name -> file in `folder`."""
    files = {}
    for name, source in page.get("files", {}).items():
        path = (folder / source).resolve()
        if not NAME.fullmatch(name):
            raise PageError(f"files: bad name {name}")
        if not path.is_relative_to(folder.resolve()) or not path.is_file():
            raise PageError(f"files: no file {source} in {folder}")
        files[name] = path
    return files


def render(page: dict, rom: pathlib.Path) -> str:
    values = {k: v if k in RAW else html.escape(v) for k, v in page.items() if isinstance(v, str)}
    values["rom"] = rom.name
    values.setdefault("subtitle", "")
    values["banner"] = f'<p id="banner">{values["banner"]}</p>' if values.get("banner") else ""
    size = f"{rom.stat().st_size / 2**20:g} MB"
    values["download"] = DOWNLOAD.format(rom=rom.name, size=size) if page.get("download") else ""
    template = (WEB / "index.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], template)


def build(rom: pathlib.Path, out: pathlib.Path, folder: pathlib.Path) -> None:
    page = load_page(folder)
    vendor = WEB / "vendor" / "binjgb"
    files = {name: WEB / name for name in ("style.css", "player.js")}
    files |= {"binjgb.wasm": vendor / "binjgb.wasm", "binjgb-LICENSE.txt": vendor / "LICENSE",
              "LICENSE.txt": ROOT / "LICENSE", rom.name: rom}
    for name, path in extra_files(page, folder).items():
        if name in files or name in ("index.html", "emulator-worklet.js"):
            raise PageError(f"files: {name} is already part of the page")
        files[name] = path
    text = render(page, rom)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name, path in files.items():
        shutil.copyfile(path, out / name)
    (out / "index.html").write_text(text, encoding="utf-8")
    # the worklet can't load scripts of its own: the emulator goes in front
    worklet = (vendor / "binjgb.js").read_bytes() + (WEB / "emulator-worklet.js").read_bytes()
    (out / "emulator-worklet.js").write_bytes(worklet)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    rom, out = map(pathlib.Path, argv[:2])
    folder = pathlib.Path(argv[2]) if len(argv) == 3 else ROOT
    try:
        build(rom, out, folder)
    except PageError as e:
        print(f"build_web: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
