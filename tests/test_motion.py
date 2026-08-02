import json
from pathlib import Path
import unittest

from remielle_pet.motion import (
    DEFAULT_MOTION_CONFIG,
    MotionConfig,
    iter_master_times,
    map_master_to_source_time,
)
from remielle_pet.spec import DEFAULT_PLACEHOLDERS, DEFAULT_SOURCE_MAP


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class MotionTests(unittest.TestCase):
    def test_master_time_maps_exact_running_cycles(self) -> None:
        samples = [
            map_master_to_source_time(t, 9600, 1920, 5)
            for t in (0, 1920, 3840, 5760, 7680)
        ]

        self.assertEqual(samples, [0.0, 0.0, 0.0, 0.0, 0.0])

    def test_master_time_maps_idle_midpoint_and_seam(self) -> None:
        self.assertEqual(map_master_to_source_time(1600, 9600, 3600, 3), 1800.0)
        self.assertEqual(map_master_to_source_time(3200, 9600, 3600, 3), 0.0)

    def test_master_times_cover_loop_without_duplicating_endpoint(self) -> None:
        self.assertEqual(list(iter_master_times(120, 30)), [0, 30, 60, 90])

    def test_master_frame_interval_must_divide_loop(self) -> None:
        with self.assertRaisesRegex(ValueError, "divide"):
            list(iter_master_times(100, 30))

    def test_motion_config_rejects_missing_state_cycles(self) -> None:
        with self.assertRaisesRegex(ValueError, "states"):
            MotionConfig(cycles_by_state={"idle": 1})

    def test_default_motion_config_uses_stable_110ms_cadence(self) -> None:
        self.assertEqual(DEFAULT_MOTION_CONFIG.master_duration_ms, 9900)
        self.assertEqual(DEFAULT_MOTION_CONFIG.frame_duration_candidates_ms, (110,))
        self.assertEqual(DEFAULT_MOTION_CONFIG.webp_method, 0)
        self.assertEqual(DEFAULT_MOTION_CONFIG.cycles_by_state["idle"], 2)
        self.assertEqual(DEFAULT_MOTION_CONFIG.cycles_by_state["jumping"], 2)
        self.assertEqual(DEFAULT_MOTION_CONFIG.cycles_by_state["failed"], 2)
        self.assertEqual(DEFAULT_MOTION_CONFIG.cycles_by_state["running"], 2)
        self.assertEqual(DEFAULT_MOTION_CONFIG.cycles_by_state["review"], 5)

    def test_user_selected_actions_are_the_packaged_state_mapping(self) -> None:
        expected = {
            "idle": "待机.gif",
            "running-right": "触摸弹跳.gif",
            "running-left": "触摸弹跳.gif",
            "waving": "开心.gif",
            "jumping": "触摸弹跳.gif",
            "failed": "写代码（报错）.gif",
            "waiting": "期待.gif",
            "running": "写代码.gif",
            "review": "思考.gif",
        }

        self.assertEqual(DEFAULT_SOURCE_MAP, expected)
        self.assertEqual(DEFAULT_PLACEHOLDERS, ())

        mapping = json.loads(
            (REPOSITORY_ROOT / "config" / "state-map.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(mapping["states"], expected)
        self.assertEqual(mapping["placeholders"], [])

    def test_motion_config_rejects_invalid_webp_method(self) -> None:
        with self.assertRaisesRegex(ValueError, "WebP method"):
            MotionConfig(webp_method=7)


if __name__ == "__main__":
    unittest.main()
