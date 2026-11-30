"""The generated scene graphics in src/scene/ are up to date with
gfx/scene/make_scene_gfx.py."""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_generated_scene_graphics_up_to_date(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "gfx" / "scene" / "make_scene_gfx.py"), str(tmp_path)],
                   check=True, capture_output=True)
    for name in ("scene_gfx.inc", "scene_gfx.asm"):
        assert (tmp_path / name).read_text() == (ROOT / "src" / "scene" / name).read_text(), \
            f"src/scene/{name} is stale: run python3 gfx/scene/make_scene_gfx.py"
