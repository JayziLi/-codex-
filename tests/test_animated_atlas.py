from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from remielle_pet.animated_atlas import (
    iter_animated_atlas_frames,
    prepare_motion_rows,
    validate_animated_atlas,
    write_motion_qa,
)
from remielle_pet.animated_webp import write_lossless_animation
from remielle_pet.motion import MotionConfig
from remielle_pet.spec import ATLAS_SIZE, CELL_HEIGHT, CELL_WIDTH
from tests.helpers import create_source_directory, create_state_map


def crop_cell(image: Image.Image, row: int, column: int) -> Image.Image:
    return image.crop((
        column * CELL_WIDTH,
        row * CELL_HEIGHT,
        (column + 1) * CELL_WIDTH,
        (row + 1) * CELL_HEIGHT,
    ))


class AnimatedAtlasTests(unittest.TestCase):
    def _fixture(self, root: Path):
        source_dir = create_source_directory(root)
        mapping_path = create_state_map(root)
        rows = prepare_motion_rows(source_dir, mapping_path)
        config = MotionConfig(
            master_duration_ms=120,
            frame_duration_candidates_ms=(30,),
            max_file_size_bytes=16 * 1024 * 1024,
        )
        return rows, config

    def test_each_used_column_contains_the_same_temporal_pose(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            rows, config = self._fixture(Path(temporary_directory))
            atlas = next(iter_animated_atlas_frames(rows, config, 30))

        running = next(row for row in rows if row.spec.state == "running")
        cells = [
            crop_cell(atlas, running.spec.index, column)
            for column in range(running.spec.frame_count)
        ]
        self.assertEqual(atlas.size, ATLAS_SIZE)
        self.assertTrue(all(cell.tobytes() == cells[0].tobytes() for cell in cells[1:]))

    def test_unused_cells_are_transparent_in_every_time_frame(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            rows, config = self._fixture(Path(temporary_directory))
            atlases = list(iter_animated_atlas_frames(rows, config, 30))

        self.assertEqual(len(atlases), 4)
        for atlas in atlases:
            self.assertIsNone(crop_cell(atlas, 0, 7).getchannel("A").getbbox())
            self.assertIsNone(crop_cell(atlas, 3, 7).getchannel("A").getbbox())

    def test_encoded_animation_validates_every_time_frame(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            rows, config = self._fixture(root)
            output = root / "animated-atlas.webp"
            write_lossless_animation(
                iter_animated_atlas_frames(rows, config, 30),
                output,
                duration_ms=30,
                method=0,
            )

            report = validate_animated_atlas(
                output,
                rows,
                expected_master_duration_ms=120,
                expected_frame_duration_ms=30,
            )

        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["motion"]["frame_count"], 4)
        self.assertEqual(report["motion"]["total_duration_ms"], 120)
        self.assertEqual(report["transparent_rgb_residue_count"], 0)

    def test_motion_qa_writes_contact_sheet_and_nine_previews(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            rows, config = self._fixture(root)
            output = root / "animated-atlas.webp"
            write_lossless_animation(
                iter_animated_atlas_frames(rows, config, 30),
                output,
                duration_ms=30,
                method=0,
            )

            artifacts = write_motion_qa(output, rows, root / "qa")

            preview_names = sorted(path.name for path in (root / "qa" / "previews").glob("*.gif"))

        self.assertEqual(artifacts["preview_count"], 9)
        self.assertEqual(preview_names, sorted(f"{row.spec.state}.gif" for row in rows))


if __name__ == "__main__":
    unittest.main()
