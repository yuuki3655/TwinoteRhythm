"""The generated graphics in src/play/ are up to date with gfx/make_gfx.py."""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_generated_graphics_up_to_date(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "gfx" / "make_gfx.py"), str(tmp_path)],
                   check=True, capture_output=True)
    for name in ("gfx.inc", "gfx_data.asm"):
        assert (tmp_path / name).read_text() == (ROOT / "src" / "play" / name).read_text(), \
            f"src/play/{name} is stale: run python3 gfx/make_gfx.py"
