from counter.line_counter import CountingLine, LineCounter
from counter.stitcher import TrackStitcher

LINE = CountingLine(0, 100, 200, 100)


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


def test_stitcher_ignores_people_at_the_edge():
    s = TrackStitcher(max_gap=30)
    first = s.update(0, [(1, 100, 100, 100, False)])
    assert s.update(5, [(2, 100, 100, 100, True)]) != first
