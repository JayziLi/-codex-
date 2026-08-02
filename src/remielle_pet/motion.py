from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Iterator, Mapping

from .spec import ROW_SPECS


DEFAULT_CYCLES_BY_STATE: Mapping[str, int] = MappingProxyType({
    "idle": 2,
    "running-right": 3,
    "running-left": 3,
    "waving": 5,
    "jumping": 2,
    "failed": 2,
    "waiting": 2,
    "running": 2,
    "review": 5,
})


@dataclass(frozen=True)
class MotionConfig:
    master_duration_ms: int = 9900
    frame_duration_candidates_ms: tuple[int, ...] = (110,)
    max_file_size_bytes: int = 128 * 1024 * 1024
    webp_method: int = 0
    cycles_by_state: Mapping[str, int] = field(
        default_factory=lambda: DEFAULT_CYCLES_BY_STATE,
    )

    def __post_init__(self) -> None:
        if self.master_duration_ms <= 0:
            raise ValueError("Master duration must be positive")
        if not self.frame_duration_candidates_ms:
            raise ValueError("At least one frame duration candidate is required")
        if self.max_file_size_bytes <= 0:
            raise ValueError("Maximum file size must be positive")
        if not 0 <= self.webp_method <= 6:
            raise ValueError("WebP method must be between 0 and 6")
        for duration_ms in self.frame_duration_candidates_ms:
            if duration_ms <= 0 or self.master_duration_ms % duration_ms:
                raise ValueError("Every frame duration must divide the master loop")

        expected_states = {row.state for row in ROW_SPECS}
        if set(self.cycles_by_state) != expected_states:
            raise ValueError("Motion cycles must contain exactly the Codex states")
        if any(cycles <= 0 for cycles in self.cycles_by_state.values()):
            raise ValueError("Motion cycle counts must be positive")


DEFAULT_MOTION_CONFIG = MotionConfig()


def iter_master_times(
    master_duration_ms: int,
    frame_duration_ms: int,
) -> Iterator[int]:
    if master_duration_ms <= 0 or frame_duration_ms <= 0:
        raise ValueError("Motion durations must be positive")
    if master_duration_ms % frame_duration_ms:
        raise ValueError("Frame duration must divide the master loop")
    yield from range(0, master_duration_ms, frame_duration_ms)


def map_master_to_source_time(
    master_elapsed_ms: int,
    master_duration_ms: int,
    source_duration_ms: int,
    cycles: int,
) -> float:
    if master_duration_ms <= 0 or source_duration_ms <= 0 or cycles <= 0:
        raise ValueError("Motion mapping inputs must be positive")
    cycle_duration_ms = master_duration_ms / cycles
    phase = (master_elapsed_ms % cycle_duration_ms) / cycle_duration_ms
    return phase * source_duration_ms
