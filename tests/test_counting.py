import pytest

from counter.line_counter import ENTRY_UP_LEFT, CountingLine, LineCounter
from counter.stitcher import TrackStitcher

LINE = CountingLine(0, 100, 200, 100)  # horizontal, entering = moving down


def run(ys, x=100, line=LINE, counter=None, track_id=1):
    counter = counter or LineCounter(line, margin=10, confirm_frames=2)
    for frame, y in enumerate(ys):
        counter.update(frame, track_id, x, y)
    return counter.in_count, counter.out_count


def test_in_and_out():
    assert run(range(50, 151, 5)) == (1, 0)
    assert run(range(150, 49, -5)) == (0, 1)


def test_enter_then_exit_counts_once_each_way():
    assert run([*range(50, 151, 5), *range(150, 49, -5)]) == (1, 1)


def test_jitter_on_the_line_is_not_counted():
    assert run([50, 60] + [95, 105, 98, 103] * 20) == (0, 0)


def test_turning_back_is_not_counted():
    assert run([50, 60, 80, 95, 105, 108, 95, 80, 60, 50]) == (0, 0)


def test_lingering_then_crossing_counts_once():
    assert run([50, 60] + [95, 105] * 20 + [120, 130, 140]) == (1, 0)


def test_fast_jump_over_whole_band():
    assert run([40, 50, 150, 160]) == (1, 0)


def test_one_frame_box_glitch_is_not_counted():
    assert run([60, 70, 130, 70, 60, 60]) == (0, 0)


def test_walking_around_the_line_end_is_not_counted():
    assert run(range(50, 151, 5), x=300) == (0, 0)


def test_simultaneous_opposite_crossings():
    counter = LineCounter(LINE, margin=10)
    for frame in range(21):
        counter.update(frame, 1, 80, 50 + 5 * frame)
        counter.update(frame, 2, 120, 150 - 5 * frame)
    assert (counter.in_count, counter.out_count) == (1, 1)


def test_entry_direction_and_point_order():
    assert run(range(50, 151, 5), line=CountingLine(0, 100, 200, 100, ENTRY_UP_LEFT)) == (0, 1)
    assert run(range(50, 151, 5), line=CountingLine(200, 100, 0, 100)) == (1, 0)


def test_too_short_line_is_rejected():
    with pytest.raises(ValueError):
        CountingLine(5, 5, 6, 6)


def test_stitcher_keeps_identity_after_short_gap():
    s = TrackStitcher(max_gap=30)
    for f in range(20):
        first = s.update(f, [(7, 100, 5 * f, 100, False)])
    assert s.update(30, [(9, 100, 150, 100, False)]) == first


def test_stitcher_rejects_far_late_or_visible_matches():
    s = TrackStitcher(max_gap=30)
    a = s.update(0, [(1, 100, 100, 100, False)])
    assert s.update(5, [(2, 400, 100, 100, False)]) != a          # too far
    assert s.update(90, [(3, 100, 100, 100, False)]) != a         # too late
    s = TrackStitcher(max_gap=30)
    s.update(0, [(1, 100, 100, 100, False)])
    ids = s.update(1, [(2, 105, 100, 100, False), (1, 100, 100, 100, False)])
    assert ids == [2, 1]                                   # old person still visible


def test_crossing_during_id_change_is_counted():
    s, c = TrackStitcher(max_gap=30), LineCounter(LINE, margin=10)
    for f in range(40):
        if 8 <= f < 14:
            continue  # hidden while on the line
        y = 50 + 5 * f
        sid, = s.update(f, [(1 if f < 8 else 2, 100, y, 100, False)])
        c.update(f, sid, 100, y)
    assert (c.in_count, c.out_count) == (1, 0)


def test_person_entering_at_the_edge_gets_no_starting_side():
    counter = LineCounter(LINE, margin=10)
    for frame, y in enumerate([60, 60, 60]):       # half a body: feet look too high
        counter.update(frame, 1, 100, y, cut_off=True)
    for frame, y in enumerate([150, 150, 150], 3):  # fully visible
        counter.update(frame, 1, 100, y)
    assert (counter.in_count, counter.out_count) == (0, 0)


def test_person_leaving_at_the_edge_is_not_counted():
    counter = LineCounter(LINE, margin=10)
    for frame, y in enumerate([150, 150, 60, 50]):  # box shrinks at the edge
        counter.update(frame, 1, 100, y, cut_off=frame > 1)
    assert (counter.in_count, counter.out_count) == (0, 0)


def test_stitcher_ignores_people_at_the_edge():
    s = TrackStitcher(max_gap=30)
    first = s.update(0, [(1, 100, 100, 100, False)])
    assert s.update(5, [(2, 100, 100, 100, True)]) != first
