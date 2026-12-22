"""Walks through the interface without a browser."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from counter.video_io import open_video
from ui.components import encode_frame, encode_preview

APP = str(Path(__file__).parent.parent / "app.py")


@pytest.fixture
def app():
    return AppTest.from_file(APP, default_timeout=60).run()


def upload(app, name, content):
    return app.file_uploader[0].set_value((name, content, "video/mp4")).run()


def test_damaged_file_shows_an_error_and_stays_on_upload(app):
    upload(app, "broken.mp4", b"not a video")
    assert "could not be read" in app.error[0].value
    assert app.session_state.screen == "upload"


def test_upload_count_and_adjust(app, walking_clip):
    upload(app, "walking.mp4", walking_clip.read_bytes())
    assert app.session_state.screen == "setup"
    for key, value in {"Ax": 100, "Ay": 500, "Bx": 1200, "By": 500}.items():
        app.number_input(key=key).set_value(value)
    app.run()
    next(b for b in app.button if b.label == "Start counting").click().run()
    assert not app.exception
    assert app.session_state.screen == "results"
    report = app.session_state.report
    assert (report.in_count, report.out_count) == (2, 2)

    next(b for b in app.button if b.label == "Adjust the line").click().run()
    assert app.session_state.screen == "setup"
    assert app.number_input(key="Ay").value == 500  # the line is kept


def test_line_that_is_too_short_is_rejected(app, walking_clip):
    upload(app, "walking.mp4", walking_clip.read_bytes())
    for key in ("Ax", "Ay", "Bx", "By"):
        app.number_input(key=key).set_value(50)
    app.run()
    next(b for b in app.button if b.label == "Start counting").click().run()
    assert "at least 10 pixels" in app.error[0].value
    assert app.session_state.screen == "setup"


def test_video_without_readable_frames_shows_an_error(app, walking_clip, monkeypatch):
    monkeypatch.setattr("counter.pipeline.read_frames", lambda info: iter(()))
    upload(app, "walking.mp4", walking_clip.read_bytes())
    next(b for b in app.button if b.label == "Start counting").click().run()
    assert not app.exception
    assert "No frames" in app.error[0].value


def test_live_preview_is_much_smaller_than_the_full_picture(walking_clip):
    _info, frame = open_video(str(walking_clip))
    preview = encode_preview(frame)
    assert preview.startswith("data:image/webp;base64,")
    assert len(preview) < len(encode_frame(frame)) / 2
