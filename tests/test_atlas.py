from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from remielle_pet.atlas import (
    build_frame_rows,
    compose_atlas,
    validate_atlas,
    write_qa_artifacts,
)
from remielle_pet.spec import ATLAS_SIZE, CELL_HEIGHT, CELL_WIDTH, DEFAULT_SOURCE_MAP, ROW_SPECS
from tests.helpers import create_transparent_gif


class AtlasTests(unittest.TestCase):
    def _build_fixture(self, root: Path):
        source_dir = root / "source"
        source_dir.mkdir()
        for source_name in sorted(set(DEFAULT_SOURCE_MAP.values())):
            create_transparent_gif(source_dir / source_name)

        mapping_path = root / "state-map.json"
        mapping_path.write_text(
            json.dumps(
                {
                    "states": DEFAULT_SOURCE_MAP,
                    "placeholders": [],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return build_frame_rows(source_dir, root / "frames", mapping_path)

    def test_atlas_matches_geometry_and_transparency_contract(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manifest = self._build_fixture(Path(temporary_directory))
            atlas = compose_atlas(manifest)
            report = validate_atlas(atlas, manifest)

        self.assertEqual(atlas.size, ATLAS_SIZE)
        self.assertTrue(report["ok"])
        self.assertEqual(report["transparent_rgb_residue_count"], 0)
        self.assertEqual(report["placeholder_states"], [])

        idle_unused = atlas.crop((
            6 * CELL_WIDTH,
            0,
            7 * CELL_WIDTH,
            CELL_HEIGHT,
        ))
        self.assertIsNone(idle_unused.getchannel("A").getbbox())

        for row in ROW_SPECS:
            used_cell = atlas.crop((
                0,
                row.index * CELL_HEIGHT,
                CELL_WIDTH,
                (row.index + 1) * CELL_HEIGHT,
            ))
            self.assertIsNotNone(used_cell.getchannel("A").getbbox(), row.state)

    def test_qa_writes_contact_sheet_report_and_nine_previews(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest = self._build_fixture(root)
            atlas = compose_atlas(manifest)

            report = write_qa_artifacts(atlas, manifest, root / "qa")

            self.assertTrue(report["ok"])
            self.assertTrue((root / "qa" / "contact-sheet.png").is_file())
            self.assertTrue((root / "qa" / "report.json").is_file())
            preview_names = sorted(path.name for path in (root / "qa" / "previews").glob("*.gif"))
            self.assertEqual(preview_names, sorted(f"{row.state}.gif" for row in ROW_SPECS))


if __name__ == "__main__":
    unittest.main()
