from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from PIL import Image

from remielle_pet.motion import MotionConfig
from remielle_pet.package import build_package, install_package
from remielle_pet.spec import ATLAS_SIZE
from tests.helpers import create_source_directory, create_state_map


TEST_MOTION_CONFIG = MotionConfig(
    master_duration_ms=120,
    frame_duration_candidates_ms=(30,),
    max_file_size_bytes=16 * 1024 * 1024,
    webp_method=0,
)


class PackageTests(unittest.TestCase):
    def test_build_package_supports_sources_already_inside_project(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory) / "project"
            assets = project / "assets"
            assets.mkdir(parents=True)
            source_dir = create_source_directory(assets)
            mapping_path = create_state_map(Path(temporary_directory))

            package_dir = build_package(
                source_dir,
                project,
                mapping_path,
                motion_config=TEST_MOTION_CONFIG,
            )

            self.assertTrue((package_dir / "spritesheet.webp").is_file())

    def test_build_package_supports_mapping_already_in_project_config(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            project = root / "project"
            config = project / "config"
            config.mkdir(parents=True)
            source_dir = create_source_directory(root)
            mapping_path = create_state_map(config)

            package_dir = build_package(
                source_dir,
                project,
                mapping_path,
                motion_config=TEST_MOTION_CONFIG,
            )

            self.assertTrue((package_dir / "spritesheet.webp").is_file())

    def test_build_package_writes_valid_manifest_webp_and_qa(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_dir = create_source_directory(root)
            mapping_path = create_state_map(root)

            package_dir = build_package(
                source_dir,
                root / "project",
                mapping_path,
                motion_config=TEST_MOTION_CONFIG,
            )

            manifest = json.loads((package_dir / "pet.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest, {
                "id": "little-remielle",
                "displayName": "小蕾米",
                "description": "使用 Little-Remielle 原动画制作的 Codex 宠物。",
                "spritesheetPath": "spritesheet.webp",
                "spriteVersionNumber": 1,
            })
            with Image.open(package_dir / "spritesheet.webp") as atlas:
                self.assertEqual(atlas.size, ATLAS_SIZE)
                self.assertEqual(atlas.mode, "RGBA")
                self.assertGreater(atlas.n_frames, 1)
            report = json.loads((root / "project" / "qa" / "report.json").read_text("utf-8"))
            self.assertTrue(report["ok"])
            self.assertTrue(report["animated_webp"]["ok"])
            self.assertEqual(report["motion"]["frame_count"], 4)
            self.assertEqual(report["motion"]["frame_duration_ms"], 30)

    def test_install_contains_exact_package_files(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_dir = create_source_directory(root)
            package_dir = build_package(
                source_dir,
                root / "project",
                create_state_map(root),
                motion_config=TEST_MOTION_CONFIG,
            )

            installed = install_package(package_dir, root / "codex")

            self.assertEqual(
                sorted(path.name for path in installed.iterdir()),
                ["pet.json", "spritesheet.webp"],
            )
            manifest = json.loads((installed / "pet.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["id"], "little-remielle")

    def test_install_rejects_incomplete_package(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            incomplete = root / "incomplete"
            incomplete.mkdir()
            (incomplete / "pet.json").write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(FileNotFoundError, "spritesheet.webp"):
                install_package(incomplete, root / "codex")

    def test_install_rejects_static_webp(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            package = root / "package"
            package.mkdir()
            (package / "pet.json").write_text(
                json.dumps({"id": "little-remielle"}),
                encoding="utf-8",
            )
            Image.new("RGBA", ATLAS_SIZE, (0, 0, 0, 0)).save(
                package / "spritesheet.webp",
                format="WEBP",
                lossless=True,
            )

            with self.assertRaisesRegex(ValueError, "must be animated"):
                install_package(package, root / "codex")


if __name__ == "__main__":
    unittest.main()
