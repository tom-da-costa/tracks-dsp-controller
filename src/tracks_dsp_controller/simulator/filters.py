"""What a channel's filters and dynamics do to a level, for the simulated meters.

Same textbook definitions as the graphs of the UI (``web/src/lib/response.ts`` and
``dynamics.ts``), evaluated at the centre of each third-octave band: how the 408 implements its
filters is not documented.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from functools import lru_cache

from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.codecs import (
    COMPRESSOR_RATIOS,
    eq_gain_raw_to_db,
    freq_raw_to_hz,
    q_raw_to_q,
)
from tracks_dsp_controller.protocol.profile import ProtocolProfile

# Third-octave centres: the bands of the simulated signals, and those of the 408's graphic EQ.
BANDS_HZ: tuple[float, ...] = (
    20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250,
    1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000,
)  # fmt: skip

_GEQ_Q = 1 / (2 * math.sinh(math.log(2) / 6))  # one-third octave, about 4.32

# Reverse Bessel polynomials, highest power first.
_BESSEL: dict[int, tuple[int, ...]] = {
    1: (1, 1),
    2: (1, 3, 3),
    3: (1, 6, 15, 15),
    4: (1, 10, 45, 105, 105),
    5: (1, 15, 105, 420, 945, 945),
    6: (1, 21, 210, 1260, 4725, 10395, 10395),
    7: (1, 28, 378, 3150, 17325, 62370, 135135, 135135),
    8: (1, 36, 630, 6930, 51975, 270270, 945945, 2027025, 2027025),
}


def _poly(coefficients: Sequence[float], w: float) -> complex:
    result = 0j
    for c in coefficients:
        result = result * 1j * w + c
    return result


def _ratio(num: Sequence[float], den: Sequence[float], w: float) -> float:
    return abs(_poly(num, w)) / abs(_poly(den, w))


def _bessel(order: int, w: float) -> float:
    p = _BESSEL[order]
    return p[-1] / abs(_poly(p, w))


@lru_cache
def _bessel_cutoff(order: int) -> float:
    """Frequency factor that puts the -3 dB point of a Bessel filter at 1."""
    lo, hi = 0.01, 100.0
    for _ in range(60):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if _bessel(order, mid) > math.sqrt(0.5) else (lo, mid)
    return lo


def low_pass(slope: str, x: float) -> float:
    """Magnitude of a low-pass (``"LR-24"``…) at x = f / fc; a high-pass is the same at 1 / x."""
    match = re.fullmatch(r"(BW|BL|LR)-(\d+)", slope)
    if match is None:  # "Off"
        return 1.0
    order = max(1, int(match[2]) // 6)
    if match[1] == "BL":
        return _bessel(order, x * _bessel_cutoff(order))
    if match[1] == "LR":  # two cascaded Butterworth of half the order
        return 1 / (1 + x**order)
    return 1 / math.sqrt(1 + x ** (2 * order))


def peq_band(type_name: str, w: float, gain_db: float, q: float) -> float:
    """Magnitude of a parametric band at w = f / f0."""
    a = 10 ** (gain_db / 40)
    name = type_name.lower()
    if name.startswith("peak"):
        return _ratio((1, a / q, 1), (1, 1 / (a * q), 1), w)
    k = math.sqrt(a) / q
    if name == "low shelf":
        return a * _ratio((1, k, a), (a, k, 1), w)
    if name == "high shelf":
        return a * _ratio((a, k, 1), (1, k, a), w)
    if name.startswith(("lp", "hp")):
        x = w if name.startswith("lp") else 1 / w
        return _ratio((1,), (1, 1 / q, 1) if "12" in name else (1, 1), x)
    return 1.0  # all-pass


@lru_cache(maxsize=64)  # called for every channel of every meter frame
def power_response(ch: cm.RawInput | cm.RawOutput, profile: ProtocolProfile) -> tuple[float, ...]:
    """Power gain of a channel's crossover, PEQ and graphic EQ in each band of ``BANDS_HZ``."""
    x = ch.crossover
    hpf, lpf = (freq_raw_to_hz(raw, profile) for raw in (x.hpf_freq, x.lpf_freq))
    hpf_slope, lpf_slope = (
        profile.slopes[raw] if raw < len(profile.slopes) else "Off"
        for raw in (x.hpf_slope, x.lpf_slope)
    )
    # (type, centre, gain, Q) of the bands that do something
    bands = [
        (
            profile.peq_types[b.type],
            freq_raw_to_hz(b.freq, profile),
            eq_gain_raw_to_db(b.gain),
            q_raw_to_q(b.q, profile),
        )
        for b in ch.peq
        if not (ch.peq_bypass or b.bypass) and b.type < len(profile.peq_types)
    ]
    if isinstance(ch, cm.RawInput):
        bands += [
            ("Peak", centre, eq_gain_raw_to_db(raw), _GEQ_Q)
            for centre, raw in zip(BANDS_HZ, ch.geq, strict=False)
        ]
    bands = [b for b in bands if b[2] != 0 or b[0].lower().startswith(("lp", "hp"))]
    response = []
    for f in BANDS_HZ:
        magnitude = low_pass(hpf_slope, hpf / f) * low_pass(lpf_slope, f / lpf)
        for type_name, centre, gain_db, q in bands:
            magnitude *= peq_band(type_name, f / centre, gain_db, q)
        response.append(magnitude**2)
    return tuple(response)


def _ratio_slope(raw: int) -> float:
    """Slope above the threshold: 1 for "1:1", 0.25 for "1:4", 0 for "Limit"."""
    name = COMPRESSOR_RATIOS[min(raw, len(COMPRESSOR_RATIOS) - 1)]
    return 0.0 if name == "Limit" else 1 / float(name.partition(":")[2])


def compress(db: float, threshold: float, ratio_raw: int, knee: float) -> float:
    """Static curve of the output compressor (soft knee centred on the threshold)."""
    slope = _ratio_slope(ratio_raw)
    over = db - threshold
    if over <= -knee / 2:
        return db
    if over >= knee / 2:
        return threshold + over * slope
    return db + (slope - 1) * (over + knee / 2) ** 2 / (2 * knee)
