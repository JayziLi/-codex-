from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from remielle_pet.package import build_package  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Little-Remielle Codex pet.")
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument(
        "--mapping",
        type=Path,
        default=REPOSITORY_ROOT / "config" / "state-map.json",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    package_dir = build_package(args.source_dir, args.project_root, args.mapping)
    report_path = args.project_root / "qa" / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    motion = report["motion"]
    print("BUILD_OK")
    print(f"PACKAGE={package_dir}")
    print(f"QA={report_path}")
    print(f"FRAMES={motion['frame_count']}")
    print(f"FRAME_DURATION_MS={motion['frame_duration_ms']}")
    print(f"LOOP_DURATION_MS={motion['total_duration_ms']}")
    print(f"FILE_SIZE_BYTES={motion['file_size_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
