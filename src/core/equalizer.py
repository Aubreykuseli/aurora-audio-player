# -*- coding: utf-8 -*-
"""10-band equalizer with built-in presets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


BANDS = ("32", "64", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")

PRESETS: dict[str, dict[str, float]] = {
    "Flat": {b: 0.0 for b in BANDS},
    "Bass Boost": {
        "32": 6.0, "64": 5.0, "125": 3.0, "250": 1.0, "500": 0.0,
        "1k": 0.0, "2k": 0.0, "4k": 0.0, "8k": 0.0, "16k": 0.0,
    },
    "Treble Boost": {
        "32": 0.0, "64": 0.0, "125": 0.0, "250": 0.0, "500": 0.0,
        "1k": 1.0, "2k": 2.0, "4k": 4.0, "8k": 5.0, "16k": 6.0,
    },
    "Classical": {
        "32": 4.0, "64": 3.0, "125": 2.0, "250": 0.0, "500": -1.0,
        "1k": -1.0, "2k": 0.0, "4k": 2.0, "8k": 3.0, "16k": 4.0,
    },
    "Rock": {
        "32": 5.0, "64": 3.0, "125": 1.0, "250": 0.0, "500": -1.0,
        "1k": 0.0, "2k": 1.0, "4k": 3.0, "8k": 4.0, "16k": 4.0,
    },
    "Pop": {
        "32": -1.0, "64": 1.0, "125": 2.0, "250": 3.0, "500": 2.0,
        "1k": 0.0, "2k": -1.0, "4k": -1.0, "8k": 0.0, "16k": 1.0,
    },
    "Jazz": {
        "32": 3.0, "64": 2.0, "125": 0.0, "250": -1.0, "500": -1.0,
        "1k": 0.0, "2k": 0.0, "4k": 1.0, "8k": 2.0, "16k": 3.0,
    },
    "Electronic": {
        "32": 6.0, "64": 5.0, "125": 2.0, "250": 0.0, "500": -1.0,
        "1k": -1.0, "2k": 0.0, "4k": 3.0, "8k": 4.0, "16k": 5.0,
    },
    "Vocal Boost": {
        "32": -2.0, "64": -1.0, "125": 0.0, "250": 2.0, "500": 4.0,
        "1k": 4.0, "2k": 3.0, "4k": 1.0, "8k": 0.0, "16k": -1.0,
    },
    "Acoustic": {
        "32": 3.0, "64": 2.0, "125": 1.0, "250": 0.0, "500": 0.0,
        "1k": 1.0, "2k": 2.0, "4k": 3.0, "8k": 3.0, "16k": 2.0,
    },
    "Deep Bass": {
        "32": 9.0, "64": 7.0, "125": 4.0, "250": 1.0, "500": -1.0,
        "1k": -2.0, "2k": -1.0, "4k": 0.0, "8k": 1.0, "16k": 2.0,
    },
    "Loudness": {
        "32": 5.0, "64": 4.0, "125": 2.0, "250": 0.0, "500": -1.0,
        "1k": -1.0, "2k": 0.0, "4k": 2.0, "8k": 4.0, "16k": 5.0,
    },
}


@dataclass
class EqualizerState:
    """Holds the current EQ band values and preset name."""
    bands: dict[str, float] = field(
        default_factory=lambda: {b: 0.0 for b in BANDS}
    )
    preset_name: str = "Flat"
    enabled: bool = True

    def set_preset(self, name: str) -> bool:
        if name not in PRESETS:
            return False
        self.bands = dict(PRESETS[name])
        self.preset_name = name
        return True

    def set_band(self, band: str, value_db: float) -> None:
        if band in BANDS:
            self.bands[band] = max(-12.0, min(12.0, value_db))
            self.preset_name = "Custom"

    def reset(self) -> None:
        self.bands = {b: 0.0 for b in BANDS}
        self.preset_name = "Flat"

    @property
    def as_list(self) -> list[float]:
        return [self.bands.get(b, 0.0) for b in BANDS]

    def to_dict(self) -> dict:
        return {"bands": dict(self.bands), "preset": self.preset_name, "enabled": self.enabled}

    @classmethod
    def from_dict(cls, d: dict) -> "EqualizerState":
        obj = cls()
        obj.bands = d.get("bands", {b: 0.0 for b in BANDS})
        obj.preset_name = d.get("preset", "Flat")
        obj.enabled = d.get("enabled", True)
        return obj
