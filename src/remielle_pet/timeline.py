from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from PIL import Image


@dataclass(frozen=True)
class TimedFrame:
    image: Image.Image
    duration_ms: int

    def __post_init__(self) -> None:
        if self.duration_ms <= 0:
            raise ValueError("Frame duration must be positive")


def decode_gif(path: Path) -> list[TimedFrame]:
    frames: list[TimedFrame] = []
    with Image.open(path) as gif:
        for frame_index in range(getattr(gif, "n_frames", 1)):
            gif.seek(frame_index)
            duration = int(gif.info.get("duration", 100))
            if duration <= 0:
                duration = 100
            frames.append(TimedFrame(gif.convert("RGBA").copy(), duration))

    if not frames:
        raise ValueError(f"GIF has no frames: {path}")
    return frames


def frame_at_time(frames: Sequence[TimedFrame], elapsed_ms: float) -> Image.Image:
    cursor = 0
    for frame in frames:
        cursor += frame.duration_ms
        if elapsed_ms < cursor:
            return frame.image
    return frames[-1].image


def sample_loop(frames: Sequence[TimedFrame], count: int) -> list[Image.Image]:
    if not frames:
        raise ValueError("Cannot sample an empty animation")
    if count <= 0:
        raise ValueError("Sample count must be positive")

    total_duration = sum(frame.duration_ms for frame in frames)
    return [
        frame_at_time(frames, total_duration * index / count).copy()
        for index in range(count)
    ]


def zero_transparent_rgb(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    red, green, blue, alpha = rgba.split()
    visible = alpha.point(lambda value: 255 if value else 0)
    zero = Image.new("L", rgba.size, 0)
    return Image.merge("RGBA", (
        Image.composite(red, zero, visible),
        Image.composite(green, zero, visible),
        Image.composite(blue, zero, visible),
        alpha,
    ))


def fit_to_cell(
    frame: Image.Image,
    cell_size: tuple[int, int] = (192, 208),
    padding: int = 4,
) -> Image.Image:
    cell_width, cell_height = cell_size
    if padding < 0 or padding * 2 >= min(cell_size):
        raise ValueError("Padding must leave a positive drawing area")

    source = frame.convert("RGBA")
    available_width = cell_width - padding * 2
    available_height = cell_height - padding * 2
    scale = min(available_width / source.width, available_height / source.height)
    resized_size = (
        max(1, round(source.width * scale)),
        max(1, round(source.height * scale)),
    )
    resized = source.resize(resized_size, Image.Resampling.LANCZOS)

    cell = Image.new("RGBA", cell_size, (0, 0, 0, 0))
    x = (cell_width - resized.width) // 2
    y = cell_height - padding - resized.height
    cell.alpha_composite(resized, (x, y))
    return zero_transparent_rgb(cell)
