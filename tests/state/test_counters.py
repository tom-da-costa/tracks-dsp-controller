"""Counters of what the meters showed, since the last reset and lately (issue #68)."""

from random import Random
from typing import Any

import pytest

from tracks_dsp_controller.protocol.meters import MeterReading
from tracks_dsp_controller.state.counters import MAX_GAP_S, MeterCounters


class Rig:
    """Two inputs and two outputs, polled every 0.2 s."""

    def __init__(self) -> None:
        self.clock = 100.0
        self.wall = 1_000_000.0
        self.counters = MeterCounters(2, 2, clock=lambda: self.clock, now=lambda: self.wall)

    def wait(self, seconds: float) -> None:
        self.clock += seconds
        self.wall += seconds

    def poll(
        self,
        *levels: float | None,
        limit: tuple[bool, ...] | None = (False, False),
        comp: tuple[bool, ...] | None = (False, False),
        after: float = 0.2,
    ) -> None:
        self.wait(after)
        filled = (*levels, *(-90.0 for _ in range(4 - len(levels))))
        clip = tuple(level is not None and level >= 12 for level in filled)
        self.counters.add(MeterReading(filled, clip, limit, comp, None))

    def input(self, index: int = 0) -> dict[str, Any]:
        found: dict[str, Any] = self.counters.as_dict()["inputs"][index]
        return found

    def output(self, index: int = 0) -> dict[str, Any]:
        found: dict[str, Any] = self.counters.as_dict()["outputs"][index]
        return found


@pytest.fixture
def rig() -> Rig:
    return Rig()


def test_peak_is_the_highest_level_and_when(rig: Rig) -> None:
    assert rig.input()["peak_db"] is None
    rig.poll(-20)
    rig.poll(3.14)
    at = rig.wall
    rig.poll(-5)
    rig.poll(None)
    assert (rig.input()["peak_db"], rig.input()["peak_at"]) == (3.1, at)
    assert rig.input(1)["peak_db"] == -90


def activity(count: int, total: float, longest: float) -> dict[str, Any]:
    return {"count": count, "total_s": total, "longest_s": longest}


def since_reset(channel: dict[str, Any], name: str) -> dict[str, Any]:
    return without(channel[name], "last_at", "percent", "held_percent")


def without(counted: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {key: value for key, value in counted.items() if key not in keys}


def recent(channel: dict[str, Any], name: str = "clip") -> dict[str, Any]:
    return without(channel["recent"][name], "percent", "held_percent")


def test_counted_when_it_comes_on_not_at_each_poll(rig: Rig) -> None:
    rig.poll(0)
    rig.poll(13)
    first = rig.wall
    rig.poll(14)
    rig.poll(12)
    assert without(rig.input()["clip"], "percent", "held_percent") == {
        **activity(1, 0.6, 0.6),
        "last_at": first,
    }
    rig.poll(0)
    rig.poll(13)
    assert without(rig.input()["clip"], "percent", "held_percent") == {
        **activity(2, 0.8, 0.6),
        "last_at": rig.wall,
    }
    assert recent(rig.input()) == activity(2, 0.8, 0.6)
    assert without(rig.input(1)["clip"], "percent", "held_percent") == {
        **activity(0, 0, 0),
        "last_at": None,
    }


def test_a_reading_without_data_does_not_split_a_clip(rig: Rig) -> None:
    rig.poll(0)
    for level in (13, None, 13, 0, None, 0):
        rig.poll(level)
    assert since_reset(rig.input(), "clip") == activity(1, 0.6, 0.6)
    assert recent(rig.input()) == activity(1, 0.6, 0.6)


def test_limiter_and_compressor_are_counted_like_clips(rig: Rig) -> None:
    on, off = (True, False), (False, False)
    rig.poll()
    for flags in (on, on, on, off, on, on, off):
        rig.poll(limit=flags, comp=on)
    for counted in (rig.output(), rig.output()["recent"]):
        limit = {key: counted["limit"][key] for key in ("count", "total_s", "longest_s")}
        comp = {key: counted["comp"][key] for key in ("count", "total_s", "longest_s")}
        assert limit == activity(2, 1.0, 0.6)
        assert comp == activity(1, 1.4, 1.4)
    assert since_reset(rig.output(1), "limit") == activity(0, 0, 0)
    assert (rig.input()["limit"], rig.input()["comp"]) == (None, None)  # outputs only
    assert (rig.input()["recent"]["limit"], rig.input()["recent"]["comp"]) == (None, None)


def test_a_profile_without_limiter_flags_reports_none(rig: Rig) -> None:
    rig.poll(limit=None, comp=None)
    assert (rig.output()["limit"], rig.output()["recent"]["comp"]) == (None, None)


def test_time_without_meters_is_not_counted_and_ends_a_stretch(rig: Rig) -> None:
    rig.counters.window_s = 600  # longer than the gap
    rig.poll()
    rig.poll(13)
    rig.poll(13, after=MAX_GAP_S + 60)
    rig.poll(13, after=0.5)
    assert since_reset(rig.input(), "clip") == activity(2, 0.7, 0.5)
    assert recent(rig.input()) == activity(2, 0.7, 0.5)


# --- the sliding period ---------------------------------------------------------------------------
def test_the_sliding_period_forgets_what_the_reset_one_keeps(rig: Rig) -> None:
    rig.counters.window_s = 60
    rig.poll(0)
    for level in (13, 13, 13, 0, 13, 0):
        rig.poll(level, after=1)
    assert recent(rig.input()) == activity(2, 4, 3)
    rig.wait(55)  # the first second of the first clip is out: 2 s of it are left
    assert recent(rig.input()) == activity(2, 3, 2)
    rig.wait(2.5)  # the first clip is out
    assert recent(rig.input()) == activity(1, 1, 1)
    rig.wait(2)
    assert recent(rig.input()) == activity(0, 0, 0)
    assert since_reset(rig.input(), "clip") == activity(2, 4, 3)


def test_a_clip_that_never_ends_fills_the_sliding_period(rig: Rig) -> None:
    rig.counters.window_s = 60
    for _ in range(100):
        rig.poll(13, after=1)
    assert recent(rig.input()) == activity(1, 60, 60)
    assert since_reset(rig.input(), "clip") == activity(1, 99, 99)


def test_percentage_of_the_time_with_sound(rig: Rig) -> None:
    """Flickering and stuck: the count says the opposite of what matters, not the percentage."""
    rig.counters.window_s = 60
    rig.poll(after=1)
    on, off = (True, True), (False, True)
    for _ in range(10):
        rig.poll(0, 0, 0, 0, comp=on, after=1)
        rig.poll(0, 0, 0, 0, comp=off, after=1)
    for _ in range(20):
        rig.poll(after=1)  # a break: no sound, not counted
    for counted in (rig.output(0), rig.output(0)["recent"]):
        assert counted["sound_s"] == 20
        assert (counted["comp"]["count"], counted["comp"]["percent"]) == (10, 50)
    for counted in (rig.output(1), rig.output(1)["recent"]):
        assert (counted["comp"]["count"], counted["comp"]["percent"]) == (1, 100)
    rig.wait(30)  # the first 10 s with sound are out of the sliding period
    assert rig.output(0)["recent"]["sound_s"] == 10
    assert rig.output(0)["sound_s"] == 20
    rig.counters.reset(None, "Alice")
    assert rig.output(0)["sound_s"] == rig.output(0)["comp"]["percent"] == 0


def test_held_tells_a_compressor_that_stays_on_from_one_that_flickers(rig: Rig) -> None:
    """Both are on most of the time: the percentage does not tell them apart."""
    rig.counters.window_s = 60
    rig.poll()
    for i in range(60):  # Out 1: 1 s on, 0.2 s off. Out 2: 4.8 s on, 1.2 s off.
        rig.poll(0, 0, 0, 0, comp=(i % 6 != 5, i % 30 < 24))
    for of in (lambda channel: channel, lambda channel: channel["recent"]):
        flickers, stays = of(rig.output(0))["comp"], of(rig.output(1))["comp"]
        assert (flickers["percent"], flickers["held_percent"]) == (83.3, 0)
        assert (stays["percent"], stays["held_percent"]) == (80, 80)
    # Under way: held as soon as it lasts for more than two seconds.
    for _ in range(10):
        rig.poll(0, 0, 0, 0, comp=(True, False))
    assert rig.output(0)["comp"]["held_percent"] == 0
    rig.poll(0, 0, 0, 0, comp=(True, False))
    assert rig.output(0)["comp"]["held_percent"] == 15.5  # 2.2 s of 14.2 s
    assert rig.output(0)["recent"]["comp"]["held_percent"] == 15.5


def test_a_longer_period_shows_what_happened_before_it_was_set(rig: Rig) -> None:
    rig.counters.window_s = 60
    rig.poll(0)
    rig.poll(13)
    rig.poll(0)
    rig.wait(300)
    assert rig.input()["recent"]["clip"]["count"] == 0
    rig.counters.window_s = 600
    assert recent(rig.input()) == activity(1, 0.2, 0.2)


def test_the_highest_level_over_the_sliding_period(rig: Rig) -> None:
    rig.counters.window_s = 60
    assert rig.input()["recent"]["peak_db"] is None
    rig.poll(5)
    first = rig.wall
    rig.poll(3)
    rig.poll(4, after=30)
    lately = rig.input()["recent"]
    assert (lately["peak_db"], lately["peak_at"]) == (5, first)
    rig.wait(40)  # the first second is out
    lately = rig.input()["recent"]
    assert (lately["peak_db"], lately["peak_at"]) == (4, first + 30.2)
    rig.counters.reset(None, "Alice")
    assert rig.input()["recent"]["peak_db"] == 4  # a reset does not touch it
    rig.wait(60)
    assert rig.input()["recent"]["peak_db"] is None


def test_the_length_of_the_period_is_bounded(rig: Rig) -> None:
    assert rig.counters.window_s == 60
    for asked, got in ((1, 10), (90, 90), (10**9, 3600)):
        rig.counters.window_s = asked
        assert rig.counters.window_s == got


def test_the_sliding_period_agrees_with_a_plain_count_over_hours(rig: Rig) -> None:
    """Old stretches are thrown away in blocks: the sums must stay right."""
    rig.counters.window_s = 3600
    random = Random(68)
    rig.poll(0)
    polls: list[bool] = []
    on = False
    for _ in range(3 * 3600):
        on = random.random() < (0.7 if on else 0.2)
        polls.append(on)
        rig.poll(13 if on else 0, after=1)
    runs = [len(run) for run in "".join("x" if p else " " for p in polls[-3600:]).split()]
    assert recent(rig.input()) == activity(len(runs), sum(runs), max(runs))
    held = sum(run for run in runs if run > 2)
    percent = rig.input()["recent"]["clip"]["held_percent"] * rig.input()["recent"]["sound_s"]
    assert percent == pytest.approx(100 * held, rel=0.01)


# --- reset ----------------------------------------------------------------------------------------
def test_reset_one_channel_or_all(rig: Rig) -> None:
    rig.poll()
    rig.poll(13, 13, 13, 13, limit=(True, True))
    rig.poll()
    start = rig.input()["since"]
    rig.wait(1)
    rig.counters.reset(["inputs.0", "outputs.1"], "Alice")
    for channel in (rig.input(0), rig.output(1)):
        assert channel["peak_db"] is None
        assert without(channel["clip"], "percent", "held_percent") == {
            **activity(0, 0, 0),
            "last_at": None,
        }
        assert (channel["since"], channel["by"]) == (rig.wall, "Alice")
        assert recent(channel) == activity(1, 0.2, 0.2)  # not reset
    assert since_reset(rig.output(1), "limit") == activity(0, 0, 0)
    assert rig.input(1)["clip"]["count"] == 1
    assert (rig.input(1)["since"], rig.input(1)["by"]) == (start, None)
    rig.counters.reset(None, "Bob")
    channels = [*rig.counters.as_dict()["inputs"], *rig.counters.as_dict()["outputs"]]
    assert {(channel["clip"]["count"], channel["by"]) for channel in channels} == {(0, "Bob")}


def test_a_clip_under_way_at_the_reset_is_counted_again_but_not_split(rig: Rig) -> None:
    rig.poll(0)
    rig.poll(13)
    rig.counters.reset(None, "Alice")
    rig.poll(13)
    assert since_reset(rig.input(), "clip") == activity(1, 0.2, 0.2)
    assert recent(rig.input()) == activity(1, 0.4, 0.4)


@pytest.mark.parametrize("path", ["inputs.2", "outputs.-1", "inputs", "inputs.0.mute", "", "x.0"])
def test_reset_refuses_an_unknown_channel_and_resets_nothing(rig: Rig, path: str) -> None:
    rig.poll(13)
    with pytest.raises(ValueError, match="no such channel"):
        rig.counters.reset(["inputs.0", path], "Alice")
    assert rig.input()["clip"]["count"] == 1


def test_another_model_starts_again_the_same_one_does_not(rig: Rig) -> None:
    rig.counters.window_s = 120
    rig.poll(13)
    rig.counters.resize(2, 2)
    assert rig.input()["clip"]["count"] == 1
    rig.counters.resize(4, 8)
    counted = rig.counters.as_dict()
    assert (len(counted["inputs"]), len(counted["outputs"])) == (4, 8)
    assert rig.input()["clip"]["count"] == rig.input()["recent"]["clip"]["count"] == 0
    assert rig.counters.window_s == 120
