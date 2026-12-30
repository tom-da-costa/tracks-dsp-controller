"""What the meters showed, per channel: highest level, and for CLIP, the limiter and the
compressor, how many times each came on, for how long in all, the share of the time and the longest
at a stretch.

Two periods are counted: since the last reset, and a sliding one (the last ``window_s`` seconds),
which a reset does not touch.

Counted on the server from its own meter polls, so that every client sees the same numbers and
nothing is missed while a tab is hidden or a phone asleep. In memory only.

* A **stretch** is a run of polls in a row with the indicator on; one poll with it off ends it. The
  count is the number of stretches, not of polls.
* Its **duration** adds up the time between two polls when the second one has the indicator on. The
  meters are a sample (5 Hz by default): what happens between two polls is not seen.
* A stretch that began before the period, but was still going on in it, counts: for its part inside
  the period.
* The **percentage** is the share of the time with sound (level above ``SOUND_DB``), so that the
  sound check and the breaks do not water it down.
* **Held**: on for more than ``HELD_S`` at a stretch. On music, a compressor that flickers can be on
  most of the time too: what tells it from one that stays on is that it goes off between two hits.
* After ``MAX_GAP_S`` without meters (the DSP was away), nothing is known of the time between: it is
  not counted, and no stretch goes on across it.
"""

from __future__ import annotations

import re
import time
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from operator import itemgetter
from typing import Any

from tracks_dsp_controller.protocol.meters import MeterReading

MAX_GAP_S = 2.5  # the slowest meter rate is 1 Hz
HELD_S = 1.0  # longer than this at a stretch: it stays on, it does not flicker
SOUND_DB = -60.0  # as SIG by default; an unconnected input reads about -86 dBu
WINDOW_DEFAULT_S = 60
WINDOW_RANGE_S = (10, 3600)

_PATH = re.compile(r"(inputs|outputs)\.(\d{1,3})", re.ASCII)


@dataclass(frozen=True, slots=True)
class Activity:
    """What an indicator did over a period."""

    count: int
    total_s: float
    longest_s: float
    held_s: float  # in stretches longer than HELD_S

    def as_dict(self, sound_s: float) -> dict[str, Any]:
        def percent(seconds: float) -> float:
            return round(min(100.0, 100 * seconds / sound_s), 1) if sound_s > 0 else 0.0

        return {
            "count": self.count,
            "percent": percent(self.total_s),
            "held_percent": percent(self.held_s),
            "total_s": round(self.total_s, 1),
            "longest_s": round(self.longest_s, 1),
        }


def _held(length: float) -> float:
    """The part of a stretch that counts as held: all of it, or nothing."""
    return length if length > HELD_S + 1e-6 else 0.0  # five polls of 0.2 s are not more than 1 s


class Stretches:
    """The stretches of the last hour, whatever the sliding period is: a longer one then shows at
    once what happened before it was set."""

    def __init__(self) -> None:
        # One entry per stretch, oldest first.
        self._starts: list[float] = []
        self._ends: list[float] = []
        self._lengths: list[float] = []
        # Sums over the previous ones: of their lengths, and of those of the held ones.
        self._before: list[float] = []
        self._held_before: list[float] = []

    def begin(self, start: float, end: float) -> None:
        if self._ends and self._ends[0] < end - 1.1 * WINDOW_RANGE_S[1]:  # in blocks
            old = bisect_right(self._ends, end - WINDOW_RANGE_S[1])
            for values in (
                self._starts, self._ends, self._lengths, self._before, self._held_before
            ):  # fmt: skip
                del values[:old]
        last = self._lengths[-1] if self._lengths else 0.0
        self._before.append(self._before[-1] + last if self._before else 0.0)
        self._held_before.append(self._held_before[-1] + _held(last) if self._held_before else 0.0)
        self._starts.append(start)
        self._ends.append(end)
        self._lengths.append(end - start)

    def extend(self, end: float) -> None:
        self._ends[-1] = end
        self._lengths[-1] = end - self._starts[-1]

    def after(self, since: float) -> Activity:
        """Count, total and longest from ``since`` on."""
        first = bisect_right(self._ends, since)
        count = len(self._ends) - first
        if count == 0:
            return Activity(0, 0.0, 0.0, 0.0)
        cut = max(0.0, since - self._starts[first])  # the part of the first one before the period
        total = self._before[-1] + self._lengths[-1] - self._before[first] - cut
        held = self._held_before[-1] + _held(self._lengths[-1]) - self._held_before[first]
        if _held(self._lengths[first]):
            held -= cut
        longest = max(self._lengths[first + 1 :], default=0.0)
        return Activity(count, total, max(longest, self._lengths[first] - cut), held)


class Peaks:
    """The highest level of each second of the last hour."""

    def __init__(self) -> None:
        self._clocks: list[float] = []  # when each second began
        self._peaks: list[tuple[float, float]] = []  # (level, Unix time)

    def add(self, level: float, clock: float, now: float) -> None:
        if self._clocks and clock - self._clocks[-1] < 1:
            self._peaks[-1] = max(self._peaks[-1], (level, now), key=itemgetter(0))
            return
        if self._clocks and self._clocks[0] < clock - 1.1 * WINDOW_RANGE_S[1]:  # in blocks
            old = bisect_right(self._clocks, clock - WINDOW_RANGE_S[1])
            del self._clocks[:old], self._peaks[:old]
        self._clocks.append(clock)
        self._peaks.append((level, now))

    def after(self, since: float) -> dict[str, float | None]:
        first = bisect_right(self._clocks, since)
        level, at = max(self._peaks[first:], default=(None, None), key=itemgetter(0))
        return {"peak_db": None if level is None else round(level, 1), "peak_at": at}


@dataclass(slots=True)
class Indicator:
    """CLIP, the limiter or the compressor of one channel, or whether it has sound."""

    lit: bool = False  # at the last poll
    stretches: Stretches = field(default_factory=Stretches)
    # Since the last reset:
    count: int = 0
    total_s: float = 0.0
    longest_s: float = 0.0
    held_s: float = 0.0  # in stretches longer than HELD_S, the one under way excepted
    last_at: float | None = None  # when it last came on (Unix time)
    counted: bool = False  # the stretch under way is in `count`
    run_s: float = 0.0  # its length

    def add(self, on: bool, previous: float, clock: float, now: float) -> None:
        """A poll at ``clock``, the one before it being at ``previous``."""
        if not on:
            self.stop()
            return
        if self.lit:
            self.stretches.extend(clock)
        else:
            self.stretches.begin(previous, clock)
            self.lit = True
        if not self.counted:
            self.counted = True
            self.count += 1
            self.last_at = now
        self.total_s += clock - previous
        self.run_s += clock - previous
        self.longest_s = max(self.longest_s, self.run_s)

    def stop(self) -> None:
        self.held_s += _held(self.run_s)
        self.lit = self.counted = False
        self.run_s = 0.0

    def reset(self) -> None:
        self.count, self.last_at = 0, None
        self.total_s = self.longest_s = self.held_s = 0.0
        self.counted, self.run_s = False, 0.0  # still on: it came on since the reset

    def as_dict(self, sound_s: float) -> dict[str, Any]:
        held = self.held_s + _held(self.run_s)
        activity = Activity(self.count, self.total_s, self.longest_s, held)
        return {**activity.as_dict(sound_s), "last_at": self.last_at}


@dataclass(slots=True)
class ChannelCounters:
    since: float  # Unix time of the last reset (or of the start)
    by: str | None = None  # who reset it
    peak_db: float | None = None  # highest level; None = no level read yet
    peak_at: float | None = None  # when
    peaks: Peaks = field(default_factory=Peaks)  # for the sliding period
    sound: Indicator = field(default_factory=Indicator)
    clip: Indicator = field(default_factory=Indicator)
    limit: Indicator | None = None  # None: not reported (an input)
    comp: Indicator | None = None

    def indicators(self) -> list[Indicator]:
        return [i for i in (self.sound, self.clip, self.limit, self.comp) if i is not None]

    def as_dict(self, window_start: float) -> dict[str, Any]:
        named = {"clip": self.clip, "limit": self.limit, "comp": self.comp}
        recent_sound = self.sound.stretches.after(window_start).total_s
        return {
            "since": self.since,
            "by": self.by,
            "peak_db": None if self.peak_db is None else round(self.peak_db, 1),
            "peak_at": self.peak_at,
            "sound_s": round(self.sound.total_s, 1),
            **{name: i and i.as_dict(self.sound.total_s) for name, i in named.items()},
            "recent": {
                **self.peaks.after(window_start),
                "sound_s": round(recent_sound, 1),
                **{
                    name: i and i.stretches.after(window_start).as_dict(recent_sound)
                    for name, i in named.items()
                },
            },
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
        self._window_s = WINDOW_DEFAULT_S
        self.inputs: list[ChannelCounters] = []
        self.outputs: list[ChannelCounters] = []
        self.resize(inputs, outputs)

    @property
    def window_s(self) -> int:
        """Length of the sliding period."""
        return self._window_s

    @window_s.setter
    def window_s(self, seconds: int) -> None:
        self._window_s = min(WINDOW_RANGE_S[1], max(WINDOW_RANGE_S[0], seconds))

    def resize(self, inputs: int, outputs: int) -> None:
        """Another model was detected: start again, unless it has the same channels."""
        if (len(self.inputs), len(self.outputs)) == (inputs, outputs):
            return
        since = self._now()
        self.inputs = [ChannelCounters(since) for _ in range(inputs)]
        self.outputs = [ChannelCounters(since) for _ in range(outputs)]
        self._last = None

    def as_dict(self) -> dict[str, Any]:
        """Both periods, the sliding one ending now."""
        start = self._clock() - self._window_s
        return {
            "inputs": [channel.as_dict(start) for channel in self.inputs],
            "outputs": [channel.as_dict(start) for channel in self.outputs],
        }

    def add(self, reading: MeterReading) -> None:
        clock, now = self._clock(), self._now()
        previous = clock if self._last is None else self._last
        channels = [*self.inputs, *self.outputs]
        if clock - previous > MAX_GAP_S:
            previous = clock
            for channel in channels:
                for indicator in channel.indicators():
                    indicator.stop()
        self._last = clock
        for channel, level, clip in zip(channels, reading.levels_db, reading.clip, strict=False):
            if level is not None:
                channel.peaks.add(level, clock, now)
                if channel.peak_db is None or level > channel.peak_db:
                    channel.peak_db, channel.peak_at = level, now
            # No data: not the end of a clip.
            sound = channel.sound.lit if level is None else level > SOUND_DB
            channel.sound.add(sound, previous, clock, now)
            on = channel.clip.lit if level is None else clip
            channel.clip.add(on, previous, clock, now)
        for index, output in enumerate(self.outputs):
            if reading.limit is not None and index < len(reading.limit):
                output.limit = output.limit or Indicator()
                output.limit.add(reading.limit[index], previous, clock, now)
            if reading.comp is not None and index < len(reading.comp):
                output.comp = output.comp or Indicator()
                output.comp.add(reading.comp[index], previous, clock, now)

    def reset(self, paths: Sequence[str] | None, by: str) -> None:
        """Start again on these channels ("inputs.0", "outputs.3"), or on all of them (None). The
        sliding period goes on.

        Raises ``ValueError`` on an unknown channel; nothing is then reset.
        """
        if paths is None:
            channels = [*self.inputs, *self.outputs]
        else:
            channels = [self._channel(path) for path in paths]
        since = self._now()
        for channel in channels:
            channel.since, channel.by = since, by
            channel.peak_db = channel.peak_at = None
            for indicator in channel.indicators():
                indicator.reset()

    def _channel(self, path: str) -> ChannelCounters:
        if match := _PATH.fullmatch(path):
            side = self.inputs if match[1] == "inputs" else self.outputs
            index = int(match[2])
            if index < len(side):
                return side[index]
        raise ValueError(f"no such channel: {path!r}")
