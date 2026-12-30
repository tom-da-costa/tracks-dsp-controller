"""Named simulator setups (``sim --scenario NAME``, ``serve --demo-scenario NAME``)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from tracks_dsp_controller.protocol import config_map as cm
from tracks_dsp_controller.protocol.codecs import (
    COMPRESSOR_RATIOS,
    freq_hz_to_raw,
    threshold_db_to_raw,
    time_ms_to_raw,
)
from tracks_dsp_controller.simulator.device import SimulatedDevice
from tracks_dsp_controller.simulator.faults import Faults
from tracks_dsp_controller.simulator.meters import Shape, Source

OFF, BW24, LR24 = 0, 8, 10  # raw slopes (index in the profile's list)
IN_A, IN_B, IN_C, IN_D = 1, 2, 4, 8  # matrix bits

# One (name, inputs, high-pass, low-pass) per output, from Out1; a filter is (Hz, slope).
Way = tuple[str, int, tuple[float, int], tuple[float, int]]
FOUR_WAY: list[Way] = [
    ("Sub", IN_A | IN_B, (30, BW24), (80, LR24)),
    ("Kick", IN_A | IN_B, (80, LR24), (180, LR24)),
    ("Mid L", IN_A, (180, LR24), (1200, LR24)),
    ("High L", IN_A, (1200, LR24), (20000, OFF)),
    ("Mid R", IN_B, (180, LR24), (1200, LR24)),
    ("High R", IN_B, (1200, LR24), (20000, OFF)),
]
TWO_WAY: list[Way] = [
    ("SubL", IN_A, (25, BW24), (90, LR24)),
    ("SubR", IN_B, (25, BW24), (90, LR24)),
    ("TopL", IN_A, (90, LR24), (20000, OFF)),
    ("TopR", IN_B, (90, LR24), (20000, OFF)),
]

# Compressor threshold (dBu) of each way of the 4-way system, as the app's Limiter calc gives it
# for these speakers: amplifier 4200 W, 41 dB of gain; hard limiter, rounded down.
FOUR_WAY_THRESHOLDS = {
    "Sub": 0.5,  # 1700 W AES, 8 ohm, open load
    "Kick": -7.5,  # 800 W AES, 4 ohm, closed load
    "Mid": -7.5,  # 800 W AES, 4 ohm, closed load
    "High": -12.0,  # 100 W AES, 8 ohm, open load
}
LIMITER_ABOVE_COMP_DB = 6.0
# Compressor attack (ms) of each way, as Limiter calc suggests: the lower the band, the slower.
FOUR_WAY_ATTACKS_MS = {"Sub": 350, "Kick": 300, "Mid": 250, "High": 150}


def _protect(output: cm.RawOutput, threshold_db: float, attack_ms: float) -> cm.RawOutput:
    """The settings that Limiter calc applies (web/src/lib/limiter.ts): the compressor holds the
    level at the threshold, the limiter is a safety net above it."""
    attack, release = time_ms_to_raw(1), time_ms_to_raw(1000)
    return replace(
        output,
        compressor=cm.RawCompressor(
            ratio=COMPRESSOR_RATIOS.index("Limit"),
            attack=time_ms_to_raw(attack_ms),
            release=release,
            knee=0,
            threshold=threshold_db_to_raw(threshold_db),
        ),
        limiter=replace(
            output.limiter,
            attack=attack,
            release=release,
            threshold=threshold_db_to_raw(threshold_db + LIMITER_ABOVE_COMP_DB),
        ),
    )


def _system_name(device: SimulatedDevice) -> str:
    return "Demo 4-way" if device.layout.outputs >= 6 else "Demo 2-way"


def _system(name: str, device: SimulatedDevice) -> cm.RawConfig:
    """A system on In A/B (left / right): 4-way on Out1-6 (mono sub and kick, stereo mid and high),
    or stereo 2-way on Out1-4 for a 4-output model. On a 4 x 8 model, Out7/8 are monitors fed by
    In C/D."""
    p = device.profile
    base = cm.default_config(name, device.layout)
    ways = FOUR_WAY if device.layout.outputs >= 6 else TWO_WAY
    outputs = list(base.outputs)
    for i, (label, matrix, (hpf, hpf_slope), (lpf, lpf_slope)) in enumerate(ways):
        outputs[i] = replace(
            outputs[i],
            name=label,
            matrix=matrix,
            crossover=cm.RawCrossover(
                freq_hz_to_raw(hpf, p), freq_hz_to_raw(lpf, p), hpf_slope, lpf_slope
            ),
            limiter=replace(outputs[i].limiter, threshold=threshold_db_to_raw(0.0)),
        )
        if ways is FOUR_WAY:
            way = label.split()[0]
            outputs[i] = _protect(outputs[i], FOUR_WAY_THRESHOLDS[way], FOUR_WAY_ATTACKS_MS[way])
    if device.layout.outputs >= 8 and device.layout.inputs >= 4:
        outputs[6] = replace(outputs[6], name="Mon L", matrix=IN_C)
        outputs[7] = replace(outputs[7], name="Mon R", matrix=IN_D)
    inputs = (
        replace(base.inputs[0], name="In Left"),
        replace(base.inputs[1], name="In Right"),
        *base.inputs[2:],
    )
    config = replace(base, marker=cm.MARKER_MODIFIED, inputs=inputs, outputs=tuple(outputs))
    return replace(config, image=cm.encode_config(config))


def demo(device: SimulatedDevice, faults: Faults) -> None:
    """Music on every input, a few named user presets, U01 active."""
    device.set_preset(1, _system(_system_name(device), device))
    mono = replace(cm.default_config("Mono Sub", device.layout), marker=cm.MARKER_MODIFIED)
    device.set_preset(2, replace(mono, image=cm.encode_config(mono)))
    device.load(1)


def silent(device: SimulatedDevice, faults: Faults) -> None:
    """Factory state, no signal."""
    for src in device.meters.sources:
        src.shape = Shape.SILENCE


def clipping(device: SimulatedDevice, faults: Faults) -> None:
    """Hot signal on In A: input clip, compressor active on the outputs it feeds."""
    demo(device, faults)
    device.meters.sources[0] = Source(Shape.STEADY, 24.0)  # above full scale (+20 dB)


def stress(device: SimulatedDevice, faults: Faults) -> None:
    """Demo plus latency, dropped and corrupt responses, NaN meter frames."""
    demo(device, faults)
    faults.extra_latency_s = 0.02
    faults.drop_rate = 0.05
    faults.corrupt_rate = 0.02
    faults.nan_meter_rate = 0.05


SCENARIOS: dict[str, Callable[[SimulatedDevice, Faults], None]] = {
    "demo": demo,
    "silent": silent,
    "clipping": clipping,
    "stress": stress,
}


def apply_scenario(name: str, device: SimulatedDevice, faults: Faults) -> None:
    try:
        SCENARIOS[name](device, faults)
    except KeyError:
        raise ValueError(f"unknown scenario {name!r}; choose from {sorted(SCENARIOS)}") from None
