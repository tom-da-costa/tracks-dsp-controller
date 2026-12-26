"""The simulated club track: tempo, arrangement, spectrum, reproducibility."""

from __future__ import annotations

import math

import pytest

from tracks_dsp_controller.simulator import music
from tracks_dsp_controller.simulator.filters import BANDS_HZ


def start_of(name: str) -> float:
    """Time of the first section with this name."""
    bars = 0
    for section in music.ARRANGEMENT:
        if section.name == name:
            return bars * music.STEPS_PER_BAR * music.STEP_S
        bars += section.bars
    raise AssertionError(name)


def power(t: float, low: float = 0, high: float = math.inf, *, right: bool = False) -> float:
    bands = music.band_powers(t, right=right)
    return sum(p for f, p in zip(BANDS_HZ, bands, strict=True) if low <= f <= high)


def mean_db(name: str, low: float = 0, high: float = math.inf) -> float:
    """Mean level of 8 bars of a section."""
    t0 = start_of(name)
    count = 400
    step = 8 * music.STEPS_PER_BAR * music.STEP_S / count
    return 10 * math.log10(sum(power(t0 + i * step, low, high) for i in range(count)) / count)


def test_drop_is_the_reference_level() -> None:
    assert mean_db("drop") == pytest.approx(0.0, abs=0.7)


def test_sections() -> None:
    assert mean_db("drop", high=100) - mean_db("break", high=100) > 20  # no kick, no bass
    assert mean_db("break", 300, 3000) == pytest.approx(mean_db("drop", 300, 3000), abs=4)
    assert music.section_at(start_of("build") + 0.01).name == "build"
    assert music.section_at(music.SONG_S + 0.01).name == "intro"


def test_kick_on_every_beat() -> None:
    beat = 60 / music.BPM
    t0 = start_of("intro") + 4 * beat
    for n in range(8):
        hit = power(t0 + n * beat + 0.001, high=100)
        before = power(t0 + (n + 1) * beat - 0.001, high=100)
        assert 10 * math.log10(hit / before) > 6


def test_reproducible_but_not_identical_in_the_next_loop() -> None:
    t = start_of("drop") + 3.21
    assert list(music.band_powers(t)) == list(music.band_powers(t))
    assert power(t) != power(t + music.SONG_S)
    assert power(t) == pytest.approx(power(t + music.SONG_S), rel=0.5)


def test_stereo() -> None:
    times = [start_of("drop") + i * 0.7 for i in range(60)]
    for t in times:
        assert power(t, high=63) == pytest.approx(power(t, high=63, right=True), rel=0.02)
    apart = [abs(10 * math.log10(power(t, 6000) / power(t, 6000, right=True))) for t in times]
    assert 0.5 < max(apart) < 4
