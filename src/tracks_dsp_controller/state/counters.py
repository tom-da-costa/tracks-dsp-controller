"""What the meters showed since the last reset, per channel: highest level, clips, time spent
limiting and compressing.

Counted on the server from its own meter polls, so that every client sees the same numbers and
nothing is missed while a tab is hidden or a phone asleep. In memory only.

* A **clip** is counted when CLIP comes on (rising edge), not at each poll: a channel that stays
  above the clip level for ten polls clipped once. How long it lasted is counted apart.
* A **duration** adds up the time between two polls when the second one has the indicator on. The
  meters are a sample (5 Hz by default): what happens between two polls is not seen.
* The **longest** time is the longest run of polls in a row with the indicator on: one poll with it
  off ends the run.
* After ``MAX_GAP_S`` without meters (the DSP was away), nothing is known of the time between:
  it is not counted, a CLIP that is on is a new one, and no run goes on across it.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from tracks_dsp_controller.protocol.meters import MeterReading

MAX_GAP_S = 2.5  # the slowest meter rate is 1 Hz

_PATH = re.compile(r"(inputs|outputs)\.(\d{1,3})", re.ASCII)


@dataclass(slots=True)
class ActiveTime:
    """How long an indicator was on."""

    total_s: float = 0.0
    longest_s: float = 0.0  # at a stretch
    run_s: float = 0.0  # the stretch under way

    def add(self, on: bool, elapsed: float) -> None:
        if not on:
            self.run_s = 0.0
            return
        self.total_s += elapsed
        self.run_s += elapsed
        self.longest_s = max(self.longest_s, self.run_s)


def _seconds(name: str, active: ActiveTime | None) -> dict[str, float | None]:
    return {
        f"{name}_s": None if active is None else round(active.total_s, 1),
        f"{name}_max_s": None if active is None else round(active.longest_s, 1),
    }


@dataclass(slots=True)
class ChannelCounters:
    since: float  # Unix time of the last reset (or of the start)
    by: str | None = None  # who reset it
    peak_db: float | None = None  # highest level; None = no level read yet
    peak_at: float | None = None  # when
    clips: int = 0
    clip: ActiveTime = field(default_factory=ActiveTime)
    clip_at: float | None = None  # when the last clip began
    limit: ActiveTime | None = None  # None: not reported (an input)
    comp: ActiveTime | None = None
    clipping: bool = False  # at the last poll

    def as_dict(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "by": self.by,
            "peak_db": None if self.peak_db is None else round(self.peak_db, 1),
            "peak_at": self.peak_at,
            "clips": self.clips,
            "clip_at": self.clip_at,
            **_seconds("clip", self.clip),
            **_seconds("limit", self.limit),
            **_seconds("comp", self.comp),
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
                for active in (channel.clip, channel.limit, channel.comp):
                    if active is not None:
                        active.run_s = 0.0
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
                self.changed = True
            channel.clip.add(clip, elapsed)
            channel.clipping = clip
        for index, output in enumerate(self.outputs):
            output.limit = self._acting(output.limit, reading.limit, index, elapsed)
            output.comp = self._acting(output.comp, reading.comp, index, elapsed)

    def _acting(
        self, active: ActiveTime | None, flags: Sequence[bool] | None, index: int, elapsed: float
    ) -> ActiveTime | None:
        if flags is None or index >= len(flags):
            return active
        if active is None:
            self.changed = True
            active = ActiveTime()
        if flags[index] and elapsed > 0:
            self.changed = True
        active.add(flags[index], elapsed)
        return active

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
            channel.clips, channel.clip = 0, ActiveTime()
            channel.limit = None if channel.limit is None else ActiveTime()
            channel.comp = None if channel.comp is None else ActiveTime()
            channel.clipping = False  # still clipping: it clipped since the reset
        self.changed = True

    def _channel(self, path: str) -> ChannelCounters:
        if match := _PATH.fullmatch(path):
            side = self.inputs if match[1] == "inputs" else self.outputs
            index = int(match[2])
            if index < len(side):
                return side[index]
        raise ValueError(f"no such channel: {path!r}")
