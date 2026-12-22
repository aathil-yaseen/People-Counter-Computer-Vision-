import pytest

from counter.line_counter import ENTRY_UP_LEFT, TURNED_BACK, WENT_AROUND, CountingLine, LineCounter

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


def reasons(ys, x=100):
    counter = LineCounter(LINE, margin=10)
    for frame, y in enumerate(ys):
        counter.update(frame, 1, x, y)
    return [d.kind for d in counter.rejected]


def test_turning_back_is_logged_with_the_reason():
    assert reasons([50, 60, 80, 95, 105, 108, 95, 80, 60]) == [TURNED_BACK]


def test_lingering_person_is_logged_once():
    assert reasons([50, 60] + [105, 106, 95, 80] * 10) == [TURNED_BACK]


def test_walking_around_the_end_is_logged():
    assert reasons(range(50, 151, 5), x=230) == [WENT_AROUND]
    assert reasons(range(50, 151, 5), x=400) == []  # nowhere near the line


def test_completed_or_distant_movement_is_not_logged_as_rejected():
    assert reasons(range(50, 151, 5)) == []
    assert reasons([20, 30, 40, 30, 20]) == []
    assert reasons([60, 70, 130, 70, 60, 60]) == []  # one-frame box glitch


def test_id_handed_over_at_the_picture_edge_does_not_count():
    """Someone leaves at the edge; the tracker gives the ID to a person beyond the line."""
    counter = LineCounter(CountingLine(0, 100, 200, 100))
    for frame, y in enumerate([150, 150, 150]):
        counter.update(frame, 1, 190, y)
    counter.update(3, 1, 195, 150, cut_off=True)
    for frame, y in enumerate([60, 55, 50], start=4):
        counter.update(frame, 1, 180, y)
    assert (counter.in_count, counter.out_count) == (0, 0)
