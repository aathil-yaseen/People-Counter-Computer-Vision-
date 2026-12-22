"""End to end with the real YOLO model and tracker."""
import csv
import io
import json

import pytest

from counter.export import decisions_csv, report_json
from counter.line_counter import CountingLine
from counter.pipeline import VideoRun
from counter.video_io import VideoError, open_video

LINE = CountingLine(100, 500, 1200, 500)


@pytest.fixture(scope="module")
def finished(walking_clip, tmp_path_factory):
    output = tmp_path_factory.mktemp("out") / "annotated.mp4"
    run = VideoRun(str(walking_clip), LINE)
    steps = list(run.process(str(output)))
    return run.report(), steps, output


def test_counts_real_detections_in_both_directions(finished):
    report, steps, _output = finished
    assert (report.in_count, report.out_count) == (2, 2)
    assert report.frames == steps[-1].total == 90
    assert 0.3 < report.mean_confidence <= 1


def test_annotated_video_is_playable(finished):
    info, _frame = open_video(str(finished[2]))
    assert (info.width, info.height, info.frames) == (1280, 720, 90)


def test_new_run_starts_at_zero(walking_clip, finished, tmp_path):
    steps = VideoRun(str(walking_clip), LINE).process(str(tmp_path / "again.mp4"))
    first = next(steps)
    steps.close()
    assert (first.done, first.in_count, first.out_count) == (1, 0, 0)


def test_exports_match_the_report(finished):
    report = finished[0]
    rows = list(csv.DictReader(io.StringIO(decisions_csv(report))))
    assert [row["decision"] for row in rows if row["counted"] == "yes"] == [e.kind for e in report.events]
    data = json.loads(report_json(report, "walking.mp4", LINE, 12, "yolo11n.pt"))
    assert data["totals"] == {"in": 2, "out": 2}
    assert data["settings"]["line"] == [100, 500, 1200, 500]


@pytest.mark.parametrize("name, content, message", [
    ("clip.avi", b"x", "Only MP4"),
    ("clip.mp4", b"not a video", "could not be read"),
    ("clip.mp4", b"", "could not be read"),
])
def test_invalid_files_give_a_clear_error(tmp_path, name, content, message):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(VideoError, match=message):
        open_video(str(path))
