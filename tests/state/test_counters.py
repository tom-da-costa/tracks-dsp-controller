"""Counters of what the meters showed since the last reset (issue #68)."""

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


def test_a_clip_is_counted_when_it_starts_not_at_each_poll(rig: Rig) -> None:
    rig.poll(0)
    rig.poll(13)
    first = rig.wall
    rig.poll(14)
    rig.poll(12)
    assert (rig.input()["clips"], rig.input()["clip_at"]) == (1, first)
    assert rig.input()["clip_s"] == pytest.approx(0.6)
    rig.poll(0)
    rig.poll(13)
    assert (rig.input()["clips"], rig.input()["clip_at"]) == (2, rig.wall)
    assert rig.input(1)["clips"] == 0


def test_a_reading_without_data_does_not_split_a_clip(rig: Rig) -> None:
    rig.poll(13)
    rig.poll(None)
    rig.poll(13)
    assert rig.input()["clips"] == 1


def test_time_spent_limiting_and_compressing(rig: Rig) -> None:
    rig.poll()
    rig.poll(limit=(True, False), comp=(True, True))
    rig.poll(limit=(True, False), after=0.5)
    rig.poll()
    assert (rig.output(0)["limit_s"], rig.output(0)["comp_s"]) == (0.7, 0.2)
    assert (rig.output(1)["limit_s"], rig.output(1)["comp_s"]) == (0.0, 0.2)
    assert (rig.input()["limit_s"], rig.input()["comp_s"]) == (None, None)  # outputs only


def test_the_longest_time_at_a_stretch(rig: Rig) -> None:
    on, off = (True, False), (False, False)
    rig.poll()
    for flags in (on, on, on, off, on, on, off):
        rig.poll(13 if flags[0] else 0, limit=flags, comp=on)
    assert (rig.output()["limit_s"], rig.output()["limit_max_s"]) == (1.0, 0.6)
    assert (rig.output()["comp_s"], rig.output()["comp_max_s"]) == (1.4, 1.4)
    assert (rig.input()["clip_s"], rig.input()["clip_max_s"]) == (1.0, 0.6)
    assert (rig.input()["limit_max_s"], rig.input()["comp_max_s"]) == (None, None)
    rig.counters.reset(None, "Alice")
    rig.poll(13, limit=on)
    assert (rig.output()["limit_max_s"], rig.input()["clip_max_s"]) == (0.2, 0.2)


def test_no_stretch_goes_on_across_a_time_without_meters(rig: Rig) -> None:
    rig.poll()
    rig.poll(13, limit=(True, True))
    rig.poll(13, limit=(True, True), after=MAX_GAP_S + 60)
    rig.poll(13, limit=(True, True), after=0.5)
    assert (rig.output()["limit_s"], rig.output()["limit_max_s"]) == (0.7, 0.5)
    assert (rig.input()["clip_s"], rig.input()["clip_max_s"]) == (0.7, 0.5)


def test_a_profile_without_limiter_flags_reports_none(rig: Rig) -> None:
    rig.poll(limit=None, comp=None)
    assert (rig.output()["limit_s"], rig.output()["comp_s"]) == (None, None)


def test_time_without_meters_is_not_counted(rig: Rig) -> None:
    rig.poll()
    rig.poll(13, limit=(True, True))
    rig.poll(13, limit=(True, True), after=MAX_GAP_S + 60)
    assert rig.output()["limit_s"] == 0.2
    assert rig.input()["clip_s"] == 0.2
    assert rig.input()["clips"] == 2  # nothing says that it lasted all along


def test_reset_one_channel_or_all(rig: Rig) -> None:
    rig.poll()
    rig.poll(13, 13, 13, 13, limit=(True, True))
    start = rig.input()["since"]
    rig.wait(60)
    rig.counters.reset(["inputs.0", "outputs.1"], "Alice")
    for channel in (rig.input(0), rig.output(1)):
        assert (channel["peak_db"], channel["clips"], channel["clip_at"]) == (None, 0, None)
        assert (channel["since"], channel["by"]) == (rig.wall, "Alice")
    assert rig.output(1)["limit_s"] == 0.0
    assert (rig.input(1)["clips"], rig.input(1)["since"], rig.input(1)["by"]) == (1, start, None)
    rig.counters.reset(None, "Bob")
    channels = [*rig.counters.as_dict()["inputs"], *rig.counters.as_dict()["outputs"]]
    assert {(channel["clips"], channel["by"]) for channel in channels} == {(0, "Bob")}


def test_a_clip_under_way_at_the_reset_is_counted_again(rig: Rig) -> None:
    rig.poll(13)
    rig.counters.reset(None, "Alice")
    rig.poll(13)
    assert rig.input()["clips"] == 1


@pytest.mark.parametrize("path", ["inputs.2", "outputs.-1", "inputs", "inputs.0.mute", "", "x.0"])
def test_reset_refuses_an_unknown_channel_and_resets_nothing(rig: Rig, path: str) -> None:
    rig.poll(13)
    with pytest.raises(ValueError, match="no such channel"):
        rig.counters.reset(["inputs.0", path], "Alice")
    assert rig.input()["clips"] == 1


def test_changed_only_when_there_is_something_to_tell(rig: Rig) -> None:
    rig.poll(-10, -10, -10, -10)
    rig.counters.changed = False
    rig.poll(-20, -20, -20, -20)
    assert not rig.counters.changed
    for poll in ({"comp": (True, False)}, {"limit": (False, True)}):
        rig.poll(-20, -20, -20, -20, **poll)
        assert rig.counters.changed
        rig.counters.changed = False


def test_another_model_starts_again_the_same_one_does_not(rig: Rig) -> None:
    rig.poll(13)
    rig.counters.resize(2, 2)
    assert rig.input()["clips"] == 1
    rig.counters.resize(4, 8)
    counted = rig.counters.as_dict()
    assert (len(counted["inputs"]), len(counted["outputs"])) == (4, 8)
    assert rig.input()["clips"] == 0
