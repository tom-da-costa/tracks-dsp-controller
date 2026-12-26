"""A synthetic club track (124 BPM, four on the floor) as levels per third-octave band.

No audio is computed: each part (kick, bass, hats…) is a pattern of hits on a grid of sixteenth
notes, a decay and a spectrum. The track is a pure function of time, so the meters are
reproducible and do not depend on how often they are polled. The arrangement lasts about 4 min 20
and loops; the small variations of the hits differ from one loop to the next.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from tracks_dsp_controller.simulator.filters import BANDS_HZ

BPM = 124
STEPS_PER_BAR = 16
STEP_S = 60 / BPM / 4  # a sixteenth note, about 0.12 s


def _spectrum(*points: tuple[float, float]) -> tuple[float, ...]:
    """Share of the power in each band, from (Hz, dB) points joined by straight lines on a log
    frequency axis; 24 dB/octave outside."""
    powers = []
    for f in BANDS_HZ:
        (first_hz, first_db), (last_hz, last_db) = points[0], points[-1]
        if f <= first_hz:
            db = first_db - 24 * math.log2(first_hz / f)
        elif f >= last_hz:
            db = last_db - 24 * math.log2(f / last_hz)
        else:
            (lo, lo_db), (hi, hi_db) = next((p, q) for p, q in pairwise(points) if p[0] <= f < q[0])
            db = lo_db + (hi_db - lo_db) * math.log(f / lo) / math.log(hi / lo)
        powers.append(10 ** (db / 10))
    total = sum(powers)
    return tuple(p / total for p in powers)


@dataclass(frozen=True, slots=True)
class Instrument:
    level_db: float  # mean level with a hit of full velocity on every step
    decay_s: float  # time constant of the power, the meter's own fall time included
    spectrum: tuple[float, ...]
    jitter_db: float = 1.0  # variation from one hit to the next
    width_db: float = 0.0  # slow left / right balance movement; 0 = mono


INSTRUMENTS: dict[str, Instrument] = {
    "kick": Instrument(
        3.0, 0.20, _spectrum((45, 0), (63, 0), (125, -7), (250, -18), (3000, -26), (5000, -32)), 0.5
    ),
    "bass": Instrument(-2.0, 0.16, _spectrum((40, -4), (55, 0), (110, -2), (220, -10), (900, -26))),
    "clap": Instrument(
        -3.0, 0.14, _spectrum((200, -8), (900, 0), (2000, 0), (8000, -8), (14000, -16)), 1.0, 0.5
    ),
    "hats": Instrument(-11.0, 0.10, _spectrum((3000, -16), (8000, 0), (14000, -2)), 2.0, 1.5),
    "synth": Instrument(
        -7.0, 0.30, _spectrum((160, -4), (400, 0), (1200, -3), (5000, -13), (12000, -24)), 1.5, 1.5
    ),
    "vocal": Instrument(
        -6.0, 0.25, _spectrum((180, -8), (400, 0), (1500, -3), (4000, -10), (10000, -20)), 3.0
    ),
    "riser": Instrument(-7.0, 0.40, _spectrum((500, -12), (3000, 0), (14000, -4)), 0.5, 1.0),
}


@dataclass(frozen=True, slots=True)
class Part:
    """What an instrument plays in a section. ``pattern``: one character per step, looped; ``.``
    is a rest, 9 full velocity and each digit below 2 dB less."""

    pattern: str
    gain_db: float = 0.0
    rise_db: float = 0.0  # how far below its gain the part starts; it climbs through the section


@dataclass(frozen=True, slots=True)
class Section:
    name: str
    bars: int
    parts: dict[str, Part]


_KICK = "9...9...9...9..."
_FOUR = _KICK * 7 + "9...9...9......."  # the last beat is dropped every 8 bars
_BASS = "..98..97..98..99"
_CLAP = "....9.......9..."
_HATS = "4.8.4.8.4.8.4.86"
_PUMP = "4689" * 4  # ducked by each kick
_VOCAL = "98.79.87.989.7.." + "9.8987.9.98.7..." + "." * 16 + "98.9.87.99.8...." + "." * 16
_ROLL = "9...9...9...9..." * 4 + "9.9.9.9.9.9.9.9." * 2 + "9" * 16 + "." * 16

_GROOVE = {"kick": Part(_FOUR), "bass": Part(_BASS), "clap": Part(_CLAP), "hats": Part(_HATS)}
_BREAK = {"synth": Part("9", 1.0), "vocal": Part(_VOCAL, 1.0), "hats": Part("4.6.", -4.0)}
_BUILD = {
    "kick": Part(_KICK * 6 + "." * 32, -3.0),
    "clap": Part(_ROLL, -2.0, 10.0),
    "synth": Part("9" * 124 + "....", 1.0),
    "riser": Part("9" * 124 + "....", 0.0, 24.0),
}
_DROP = {**_GROOVE, "synth": Part(_PUMP), "vocal": Part(_VOCAL, -2.0)}

ARRANGEMENT: tuple[Section, ...] = (
    Section("intro", 8, {"kick": Part(_FOUR), "hats": Part(_HATS)}),
    Section("verse", 16, {**_GROOVE, "synth": Part(_PUMP, -5.0)}),
    Section("break", 8, _BREAK),
    Section("build", 8, _BUILD),
    Section("drop", 32, _DROP),
    Section("break", 16, _BREAK),
    Section("build", 8, _BUILD),
    Section("drop", 32, _DROP),
    Section("outro", 8, {"kick": Part(_FOUR), "bass": Part(_BASS, -2.0), "hats": Part(_HATS)}),
)
SONG_STEPS = sum(s.bars for s in ARRANGEMENT) * STEPS_PER_BAR
SONG_S = SONG_STEPS * STEP_S


def _velocity(char: str) -> float:
    return 0.0 if char == "." else 10 ** ((int(char) - 9) * 2 / 10)


def _part_powers(name: str) -> tuple[float, ...]:
    """Power of an instrument's hit at each step of the song."""
    level_db = INSTRUMENTS[name].level_db
    powers: list[float] = []
    for section in ARRANGEMENT:
        steps = section.bars * STEPS_PER_BAR
        part = section.parts.get(name, Part("."))
        for i in range(steps):
            db = level_db + part.gain_db - part.rise_db * (1 - i / steps)
            powers.append(_velocity(part.pattern[i % len(part.pattern)]) * 10 ** (db / 10))
    return tuple(powers)


def section_at(t: float) -> Section:
    """The section playing at ``t`` seconds."""
    bar = t % SONG_S / STEP_S / STEPS_PER_BAR
    for section in ARRANGEMENT:
        if bar < section.bars:
            return section
        bar -= section.bars
    return ARRANGEMENT[-1]  # rounding at the very end of the loop


def _mean_drop_power() -> float:
    start = 0
    for section in ARRANGEMENT:
        steps = section.bars * STEPS_PER_BAR
        if section.name == "drop":
            return sum(sum(p[start : start + steps]) for p in _HITS.values()) / steps
        start += steps
    raise AssertionError("the arrangement has no drop")


_HITS: dict[str, tuple[float, ...]] = {name: _part_powers(name) for name in INSTRUMENTS}
_REFERENCE = _mean_drop_power()  # 0 dB = mean level of the drops


def _variation(part: int, step: int) -> float:
    """Reproducible pseudo-random number in -1..1 for a hit."""
    n = (step * 0x9E3779B1 + part * 0x85EBCA77 + 0x7ED55D16) & 0xFFFFFFFF
    n = ((n ^ n >> 15) * 0x2C1B3C6D) & 0xFFFFFFFF
    n = ((n ^ n >> 12) * 0x297A2D39) & 0xFFFFFFFF
    return (n ^ n >> 15) / 0x7FFFFFFF - 1


def _envelope(index: int, name: str, t: float) -> float:
    """Power of an instrument at ``t``: its recent hits, each decaying since it was played."""
    inst = INSTRUMENTS[name]
    hits = _HITS[name]
    now = math.floor(t / STEP_S)
    power = 0.0
    for step in range(now - math.ceil(8 * inst.decay_s / STEP_S), now + 1):
        if hit := hits[step % SONG_STEPS]:
            db = inst.jitter_db * _variation(index, step)
            power += hit * 10 ** (db / 10) * math.exp((step * STEP_S - t) / inst.decay_s)
    return power * STEP_S / inst.decay_s  # so that the mean does not depend on the decay


def band_powers(t: float, *, right: bool = False) -> Sequence[float]:
    """Power of the left or right channel in each band of ``BANDS_HZ`` at ``t`` seconds;
    the bands add up to about 1 (0 dB) on average in the drops."""
    total = [0.0] * len(BANDS_HZ)
    for index, (name, inst) in enumerate(INSTRUMENTS.items()):
        power = _envelope(index, name, t) / _REFERENCE
        if power == 0.0:
            continue
        balance = inst.width_db * math.sin(2 * math.pi * t / (11 + 3 * index))
        power *= 10 ** ((-balance if right else balance) / 10)
        for band, share in enumerate(inst.spectrum):
            total[band] += power * share
    return total
