from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from .spec import (
    ATLAS_COLUMNS,
    ATLAS_ROWS,
    ATLAS_SIZE,
    CELL_HEIGHT,
    CELL_WIDTH,
    ROW_SPECS,
    RowSpec,
)
from .timeline import decode_gif, fit_to_cell, sample_loop


@dataclass(frozen=True)
class BuiltRow:
    spec: RowSpec
    source_name: str
    frame_paths: tuple[Path, ...]
    placeholder: bool


@dataclass(frozen=True)
class BuildManifest:
    rows: tuple[BuiltRow, ...]


def load_mapping(mapping_path: Path) -> tuple[dict[str, str], set[str]]:
    data = json.loads(mapping_path.read_text(encoding="utf-8"))
    states = data.get("states")
    placeholders = set(data.get("placeholders", []))
    if not isinstance(states, dict):
        raise ValueError("state-map.json must contain a states object")

    expected = {row.state for row in ROW_SPECS}
    actual = set(states)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"State mapping mismatch; missing={missing}, extra={extra}")
    if not placeholders <= expected:
        raise ValueError("Placeholder list contains an unknown state")
    return {str(key): str(value) for key, value in states.items()}, placeholders


def build_frame_rows(
    source_dir: Path,
    frames_root: Path,
    mapping_path: Path,
) -> BuildManifest:
    source_map, placeholders = load_mapping(mapping_path)
    cache: dict[str, list] = {}
    rows: list[BuiltRow] = []

    for spec in ROW_SPECS:
        source_name = source_map[spec.state]
        source_path = source_dir / source_name
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing source GIF for {spec.state}: {source_path}")
        if source_name not in cache:
            cache[source_name] = decode_gif(source_path)

        row_dir = frames_root / spec.state
        row_dir.mkdir(parents=True, exist_ok=True)
        frame_paths: list[Path] = []
        for frame_index, frame in enumerate(sample_loop(cache[source_name], spec.frame_count)):
            rendered = fit_to_cell(frame)
            frame_path = row_dir / f"{frame_index:02d}.png"
            rendered.save(frame_path, format="PNG", optimize=False)
            frame_paths.append(frame_path)

        rows.append(BuiltRow(
            spec=spec,
            source_name=source_name,
            frame_paths=tuple(frame_paths),
            placeholder=spec.state in placeholders,
        ))

    return BuildManifest(tuple(rows))


def compose_atlas(manifest: BuildManifest) -> Image.Image:
    atlas = Image.new("RGBA", ATLAS_SIZE, (0, 0, 0, 0))
    for row in manifest.rows:
        if len(row.frame_paths) != row.spec.frame_count:
            raise ValueError(f"Wrong frame count for {row.spec.state}")
        for column, frame_path in enumerate(row.frame_paths):
            with Image.open(frame_path) as frame:
                rgba = frame.convert("RGBA")
                if rgba.size != (CELL_WIDTH, CELL_HEIGHT):
                    raise ValueError(f"Wrong frame size: {frame_path}")
                atlas.alpha_composite(
                    rgba,
                    (column * CELL_WIDTH, row.spec.index * CELL_HEIGHT),
                )
    return atlas


def transparent_rgb_residue_count(image: Image.Image) -> int:
    red, green, blue, alpha = image.convert("RGBA").split()
    nonzero_rgb = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    transparent = alpha.point(lambda value: 255 if value == 0 else 0)
    residue = ImageChops.multiply(nonzero_rgb, transparent)
    return sum(residue.histogram()[1:])


def validate_atlas(image: Image.Image, manifest: BuildManifest) -> dict[str, object]:
    errors: list[str] = []
    if image.size != ATLAS_SIZE:
        errors.append(f"atlas-size:{image.size}")

    rows_by_index = {row.spec.index: row for row in manifest.rows}
    for row_index in range(ATLAS_ROWS):
        row = rows_by_index.get(row_index)
        if row is None:
            errors.append(f"missing-row:{row_index}")
            continue
        for column in range(ATLAS_COLUMNS):
            cell = image.crop((
                column * CELL_WIDTH,
                row_index * CELL_HEIGHT,
                (column + 1) * CELL_WIDTH,
                (row_index + 1) * CELL_HEIGHT,
            ))
            is_empty = cell.getchannel("A").getbbox() is None
            if column < row.spec.frame_count and is_empty:
                errors.append(f"empty-used-cell:{row.spec.state}:{column}")
            if column >= row.spec.frame_count and not is_empty:
                errors.append(f"nonempty-unused-cell:{row.spec.state}:{column}")

    residue_count = transparent_rgb_residue_count(image)
    if residue_count:
        errors.append(f"transparent-rgb-residue:{residue_count}")

    return {
        "ok": not errors,
        "errors": errors,
        "atlas_size": list(image.size),
        "transparent_rgb_residue_count": residue_count,
        "placeholder_states": [row.spec.state for row in manifest.rows if row.placeholder],
        "rows": [
            {
                "index": row.spec.index,
                "state": row.spec.state,
                "source": row.source_name,
                "frame_count": row.spec.frame_count,
                "placeholder": row.placeholder,
            }
            for row in manifest.rows
        ],
    }


def checkerboard(size: tuple[int, int], square: int = 16) -> Image.Image:
    image = Image.new("RGBA", size, (232, 232, 238, 255))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], square):
        for x in range(0, size[0], square):
            if (x // square + y // square) % 2:
                draw.rectangle((x, y, x + square - 1, y + square - 1), fill=(205, 207, 216, 255))
    return image


def to_preview_frame(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    quantized = rgba.convert("RGB").quantize(colors=255)
    transparent = rgba.getchannel("A").point(lambda value: 255 if value == 0 else 0)
    quantized.paste(255, mask=transparent)
    quantized.info["transparency"] = 255
    return quantized


def write_qa_artifacts(
    atlas: Image.Image,
    manifest: BuildManifest,
    qa_dir: Path,
) -> dict[str, object]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    previews_dir = qa_dir / "previews"
    previews_dir.mkdir(parents=True, exist_ok=True)

    report = validate_atlas(atlas, manifest)
    (qa_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    contact_sheet = checkerboard(ATLAS_SIZE)
    contact_sheet.alpha_composite(atlas)
    draw = ImageDraw.Draw(contact_sheet)
    for column in range(ATLAS_COLUMNS + 1):
        x = min(column * CELL_WIDTH, ATLAS_SIZE[0] - 1)
        draw.line((x, 0, x, ATLAS_SIZE[1] - 1), fill=(82, 84, 98, 180), width=1)
    for row_index in range(ATLAS_ROWS + 1):
        y = min(row_index * CELL_HEIGHT, ATLAS_SIZE[1] - 1)
        draw.line((0, y, ATLAS_SIZE[0] - 1, y), fill=(82, 84, 98, 180), width=1)
    contact_sheet.save(qa_dir / "contact-sheet.png", format="PNG")

    for row in manifest.rows:
        frames: list[Image.Image] = []
        for frame_path in row.frame_paths:
            with Image.open(frame_path) as frame:
                frames.append(to_preview_frame(frame))
        frames[0].save(
            previews_dir / f"{row.spec.state}.gif",
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=list(row.spec.durations_ms),
            loop=0,
            disposal=2,
            transparency=255,
            optimize=False,
        )
    return report
