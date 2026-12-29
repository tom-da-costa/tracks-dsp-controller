"""What the meters showed since the last reset, per channel: highest level, clips, time spent
limiting and compressing.

Counted on the server from its own meter polls, so that every client sees the same numbers and
nothing is missed while a tab is hidden or a phone asleep. In memory only.

* A **clip** is counted when CLIP comes on (rising edge), not at each poll: a channel that stays
  above the clip level for ten polls clipped once. How long it lasted is counted apart.
* A **duration** adds up the time between two polls when the second one has the indicator on. The
  meters are a sample (5 Hz by default): what happens between two polls is not seen.
* After ``MAX_GAP_S`` without meters (the DSP was away), nothing is known of the time between:
  it is not counted, and a CLIP that is on is a new one.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from tracks_dsp_controller.protocol.meters import MeterReading

MAX_GAP_S = 2.5  # the slowest meter rate is 1 Hz

_PATH = re.compile(r"(inputs|outputs)\.(\d{1,3})", re.ASCII)


@dataclass(slots=True)
class ChannelCounters:
    since: float  # Unix time of the last reset (or of the start)
    by: str | None = None  # who reset it
    peak_db: float | None = None  # highest level; None = no level read yet
    peak_at: float | None = None  # when
    clips: int = 0
    clip_s: float = 0.0
    clip_at: float | None = None  # when the last clip began
    limit_s: float | None = None  # None: not reported (an input)
    comp_s: float | None = None
    clipping: bool = False  # at the last poll

    def as_dict(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "by": self.by,
            "peak_db": None if self.peak_db is None else round(self.peak_db, 1),
            "peak_at": self.peak_at,
            "clips": self.clips,
            "clip_s": round(self.clip_s, 1),
            "clip_at": self.clip_at,
            "limit_s": None if self.limit_s is None else round(self.limit_s, 1),
            "comp_s": None if self.comp_s is None else round(self.comp_s, 1),
        }


class MeterCounters:
    """The counters of one DSP."""

    def __init__(
        self,
        inputs: int,
        outputs: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._clock = clock  # durations
        self._now = now  # what the clients show
        self._last: float | None = None  # clock of the last reading
        self.changed = False  # since the clients were told (cleared by whoever tells them)
        self.inputs: list[ChannelCounters] = []
        self.outputs: list[ChannelCounters] = []
        self.resize(inputs, outputs)

    def resize(self, inputs: int, outputs: int) -> None:
        """Another model was detected: start again, unless it has the same channels."""
        if (len(self.inputs), len(self.outputs)) == (inputs, outputs):
            return
        since = self._now()
        self.inputs = [ChannelCounters(since) for _ in range(inputs)]
        self.outputs = [ChannelCounters(since) for _ in range(outputs)]
        self._last = None
        self.changed = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "inputs": [channel.as_dict() for channel in self.inputs],
            "outputs": [channel.as_dict() for channel in self.outputs],
        }

    def add(self, reading: MeterReading) -> None:
        clock, now = self._clock(), self._now()
        elapsed = 0.0 if self._last is None else clock - self._last
        if elapsed > MAX_GAP_S:
            elapsed = 0.0
            for channel in (*self.inputs, *self.outputs):
                channel.clipping = False
        self._last = clock
        channels = (*self.inputs, *self.outputs)
        for channel, level, clip in zip(channels, reading.levels_db, reading.clip, strict=False):
            if level is None:
                continue  # no data: neither louder nor the end of a clip
            if channel.peak_db is None or level > channel.peak_db:
                channel.peak_db, channel.peak_at = level, now
                self.changed = True
            if clip:
                if not channel.clipping:
                    channel.clips += 1
                    channel.clip_at = now
                channel.clip_s += elapsed
                self.changed = True
            channel.clipping = clip
        for index, output in enumerate(self.outputs):
            output.limit_s = self._acting(output.limit_s, reading.limit, index, elapsed)
            output.comp_s = self._acting(output.comp_s, reading.comp, index, elapsed)

    def _acting(
        self, total: float | None, flags: Sequence[bool] | None, index: int, elapsed: float
    ) -> float | None:
        if flags is None or index >= len(flags):
            return total
        if total is None:
            self.changed = True
            total = 0.0
        if flags[index] and elapsed > 0:
            self.changed = True
            total += elapsed
        return total

    def reset(self, paths: Sequence[str] | None, by: str) -> None:
        """Start again on these channels ("inputs.0", "outputs.3"), or on all of them (None).

        Raises ``ValueError`` on an unknown channel; nothing is then reset.
        """
        if paths is None:
            channels = [*self.inputs, *self.outputs]
        else:
            channels = [self._channel(path) for path in paths]
        since = self._now()
        for channel in channels:
            channel.since, channel.by = since, by
            channel.peak_db = channel.peak_at = channel.clip_at = None
            channel.clips, channel.clip_s = 0, 0.0
            channel.limit_s = None if channel.limit_s is None else 0.0
            channel.comp_s = None if channel.comp_s is None else 0.0
            channel.clipping = False  # still clipping: it clipped since the reset
        self.changed = True

    def _channel(self, path: str) -> ChannelCounters:
        if match := _PATH.fullmatch(path):
            side = self.inputs if match[1] == "inputs" else self.outputs
            index = int(match[2])
            if index < len(side):
                return side[index]
        raise ValueError(f"no such channel: {path!r}")
