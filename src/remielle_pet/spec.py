from __future__ import annotations

from dataclasses import dataclass


CELL_WIDTH = 192
CELL_HEIGHT = 208
ATLAS_COLUMNS = 8
ATLAS_ROWS = 9
ATLAS_SIZE = (CELL_WIDTH * ATLAS_COLUMNS, CELL_HEIGHT * ATLAS_ROWS)


@dataclass(frozen=True)
class RowSpec:
    index: int
    state: str
    durations_ms: tuple[int, ...]

    @property
    def frame_count(self) -> int:
        return len(self.durations_ms)


ROW_SPECS = (
    RowSpec(0, "idle", (280, 110, 110, 140, 140, 320)),
    RowSpec(1, "running-right", (120, 120, 120, 120, 120, 120, 120, 220)),
    RowSpec(2, "running-left", (120, 120, 120, 120, 120, 120, 120, 220)),
    RowSpec(3, "waving", (140, 140, 140, 280)),
    RowSpec(4, "jumping", (140, 140, 140, 140, 280)),
    RowSpec(5, "failed", (140, 140, 140, 140, 140, 140, 140, 240)),
    RowSpec(6, "waiting", (150, 150, 150, 150, 150, 260)),
    RowSpec(7, "running", (120, 120, 120, 120, 120, 220)),
    RowSpec(8, "review", (150, 150, 150, 150, 150, 280)),
)

DEFAULT_SOURCE_MAP = {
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

DEFAULT_PLACEHOLDERS = ()
