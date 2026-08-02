from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from remielle_pet.animated_webp import inspect_animation, write_lossless_animation


class AnimatedWebPTests(unittest.TestCase):
    def test_write_lossless_animation_round_trips_multiple_rgba_frames(self) -> None:
        frames = [
            Image.new("RGBA", (16, 16), (255, 0, 0, 255)),
            Image.new("RGBA", (16, 16), (0, 0, 255, 255)),
        ]

        with TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "probe.webp"
            written = write_lossless_animation(iter(frames), output, duration_ms=30)
            reopened = inspect_animation(output)

            with Image.open(output) as animation:
                animation.seek(0)
                first_pixel = animation.convert("RGBA").getpixel((8, 8))
                animation.seek(1)
                second_pixel = animation.convert("RGBA").getpixel((8, 8))

        self.assertEqual(written.frame_count, 2)
        self.assertEqual(reopened.frame_count, 2)
        self.assertEqual(reopened.total_duration_ms, 60)
        self.assertEqual(reopened.size, (16, 16))
        self.assertEqual(first_pixel, (255, 0, 0, 255))
        self.assertEqual(second_pixel, (0, 0, 255, 255))

    def test_write_lossless_animation_rejects_mixed_frame_sizes(self) -> None:
        frames = [
            Image.new("RGBA", (16, 16), (255, 0, 0, 255)),
            Image.new("RGBA", (8, 8), (0, 0, 255, 255)),
        ]

        with TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "probe.webp"
            with self.assertRaisesRegex(ValueError, "share one size"):
                write_lossless_animation(iter(frames), output, duration_ms=30)


if __name__ == "__main__":
    unittest.main()
