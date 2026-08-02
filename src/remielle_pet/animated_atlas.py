from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
from typing import Iterator, Sequence

from PIL import Image, ImageDraw

from .animated_webp import inspect_animation
from .atlas import (
    checkerboard,
    load_mapping,
    to_preview_frame,
    transparent_rgb_residue_count,
)
from .motion import MotionConfig, iter_master_times, map_master_to_source_time
from .spec import (
    ATLAS_COLUMNS,
    ATLAS_ROWS,
    ATLAS_SIZE,
    CELL_HEIGHT,
    CELL_WIDTH,
    ROW_SPECS,
    RowSpec,
)
from .timeline import (
    TimedFrame,
    decode_gif,
    fit_to_cell,
    frame_at_time,
    zero_transparent_rgb,
)


@dataclass(frozen=True)
class MotionRow:
    spec: RowSpec
    source_name: str
    frames: tuple[TimedFrame, ...]
    source_duration_ms: int
    placeholder: bool


def prepare_motion_rows(
    source_dir: Path,
    mapping_path: Path,
) -> tuple[MotionRow, ...]:
    source_map, placeholders = load_mapping(mapping_path)
    cache: dict[str, tuple[TimedFrame, ...]] = {}
    rows: list[MotionRow] = []

    for spec in ROW_SPECS:
        source_name = source_map[spec.state]
        source_path = source_dir / source_name
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing source GIF for {spec.state}: {source_path}")
        if source_name not in cache:
            cache[source_name] = tuple(
                TimedFrame(fit_to_cell(frame.image), frame.duration_ms)
                for frame in decode_gif(source_path)
            )
        frames = cache[source_name]
        rows.append(MotionRow(
            spec=spec,
            source_name=source_name,
            frames=frames,
            source_duration_ms=sum(frame.duration_ms for frame in frames),
            placeholder=spec.state in placeholders,
        ))
    return tuple(rows)


def iter_animated_atlas_frames(
    rows: Sequence[MotionRow],
    config: MotionConfig,
    frame_duration_ms: int,
) -> Iterator[Image.Image]:
    expected_states = {row.state for row in ROW_SPECS}
    if {row.spec.state for row in rows} != expected_states:
        raise ValueError("Motion rows must contain exactly the Codex states")

    for elapsed_ms in iter_master_times(config.master_duration_ms, frame_duration_ms):
        atlas = Image.new("RGBA", ATLAS_SIZE, (0, 0, 0, 0))
        for row in rows:
            source_time = map_master_to_source_time(
                elapsed_ms,
                config.master_duration_ms,
                row.source_duration_ms,
                config.cycles_by_state[row.spec.state],
            )
            pose = frame_at_time(row.frames, source_time)
            for column in range(row.spec.frame_count):
                atlas.alpha_composite(
                    pose,
                    (column * CELL_WIDTH, row.spec.index * CELL_HEIGHT),
                )
        yield zero_transparent_rgb(atlas)


def _crop_cell(image: Image.Image, row: int, column: int) -> Image.Image:
    return image.crop((
        column * CELL_WIDTH,
        row * CELL_HEIGHT,
        (column + 1) * CELL_WIDTH,
        (row + 1) * CELL_HEIGHT,
    ))


def validate_animated_atlas(
    path: Path,
    rows: Sequence[MotionRow],
    expected_master_duration_ms: int,
    expected_frame_duration_ms: int,
) -> dict[str, object]:
    errors: list[str] = []
    metadata = inspect_animation(path)
    expected_frame_count = expected_master_duration_ms // expected_frame_duration_ms
    if metadata.size != ATLAS_SIZE:
        errors.append(f"atlas-size:{metadata.size}")
    if metadata.frame_count != expected_frame_count:
        errors.append(f"frame-count:{metadata.frame_count}:{expected_frame_count}")
    if metadata.total_duration_ms != expected_master_duration_ms:
        errors.append(
            f"total-duration:{metadata.total_duration_ms}:{expected_master_duration_ms}"
        )
    if any(duration != expected_frame_duration_ms for duration in metadata.frame_durations_ms):
        errors.append("frame-duration-mismatch")

    residue_count = 0
    with Image.open(path) as animation:
        for frame_index in range(int(getattr(animation, "n_frames", 1))):
            animation.seek(frame_index)
            frame = animation.convert("RGBA")
            residue_count += transparent_rgb_residue_count(frame)
            for row in rows:
                first_used: Image.Image | None = None
                for column in range(ATLAS_COLUMNS):
                    cell = _crop_cell(frame, row.spec.index, column)
                    is_empty = cell.getchannel("A").getbbox() is None
                    if column < row.spec.frame_count:
                        if is_empty:
                            errors.append(
                                f"empty-used-cell:{frame_index}:{row.spec.state}:{column}"
                            )
                        elif first_used is None:
                            first_used = cell
                        elif cell.tobytes() != first_used.tobytes():
                            errors.append(
                                f"column-pose-mismatch:{frame_index}:{row.spec.state}:{column}"
                            )
                    elif not is_empty:
                        errors.append(
                            f"nonempty-unused-cell:{frame_index}:{row.spec.state}:{column}"
                        )

    if residue_count:
        errors.append(f"transparent-rgb-residue:{residue_count}")
    return {
        "ok": not errors,
        "errors": errors,
        "atlas_size": list(metadata.size),
        "transparent_rgb_residue_count": residue_count,
        "motion": {
            "frame_count": metadata.frame_count,
            "frame_duration_ms": expected_frame_duration_ms,
            "total_duration_ms": metadata.total_duration_ms,
            "loop": metadata.loop,
            "file_size_bytes": metadata.file_size_bytes,
        },
        "placeholder_states": [row.spec.state for row in rows if row.placeholder],
        "rows": [
            {
                "index": row.spec.index,
                "state": row.spec.state,
                "source": row.source_name,
                "spatial_frame_count": row.spec.frame_count,
                "source_frame_count": len(row.frames),
                "source_duration_ms": row.source_duration_ms,
                "placeholder": row.placeholder,
            }
            for row in rows
        ],
    }


def write_motion_qa(
    path: Path,
    rows: Sequence[MotionRow],
    qa_dir: Path,
) -> dict[str, object]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    previews_dir = qa_dir / "previews"
    previews_dir.mkdir(parents=True, exist_ok=True)

    representatives: dict[str, MotionRow] = {}
    for row in rows:
        representatives.setdefault(row.source_name, row)
    preview_frames = {source: [] for source in representatives}
    durations: list[int] = []

    with Image.open(path) as animation:
        animation.seek(0)
        first_frame = animation.convert("RGBA")
        contact_sheet = checkerboard(ATLAS_SIZE)
        contact_sheet.alpha_composite(first_frame)
        draw = ImageDraw.Draw(contact_sheet)
        for column in range(ATLAS_COLUMNS + 1):
            x = min(column * CELL_WIDTH, ATLAS_SIZE[0] - 1)
            draw.line((x, 0, x, ATLAS_SIZE[1] - 1), fill=(82, 84, 98, 180), width=1)
        for row_index in range(ATLAS_ROWS + 1):
            y = min(row_index * CELL_HEIGHT, ATLAS_SIZE[1] - 1)
            draw.line((0, y, ATLAS_SIZE[0] - 1, y), fill=(82, 84, 98, 180), width=1)
        contact_sheet.save(qa_dir / "contact-sheet.png", format="PNG")

        for frame_index in range(int(getattr(animation, "n_frames", 1))):
            animation.seek(frame_index)
            frame = animation.convert("RGBA")
            durations.append(int(animation.info.get("duration", 0)))
            for source_name, representative in representatives.items():
                preview_frames[source_name].append(to_preview_frame(
                    _crop_cell(frame, representative.spec.index, 0)
                ))

    preview_path_by_source: dict[str, Path] = {}
    for source_name, frames in preview_frames.items():
        representative = representatives[source_name]
        preview_path = previews_dir / f"{representative.spec.state}.gif"
        frames[0].save(
            preview_path,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            loop=0,
            disposal=2,
            transparency=255,
            optimize=False,
        )
        preview_path_by_source[source_name] = preview_path

    for row in rows:
        target = previews_dir / f"{row.spec.state}.gif"
        source = preview_path_by_source[row.source_name]
        if source != target:
            shutil.copy2(source, target)

    return {
        "contact_sheet": str(qa_dir / "contact-sheet.png"),
        "preview_dir": str(previews_dir),
        "preview_count": len(rows),
    }
