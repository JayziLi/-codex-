from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from remielle_pet.package import install_package  # noqa: E402


def default_codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    return Path(configured) if configured else Path.home() / ".codex"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install the Little-Remielle Codex pet.")
    parser.add_argument("--package-dir", type=Path, required=True)
    parser.add_argument("--codex-home", type=Path, default=default_codex_home())
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    target = install_package(args.package_dir, args.codex_home)
    print(f"INSTALLED={target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
