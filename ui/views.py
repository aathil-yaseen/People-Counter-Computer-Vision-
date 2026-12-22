"""The four screens: upload, line setup, processing and results."""
import html
import tempfile
import threading
import time
from pathlib import Path

import cv2
import streamlit as st

from counter.detector import device_name
from counter.export import decisions_csv, report_json
from counter.line_counter import ENTRY_DOWN_RIGHT, ENTRY_UP_LEFT, CountingLine
from counter.pipeline import VideoRun
from counter.video_io import MAX_SECONDS, VideoError, open_video

from . import components

MODELS = {"Fast": "yolo11n.pt", "Accurate": "yolo11s.pt"}
COORDINATES = ("Ax", "Ay", "Bx", "By")
PREVIEW_SECONDS = 0.4  # how often the live picture is refreshed


@st.cache_resource
def processing_lock():
    """Shared by all visitors: one video at a time, so the server is not overloaded."""
    return threading.Lock()


def go_to(screen):
    st.session_state.screen = screen


def start_over():
    st.session_state.clear()


# ---------- upload ----------

def accept_upload(upload):
    """Check the file and prepare the setup screen. Raises VideoError."""
    data = upload.getvalue()
    with tempfile.TemporaryDirectory(prefix="crossline_", ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "input.mp4"
        path.write_bytes(data)
        info, frame = open_video(str(path))
    middle = round(info.height * 0.55)
    st.session_state.update(
        screen="setup", video=data, name=upload.name, info=info, image=components.encode_frame(frame),
        settings={"line": [round(info.width * 0.1), middle, round(info.width * 0.9), middle],
                  "entry": ENTRY_DOWN_RIGHT, "margin": 12, "model": "Fast"},
    )


def upload_screen():
    left, right = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with left:
        st.html('<div class="lead"><h1>Count who walks in and who walks out.</h1>'
                "<p>Upload a video, draw a line across the entrance, and get IN and OUT totals "
                "you can check against the footage, one crossing at a time.</p></div>")
        upload = st.file_uploader("Your MP4 video", type=["mp4"])
        st.html(f'<div class="quiet">The first {MAX_SECONDS} seconds are processed. '
                "Your video is not kept after the session ends.</div>")
        if upload:
            try:
                accept_upload(upload)
            except VideoError as error:
                st.error(str(error))
            else:
                st.rerun()
    with right:
        components.rule_illustration()


# ---------- setup ----------

def line_was_dragged():
    moved = st.session_state.line_editor.moved
    if moved:
        st.session_state.settings.update(line=[int(v) for v in moved["line"]], entry=moved["entry"])
        st.session_state.update(zip(COORDINATES, st.session_state.settings["line"]), entry=moved["entry"])


def setup_screen():
    state, info = st.session_state, st.session_state.info
    settings = state.settings
    for name, value in zip(COORDINATES, settings["line"]):
        state.setdefault(name, value)
    for name in ("entry", "margin", "model"):
        state.setdefault(name, settings[name])

    title, action = st.columns([4, 1], vertical_alignment="bottom")
    note = f"{info.width} x {info.height}, {info.fps:.0f} fps, {info.seconds:.1f} s"
    if info.seconds > MAX_SECONDS:
        note += f". Only the first {MAX_SECONDS} seconds will be processed"
    title.html(f'<div class="file-title">{html.escape(state.name)}</div><div class="quiet">{note}</div>')
    action.button("Change video", on_click=start_over, width="stretch")

    picture, panel = st.columns([2.4, 1], gap="medium")
    with panel:
        st.subheader("Place the line", anchor=False)
        st.write("Drag A and B so the line crosses the path people take. Select the IN tag to swap the direction.")
        columns = st.columns(2) + st.columns(2)
        for name, column, limit in zip(COORDINATES, columns, (info.width, info.height) * 2):
            column.number_input(f"{name[0]} {name[1]}", 0, limit - 1, step=5, key=name)
        st.radio("People enter towards", [ENTRY_DOWN_RIGHT, ENTRY_UP_LEFT], key="entry", horizontal=True)
        st.slider("Buffer beside the line (px)", 2, 60, key="margin",
                  help="A person must get past this band to be counted. Wider ignores more hesitation at the line; "
                       "narrower suits small, distant people.")
        st.radio("Detection model", list(MODELS), key="model", horizontal=True,
                 help="Fast is YOLO11n. Accurate is YOLO11s: better for small or distant people, but slower.")
        start = st.button("Start counting", type="primary", width="stretch")
    settings.update(line=[state[name] for name in COORDINATES],
                    entry=state.entry, margin=state.margin, model=state.model)
    with picture:
        components.line_editor(state.image, info, settings, line_was_dragged)
    if start:
        try:
            CountingLine(*settings["line"], settings["entry"])
        except ValueError as error:
            panel.error(str(error))
        else:
            go_to("processing")
            st.rerun()


# ---------- processing ----------

def totals(in_count, out_count, net=True):
    cells = [("in", "IN", in_count), ("out", "OUT", out_count)]
    if net:
        cells.append(("net", "Net change", f"{in_count - out_count:+d}" if in_count != out_count else "0"))
    body = "".join(f'<div class="{name}"><span>{label}</span><strong>{value}</strong></div>'
                   for name, label, value in cells)
    return f'<div class="totals{"" if net else " small"}">{body}</div>'


def wait_for_turn(lock, bar):
    """Short waits instead of one long one, so Cancel also works in the queue."""
    while not lock.acquire(timeout=0.5):
        bar.progress(0.0, "Another video is being processed. Yours starts next.")


def processing_screen():
    state, settings = st.session_state, st.session_state.settings
    components.hide_previous_screen()
    picture, panel = st.columns([2.4, 1], gap="medium")
    with panel:
        st.subheader("Counting", anchor=False)
        counts = st.empty()
        counts.html(totals(0, 0, net=False))
        bar = st.progress(0.0, "Loading the model")
        st.button("Cancel", on_click=go_to, args=("setup",), width="stretch")  # a click interrupts this run
    live = picture.empty()
    live.image(state.image, width="stretch")

    line = CountingLine(*settings["line"], settings["entry"])
    lock = processing_lock()
    wait_for_turn(lock, bar)
    try:
        with tempfile.TemporaryDirectory(prefix="crossline_", ignore_cleanup_errors=True) as folder:
            source, output = Path(folder) / "input.mp4", Path(folder) / "annotated.mp4"
            source.write_bytes(state.video)
            run = VideoRun(str(source), line, settings["margin"], MODELS[settings["model"]])
            steps, shown = run.process(str(output)), 0.0
            try:
                for step in steps:
                    if time.monotonic() - shown > PREVIEW_SECONDS:
                        shown = time.monotonic()
                        live.image(cv2.cvtColor(step.frame, cv2.COLOR_BGR2RGB), output_format="JPEG", width="stretch")
                        counts.html(totals(step.in_count, step.out_count, net=False))
                        bar.progress(min(1.0, step.done / step.total),
                                     f"Frame {step.done} of {step.total}, {step.fps:.1f} per second")
            finally:
                steps.close()  # closes the video files before the folder is deleted
            if not run.people_per_frame:
                raise VideoError("No frames could be read from this video.")
            state.report, state.result_video = run.report(), output.read_bytes()
    except VideoError as error:
        bar.empty()
        panel.error(str(error))
        return
    finally:
        lock.release()
    go_to("results")
    st.rerun()


# ---------- results ----------

def results_screen():
    state, report, settings = st.session_state, st.session_state.report, st.session_state.settings
    title, adjust, new = st.columns([3, 1, 1], vertical_alignment="bottom")
    title.html(f'<div class="file-title">{html.escape(state.name)}</div>')
    adjust.button("Adjust the line", on_click=go_to, args=("setup",), width="stretch")
    new.button("New video", on_click=start_over, width="stretch")

    st.html(totals(report.in_count, report.out_count))
    facts = (
        (f"{report.elapsed:.1f} s", "processing time"),
        (f"{report.frames / report.elapsed:.1f}", "frames per second"),
        (f"{report.frames}", "frames"),
        (f"{report.mean_confidence:.0%}", "mean detection confidence"),
        (html.escape(device_name()), "used for detection"),
    )
    st.html('<ul class="facts">' + "".join(f"<li><b>{value}</b> {label}</li>" for value, label in facts) + "</ul>")

    playback, log = st.columns([2.4, 1], gap="medium")
    with playback:
        with st.container(key="result_video"):
            st.video(state.result_video)
        components.timeline(report, "bar")
    with log:
        st.subheader("At the line", anchor=False)
        st.write("Everyone who reached the line, counted or not. Select one to watch it happen.")
        components.timeline(report, "list")

    st.subheader("Where people walked", anchor=False)
    picture, panel = st.columns([2.4, 1], gap="medium")
    picture.image(cv2.cvtColor(report.path_map, cv2.COLOR_BGR2RGB), width="stretch")
    with panel:
        st.write("Each line follows one person's feet. Green paths were counted IN, red paths OUT, and grey paths "
                 "were not counted. If a busy route misses the yellow line, adjust the line and run again.")
        stem = Path(state.name).stem
        line = CountingLine(*settings["line"], settings["entry"])
        model = MODELS[settings["model"]]
        st.download_button("Download video", state.result_video, f"{stem}-counted.mp4", "video/mp4",
                           on_click="ignore", width="stretch")
        st.download_button("Download decisions (CSV)", decisions_csv(report), f"{stem}-decisions.csv", "text/csv",
                           on_click="ignore", width="stretch")
        st.download_button("Download report (JSON)", report_json(report, state.name, line, settings["margin"], model),
                           f"{stem}-report.json", "application/json", on_click="ignore", width="stretch")


SCREENS = {"upload": upload_screen, "setup": setup_screen, "processing": processing_screen, "results": results_screen}
