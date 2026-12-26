"""Filter magnitudes and dynamics curves used by the simulated meters."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.codecs import eq_gain_db_to_raw, freq_hz_to_raw, q_to_raw
from tracks_dsp_controller.protocol.profile import load_profile
from tracks_dsp_controller.simulator.filters import (
    BANDS_HZ,
    compress,
    low_pass,
    peq_band,
    power_response,
)

P = load_profile()
CONFIG = cm.default_config()


def db(magnitude: float) -> float:
    return 20 * math.log10(magnitude)


@pytest.mark.parametrize("slope", P.slopes[1:])
def test_low_pass_slopes(slope: str) -> None:
    per_octave = int(slope[3:]) / 6 * db(2)  # "6 dB/oct" is 6.02 dB per octave and order
    at_cutoff = -6.02 if slope.startswith("LR") else -3.01
    assert db(low_pass(slope, 1.0)) == pytest.approx(at_cutoff, abs=0.01)
    assert db(low_pass(slope, 0.01)) == pytest.approx(0.0, abs=0.01)
    assert db(low_pass(slope, 100) / low_pass(slope, 200)) == pytest.approx(per_octave, abs=0.05)


def test_slope_off() -> None:
    assert low_pass("Off", 100.0) == 1.0


@pytest.mark.parametrize(
    ("name", "low", "centre", "high"),
    [
        ("Peak", 0, 6, 0),
        ("Low Shelf", 6, 3, 0),
        ("High Shelf", 0, 3, 6),
        ("LP -6dB", 0, -3.01, -60),
        ("LP -12dB", 0, -3.01, -120),
        ("HP -6dB", -60, -3.01, 0),
        ("HP -12dB", -120, -3.01, 0),
        ("Allpass 1", 0, 0, 0),
        ("Allpass 2", 0, 0, 0),
    ],
)
def test_peq_types(name: str, low: float, centre: float, high: float) -> None:
    assert name in P.peq_types
    for w, expected in ((0.001, low), (1.0, centre), (1000.0, high)):
        assert db(peq_band(name, w, 6.0, math.sqrt(0.5))) == pytest.approx(expected, abs=0.02)


def test_channel_response() -> None:
    at_1k = BANDS_HZ.index(1000)
    flat = CONFIG.inputs[0]
    assert power_response(flat, P) == pytest.approx([1.0] * len(BANDS_HZ))

    geq = tuple(eq_gain_db_to_raw(6.0 if i == at_1k else 0.0) for i in range(P.geq_bands))
    boosted = power_response(replace(flat, geq=geq), P)
    assert 10 * math.log10(boosted[at_1k]) == pytest.approx(6.0, abs=0.01)
    assert boosted[0] == pytest.approx(1.0, abs=0.01)

    band = cm.RawPeqBand(eq_gain_db_to_raw(-6.0), freq_hz_to_raw(1000, P), q_to_raw(1.0, P), 0)
    out = replace(CONFIG.outputs[0], peq=(band,))
    assert 10 * math.log10(power_response(out, P)[at_1k]) == pytest.approx(-6.0, abs=0.05)
    for bypassed in (
        replace(out, peq_bypass=True),
        replace(out, peq=(replace(band, bypass=True),)),
    ):
        assert power_response(bypassed, P)[at_1k] == 1.0


def test_compressor_curve() -> None:
    limit = 15  # raw ratios: 9 = 1:4, 15 = Limit
    assert compress(-20.0, -10.0, 9, 0) == -20.0
    assert compress(-2.0, -10.0, 9, 0) == pytest.approx(-8.0)
    assert compress(-2.0, -10.0, limit, 0) == -10.0
    assert compress(5.0, -10.0, 0, 0) == 5.0  # 1:1
    assert compress(-10.0, -10.0, limit, 8) == pytest.approx(-11.0)  # middle of the soft knee
