from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

from PIL import Image

from .animated_atlas import (
    iter_animated_atlas_frames,
    prepare_motion_rows,
    validate_animated_atlas,
    write_motion_qa,
)
from .animated_webp import write_lossless_animation
from .motion import DEFAULT_MOTION_CONFIG, MotionConfig
from .spec import ATLAS_SIZE


PET_MANIFEST = {
    "id": "little-remielle",
    "displayName": "小蕾米",
    "description": "使用 Little-Remielle 原动画制作的 Codex 宠物。",
    "spritesheetPath": "spritesheet.webp",
    "spriteVersionNumber": 1,
}


def _copy_sources(source_dir: Path, destination: Path) -> None:
    source_files = sorted(source_dir.glob("*.gif"))
    if not source_files:
        raise FileNotFoundError(f"No GIF files found in {source_dir}")
    destination.mkdir(parents=True, exist_ok=True)
    for source_file in source_files:
        target = destination / source_file.name
        if source_file.resolve() != target.resolve():
            shutil.copy2(source_file, target)


def _write_json_atomic(path: Path, payload: object) -> None:
    staging = path.with_name(f"{path.name}.installing")
    staging.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(staging, path)


def build_package(
    source_dir: Path,
    project_root: Path,
    mapping_path: Path,
    motion_config: MotionConfig = DEFAULT_MOTION_CONFIG,
) -> Path:
    source_dir = source_dir.resolve()
    project_root.mkdir(parents=True, exist_ok=True)

    assets_dir = project_root / "assets" / "source"
    build_dir = project_root / "build"
    qa_dir = project_root / "qa"
    package_dir = project_root / "codex-pet"
    config_dir = project_root / "config"
    package_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    _copy_sources(source_dir, assets_dir)
    deployed_mapping = config_dir / "state-map.json"
    if mapping_path.resolve() != deployed_mapping.resolve():
        shutil.copy2(mapping_path, deployed_mapping)

    rows = prepare_motion_rows(assets_dir, deployed_mapping)
    build_dir.mkdir(parents=True, exist_ok=True)
    candidate_results: list[dict[str, object]] = []
    accepted_path: Path | None = None
    report: dict[str, object] | None = None

    for frame_duration_ms in motion_config.frame_duration_candidates_ms:
        candidate_path = build_dir / f"spritesheet-animated-{frame_duration_ms}ms.webp"
        metadata = write_lossless_animation(
            iter_animated_atlas_frames(rows, motion_config, frame_duration_ms),
            candidate_path,
            duration_ms=frame_duration_ms,
            method=motion_config.webp_method,
        )
        candidate_report = validate_animated_atlas(
            candidate_path,
            rows,
            motion_config.master_duration_ms,
            frame_duration_ms,
        )
        animated = metadata.frame_count > 1
        candidate_report["animated_webp"] = {
            "ok": bool(candidate_report["ok"]) and animated,
            "format": "WEBP",
            "animated": animated,
        }
        if not candidate_report["animated_webp"]["ok"]:
            raise RuntimeError(
                f"Animated WebP QA failed: {candidate_report['errors']}"
            )

        within_size_limit = metadata.file_size_bytes <= motion_config.max_file_size_bytes
        candidate_results.append({
            "frame_duration_ms": frame_duration_ms,
            "frame_count": metadata.frame_count,
            "file_size_bytes": metadata.file_size_bytes,
            "within_size_limit": within_size_limit,
        })
        if within_size_limit:
            accepted_path = candidate_path
            report = candidate_report
            break
        candidate_path.unlink()

    if accepted_path is None or report is None:
        raise RuntimeError(
            "No animated WebP candidate fits the configured file-size limit"
        )

    qa_artifacts = write_motion_qa(accepted_path, rows, qa_dir)
    report["qa"] = qa_artifacts
    report["candidates"] = candidate_results
    _write_json_atomic(qa_dir / "report.json", report)

    spritesheet_path = package_dir / "spritesheet.webp"
    spritesheet_staging = spritesheet_path.with_name(
        f"{spritesheet_path.name}.installing"
    )
    shutil.copy2(accepted_path, spritesheet_staging)
    os.replace(spritesheet_staging, spritesheet_path)
    _write_json_atomic(package_dir / "pet.json", PET_MANIFEST)
    _write_json_atomic(
        build_dir / "manifest.json",
        {
            "sources": sorted(path.name for path in assets_dir.glob("*.gif")),
            "rows": report["rows"],
            "motion": report["motion"],
            "package": str(package_dir),
            "qa": str(qa_dir / "report.json"),
        },
    )
    return package_dir


def install_package(package_dir: Path, codex_home: Path) -> Path:
    required = ("pet.json", "spritesheet.webp")
    for name in required:
        source = package_dir / name
        if not source.is_file():
            raise FileNotFoundError(f"Missing package file: {source}")

    manifest = json.loads((package_dir / "pet.json").read_text(encoding="utf-8"))
    if manifest.get("id") != "little-remielle":
        raise ValueError("pet.json id must be little-remielle")
    with Image.open(package_dir / "spritesheet.webp") as image:
        if image.size != ATLAS_SIZE:
            raise ValueError(f"Unexpected spritesheet size: {image.size}")
        if int(getattr(image, "n_frames", 1)) <= 1:
            raise ValueError("spritesheet.webp must be animated")

    target = codex_home / "pets" / "little-remielle"
    target.mkdir(parents=True, exist_ok=True)
    for name in required:
        staging = target / f"{name}.installing"
        shutil.copy2(package_dir / name, staging)
        os.replace(staging, target / name)
    return target
