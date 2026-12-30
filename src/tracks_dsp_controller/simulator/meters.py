"""Synthetic meters that follow the simulated device's parameters.

Each input has a signal source: a level in dBu, a shape and a spectrum (power per third-octave
band). The bands go through the live config: input gain, mute, crossover and EQ, the routing matrix
(power sum of the routed inputs plus crosspoint gain), then the output's crossover, PEQ, gain,
compressor, limiter and mute. As on the DSP 408, an input meter reads before the input mute (a
muted input still shows its level but feeds no output), an input without signal reads the noise of
the converters, a muted output reads zero, and an output meter reads after the dynamics.

The compressor and the limiter take their attack to reduce a level and their release to let go: a
sound that has just risen above a threshold comes out above it.

Simplifications: attack and release are time constants (63 % of the way; the DSP's own definition
has not been measured) applied to the level at each poll, the input gate is ignored, and the input
meter reads before the input's filters (not verified on a 408).
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.codecs import (
    gain_raw_to_db,
    threshold_raw_to_db,
    time_raw_to_ms,
)
from tracks_dsp_controller.protocol.meters import encode_meters
from tracks_dsp_controller.protocol.profile import ProtocolProfile
from tracks_dsp_controller.simulator import music
from tracks_dsp_controller.simulator.filters import BANDS_HZ, compress, power_response

ADC_NOISE_DBU = -86.0  # an input without signal (HW, PROTOCOL.md §6)
ACTIVE_FROM_DB = 0.5  # reduction from which a compressor or a limiter shows as active
_FLAT = (1 / len(BANDS_HZ),) * len(BANDS_HZ)  # pink: the same power in each band


def _power(db: float) -> float:
    return float(10 ** (db / 10))


def _db(power: float) -> float | None:
    return 10 * math.log10(power) if power > 0 else None


class Shape(StrEnum):
    SILENCE = "silence"  # only the noise of the converters
    STEADY = "steady"  # pink noise at a constant level
    MUSIC = "music"  # a club track: In A and C play its left channel, In B and D its right one
    NOISE = "noise"  # pink noise at a random level around the base


@dataclass(slots=True)
class Source:
    shape: Shape = Shape.MUSIC
    level_db: float = -6.0  # MUSIC: the mean level of its loudest sections
    depth_db: float = 9.0  # NOISE: variation around the level


@dataclass(slots=True)
class Reduction:
    """How much a compressor or a limiter lowers the level (dB), over time."""

    db: float | None = None  # None: not measured yet

    def follow(self, target: float, elapsed: float, attack_raw: int, release_raw: int) -> float:
        """Move towards ``target`` for ``elapsed`` seconds. The first time, be there at once: the
        sound was playing before anyone looked."""
        if self.db is None:
            self.db = target
        else:
            tau = time_raw_to_ms(attack_raw if target > self.db else release_raw) / 1000
            self.db = target + (self.db - target) * math.exp(-elapsed / tau)
        return self.db


@dataclass
class MeterSimulator:
    profile: ProtocolProfile
    clock: Callable[[], float] | None = None
    seed: int = 408
    sources: list[Source] = field(init=False)
    nan_next: bool = field(init=False, default=False)  # next frame reports "no data"
    _rng: random.Random = field(init=False, repr=False)
    _start: float = field(init=False, repr=False)  # the music starts with the simulator
    _last: float = field(init=False, repr=False)  # time of the previous reading
    _comp: list[Reduction] = field(init=False, repr=False)
    _limit: list[Reduction] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.sources = [Source() for _ in range(self.profile.input_count)]
        self._rng = random.Random(self.seed)
        self._start = self._last = self._now()
        self._comp = [Reduction() for _ in range(self.profile.output_count)]
        self._limit = [Reduction() for _ in range(self.profile.output_count)]

    def _now(self) -> float:
        return (self.clock or time.monotonic)()

    def source_bands(self, index: int, now: float) -> list[float]:
        """Power of an input's signal in each band, before its gain."""
        src = self.sources[index]
        noise = _power(ADC_NOISE_DBU + self._rng.uniform(-0.25, 0.25))
        level = 0.0
        shares: Sequence[float] = _FLAT
        if src.shape is Shape.STEADY:
            level = _power(src.level_db)
        elif src.shape is Shape.NOISE:
            level = _power(src.level_db + self._rng.uniform(-src.depth_db, src.depth_db))
        elif src.shape is Shape.MUSIC:
            level = _power(src.level_db)
            shares = music.band_powers(now - self._start, right=index % 2 == 1)
        return [level * share + noise * flat for share, flat in zip(shares, _FLAT, strict=True)]

    def levels(self, config: cm.RawConfig) -> tuple[list[float | None], list[bool], list[bool]]:
        """Return (levels_db per channel, limiter active per output, compressor active per output).

        ``None`` here means silence; it is rendered at the meter floor.
        """
        now = self._now()
        elapsed, self._last = max(0.0, now - self._last), now
        inputs: list[float | None] = []  # the input meters: after the gain, before the mute
        routed: list[list[float] | None] = []  # what each input sends to the matrix, per band
        for i, ch in enumerate(config.inputs):
            gain = _power(gain_raw_to_db(ch.gain))
            bands = [gain * power for power in self.source_bands(i, now)]
            inputs.append(_db(sum(bands)))
            response = power_response(ch, self.profile)
            routed.append(
                None if ch.mute else [p * r for p, r in zip(bands, response, strict=True)]
            )
        outputs: list[float | None] = []
        limit: list[bool] = []
        comp: list[bool] = []
        for n, out in enumerate(config.outputs):
            response = power_response(out, self.profile)
            power = sum(
                _power(gain_raw_to_db(out.crosspoints[i]))
                * sum(p * r for p, r in zip(bands, response, strict=True))
                for i, bands in enumerate(routed)
                if bands is not None and out.matrix >> i & 1
            )
            level = None if out.mute else _db(power * _power(gain_raw_to_db(out.gain)))
            c, lim = out.compressor, out.limiter
            over = 0.0  # without a signal, both let go
            if level is not None:
                over = level - compress(level, threshold_raw_to_db(c.threshold), c.ratio, c.knee)
            reduction = self._comp[n].follow(over, elapsed, c.attack, c.release)
            comp.append(level is not None and max(over, reduction) >= ACTIVE_FROM_DB)
            if level is not None:
                level -= reduction
            over = 0.0 if level is None else max(0.0, level - threshold_raw_to_db(lim.threshold))
            reduction = self._limit[n].follow(over, elapsed, lim.attack, lim.release)
            limit.append(level is not None and max(over, reduction) >= ACTIVE_FROM_DB)
            outputs.append(None if level is None else level - reduction)
        return inputs + outputs, limit, comp

    def render(self, config: cm.RawConfig) -> bytes:
        """Meter frame data (without the opcode) for the live config."""
        levels, limit, comp = self.levels(config)
        floor = self.profile.meter_floor_db
        rendered: list[float | None] = [floor if lv is None else lv for lv in levels]
        if self.nan_next:
            self.nan_next = False
            rendered = [None] * len(rendered)
        return encode_meters(rendered, self.profile, limit=limit, comp=comp)
