"""Custom browser components. Their HTML, CSS and JavaScript live in ui/assets."""
import base64
from pathlib import Path

import cv2
import streamlit as st

ASSETS = Path(__file__).with_name("assets")
PREVIEW_SIDE = 1024  # pixels, longest side of the picture shown during processing


def _asset(name):
    return (ASSETS / name).read_text(encoding="utf-8")


def _component(name, js=True):
    return st.components.v2.component(
        f"crossline_{name}", html=_asset(f"{name}.html"), css=_asset(f"{name}.css"),
        js=_asset(f"{name}.js") if js else None,
    )


_rule = _component("rule", js=False)
_line_editor = _component("line_editor")
_timeline = _component("timeline")


def page_style():
    st.html(f"<style>{_asset('app.css')}</style>")


def scroll_to_top_on(screen):
    """The script runs again only when its text changes, so once per screen change."""
    st.html(f"<script>/* {screen} */ document.querySelector('.stMain')?.scrollTo(0, 0)</script>",
            unsafe_allow_javascript=True)


def hide_previous_screen():
    """Streamlit keeps the old screen visible, greyed out, until a long run ends."""
    st.html('<style>[data-stale="true"] { display: none !important; }</style>')


def rule_illustration():
    _rule(key="rule")


def _data_url(frame, extension, options):
    ok, encoded = cv2.imencode(f".{extension}", frame, options)
    if not ok:
        raise ValueError("The picture could not be prepared for display.")
    return f"data:image/{extension};base64," + base64.b64encode(encoded).decode()


def encode_frame(frame):
    """BGR frame -> data URL for the browser."""
    return _data_url(frame, "jpeg", [cv2.IMWRITE_JPEG_QUALITY, 85])


def encode_preview(frame):
    """As sharp as the page can show, at about a quarter of the size. Pictures are queued, so on a slow connection
    larger ones would arrive later and later, and the results after them."""
    scale = min(1.0, PREVIEW_SIDE / max(frame.shape[:2]))
    small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return _data_url(small, "webp", [cv2.IMWRITE_WEBP_QUALITY, 45])


def live_picture(slot, image):
    """The picture is part of the page. As a file, it could be replaced before a slow connection fetched it."""
    slot.html(f'<img class="live" src="{image}" alt="Video being processed">')


def line_editor(image, info, settings, on_moved):
    """on_moved is called after a drag; read st.session_state.line_editor.moved there."""
    _line_editor(key="line_editor", on_moved_change=on_moved, data={
        "image": image, "width": info.width, "height": info.height,
        "line": settings["line"], "entry": settings["entry"], "margin": settings["margin"],
    })


def timeline(report, part):
    """part is "bar" or "list". Both control the video inside st.container(key="result_video")."""
    step = max(1, report.frames // 300)
    _timeline(key=f"timeline_{part}", data={
        "part": part,
        "duration": report.frames / report.fps,
        "decisions": [{"time": d.frame / report.fps, "id": d.track_id, "kind": d.kind} for d in report.decisions],
        "people": report.people_per_frame[::step],
    })
