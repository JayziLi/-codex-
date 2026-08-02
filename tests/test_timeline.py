from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from remielle_pet.timeline import (
    TimedFrame,
    decode_gif,
    fit_to_cell,
    frame_at_time,
    sample_loop,
    zero_transparent_rgb,
)
from tests.helpers import create_transparent_gif


class TimelineTests(unittest.TestCase):
    def test_decode_gif_preserves_alpha_and_durations(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            gif_path = create_transparent_gif(Path(temporary_directory) / "source.gif")

            frames = decode_gif(gif_path)

        self.assertEqual([frame.duration_ms for frame in frames], [100, 200, 300])
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[0].image.mode, "RGBA")
        self.assertEqual(frames[0].image.getpixel((0, 0))[3], 0)
        self.assertEqual(frames[0].image.getpixel((4, 12))[3], 255)

    def test_sample_loop_uses_elapsed_time_not_frame_index(self) -> None:
        frames = [
            TimedFrame(Image.new("RGBA", (1, 1), (255, 0, 0, 255)), 100),
            TimedFrame(Image.new("RGBA", (1, 1), (0, 255, 0, 255)), 300),
        ]

        sampled = sample_loop(frames, 4)

        self.assertEqual([image.getpixel((0, 0))[:3] for image in sampled], [
            (255, 0, 0),
            (0, 255, 0),
            (0, 255, 0),
            (0, 255, 0),
        ])

    def test_public_frame_lookup_uses_elapsed_duration(self) -> None:
        frames = [
            TimedFrame(Image.new("RGBA", (1, 1), (255, 0, 0, 255)), 100),
            TimedFrame(Image.new("RGBA", (1, 1), (0, 255, 0, 255)), 300),
        ]

        self.assertEqual(frame_at_time(frames, 99).getpixel((0, 0))[:3], (255, 0, 0))
        self.assertEqual(frame_at_time(frames, 100).getpixel((0, 0))[:3], (0, 255, 0))

    def test_zero_transparent_rgb_clears_hidden_color(self) -> None:
        source = Image.new("RGBA", (2, 1), (12, 34, 56, 0))
        source.putpixel((1, 0), (90, 80, 70, 255))

        normalized = zero_transparent_rgb(source)

        self.assertEqual(normalized.getpixel((0, 0)), (0, 0, 0, 0))
        self.assertEqual(normalized.getpixel((1, 0)), (90, 80, 70, 255))

    def test_fit_to_cell_keeps_transparency_and_stays_inside_padding(self) -> None:
        source = Image.new("RGBA", (32, 48), (0, 0, 0, 0))
        source.paste((255, 64, 128, 255), (8, 12, 24, 44))

        result = fit_to_cell(source, padding=4)

        self.assertEqual(result.size, (192, 208))
        self.assertEqual(result.getpixel((0, 0)), (0, 0, 0, 0))
        alpha_bounds = result.getchannel("A").getbbox()
        self.assertIsNotNone(alpha_bounds)
        assert alpha_bounds is not None
        self.assertGreaterEqual(alpha_bounds[0], 4)
        self.assertGreaterEqual(alpha_bounds[1], 4)
        self.assertLessEqual(alpha_bounds[2], 188)
        self.assertLessEqual(alpha_bounds[3], 204)


if __name__ == "__main__":
    unittest.main()
