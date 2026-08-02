from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import time

from PIL import Image


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from remielle_pet.animated_webp import inspect_animation, write_lossless_animation  # noqa: E402
from remielle_pet.spec import ATLAS_SIZE, CELL_HEIGHT, CELL_WIDTH  # noqa: E402


def _find_edge() -> Path:
    candidates = (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    discovered = shutil.which("msedge")
    if discovered:
        return Path(discovered)
    raise FileNotFoundError("Microsoft Edge was not found for the Chromium probe")


def _probe_frame(color: tuple[int, int, int, int]) -> Image.Image:
    atlas = Image.new("RGBA", ATLAS_SIZE, (0, 0, 0, 0))
    cell = Image.new("RGBA", (CELL_WIDTH, CELL_HEIGHT), color)
    atlas.alpha_composite(cell, (0, 0))
    return atlas


def _capture(edge: Path, page: Path, output: Path, budget_ms: int) -> None:
    output = output.resolve()
    profile = (output.parent / f"edge-profile-{budget_ms}").resolve()
    command = [
        str(edge),
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--run-all-compositor-stages-before-draw",
        f"--user-data-dir={profile}",
        f"--window-size={CELL_WIDTH},{CELL_HEIGHT}",
        f"--virtual-time-budget={budget_ms}",
        f"--screenshot={output}",
        page.resolve().as_uri(),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    deadline = time.monotonic() + 10
    while not output.is_file() and time.monotonic() < deadline:
        time.sleep(0.05)
    if result.returncode not in (0, None) or not output.is_file():
        details = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Chromium screenshot failed: {details}")


def run_probe(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    animation_path = output_dir / "probe.webp"
    write_lossless_animation(
        iter((_probe_frame((255, 0, 0, 255)), _probe_frame((0, 0, 255, 255)))),
        animation_path,
        duration_ms=200,
    )
    metadata = inspect_animation(animation_path)
    if metadata.frame_count != 2 or metadata.size != ATLAS_SIZE:
        raise RuntimeError(f"Animated WebP metadata probe failed: {metadata}")

    page = output_dir / "probe.html"
    page.write_text(
        "<!doctype html><meta charset='utf-8'>"
        "<style>html,body{margin:0;width:192px;height:208px;overflow:hidden}"
        "#pet{width:192px;height:208px;background-image:url('probe.webp');"
        "background-size:800% 900%;background-position:0 0;background-repeat:no-repeat}</style>"
        "<div id='pet'></div>",
        encoding="utf-8",
    )

    edge = _find_edge()
    screenshot = output_dir / "probe-css-background.png"
    _capture(edge, page, screenshot, 280)

    with Image.open(screenshot) as capture:
        point = (CELL_WIDTH // 2, CELL_HEIGHT // 2)
        rendered_color = capture.convert("RGB").getpixel(point)
    if rendered_color != (255, 0, 0):
        raise RuntimeError(
            "Chromium did not render the first animated WebP frame as a CSS background "
            f"({rendered_color})"
        )
    print("PROBE_OK frames=2 css_background_rendered=true")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Probe animated WebP CSS support.")
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    run_probe(parse_args().output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
