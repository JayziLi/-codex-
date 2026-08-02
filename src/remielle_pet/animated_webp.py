from __future__ import annotations

from dataclasses import dataclass
from itertools import chain
import os
from pathlib import Path
from typing import Iterable

from PIL import Image, _webp

from .timeline import zero_transparent_rgb


@dataclass(frozen=True)
class AnimationMetadata:
    frame_count: int
    total_duration_ms: int
    loop: int
    size: tuple[int, int]
    file_size_bytes: int
    frame_durations_ms: tuple[int, ...]


def write_lossless_animation(
    frames: Iterable[Image.Image],
    output: Path,
    duration_ms: int,
    loop: int = 0,
    method: int = 6,
) -> AnimationMetadata:
    if duration_ms <= 0:
        raise ValueError("Animation frame duration must be positive")
    if not 0 <= method <= 6:
        raise ValueError("WebP method must be between 0 and 6")

    iterator = iter(frames)
    try:
        first = next(iterator)
    except StopIteration as error:
        raise ValueError("Animated WebP requires at least one frame") from error

    size = first.size
    encoder = _webp.WebPAnimEncoder(
        size,
        0,
        loop,
        True,
        9,
        17,
        False,
        False,
    )
    timestamp = 0
    frame_count = 0
    for image in chain((first,), iterator):
        if image.size != size:
            raise ValueError("Animated WebP frames must share one size")
        rgba = zero_transparent_rgb(image)
        encoder.add(rgba.getim(), timestamp, True, 100, 100, method)
        timestamp += duration_ms
        frame_count += 1

    encoder.add(None, timestamp, True, 100, 100, 0)
    encoded = encoder.assemble("", "", "")
    if encoded is None:
        raise OSError("Animated WebP encoder returned no data")

    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_name(f"{output.name}.installing")
    staging.write_bytes(encoded)
    os.replace(staging, output)
    return inspect_animation(output)


def inspect_animation(path: Path) -> AnimationMetadata:
    durations: list[int] = []
    with Image.open(path) as animation:
        frame_count = int(getattr(animation, "n_frames", 1))
        size = animation.size
        loop = int(animation.info.get("loop", 0))
        for frame_index in range(frame_count):
            animation.seek(frame_index)
            animation.load()
            durations.append(int(animation.info.get("duration", 0)))

    return AnimationMetadata(
        frame_count=frame_count,
        total_duration_ms=sum(durations),
        loop=loop,
        size=size,
        file_size_bytes=path.stat().st_size,
        frame_durations_ms=tuple(durations),
    )
