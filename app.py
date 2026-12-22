"""Web interface. Run: streamlit run app.py"""
import os
import platform
import tempfile
import threading
from contextlib import closing
from pathlib import Path

import cv2
import streamlit as st

from counter import drawing
from counter.line_counter import ENTRY_DOWN_RIGHT, ENTRY_UP_LEFT, CountingLine
from counter.pipeline import process_video
from counter.video_io import MAX_MB, MAX_SECONDS, VideoError, open_video

MODELS = {"Fast (YOLO11n)": "yolo11n.pt", "More accurate, slower (YOLO11s)": "yolo11s.pt"}
HARDWARE = f"{platform.system()}, {os.cpu_count()} CPU threads, no GPU"


@st.cache_resource
def processing_lock():
    """Shared by all visitors: one video at a time, so the server is not overloaded."""
    return threading.Lock()


def load_upload(upload, folder):
    """Save the upload to a file OpenCV can open. Returns (path, info, first frame)."""
    path = Path(folder) / "input.mp4"
    path.write_bytes(upload.getbuffer())
    return str(path), *open_video(str(path))


def choose_line(info, key):
    """Line and direction inputs. The key is per upload, so a new video gets fresh defaults."""
    w, h = info.width, info.height
    st.caption(f"Line in pixels of the picture below: x 0-{w - 1} (left to right), y 0-{h - 1} (top to bottom)")
    columns = st.columns(4)
    middle = round(h * .55)
    defaults = [("A x", round(w * .1), w), ("A y", middle, h), ("B x", round(w * .9), w), ("B y", middle, h)]
    points = [column.number_input(label, 0, limit - 1, value, step=10, key=f"{label}-{key}")
              for column, (label, value, limit) in zip(columns, defaults)]
    entry = st.radio("Direction that means ENTRY (green arrow)", [ENTRY_DOWN_RIGHT, ENTRY_UP_LEFT], horizontal=True)
    margin = st.slider("Buffer on each side of the line (pixels)", 2, 60, 12)
    return CountingLine(*points, entry), margin


def run(path, line, margin, weights, folder):
    """Process the video while showing progress. Returns everything the result view needs."""
    bar = st.progress(0.0, "Waiting for another video to finish...")
    live = st.empty()
    output = Path(folder) / "annotated.mp4"
    last = None
    with processing_lock():
        bar.progress(0.0, "Loading model...")
        with closing(process_video(path, line, str(output), margin, weights)) as steps:
            for last in steps:
                if last.done % 5 == 0:
                    bar.progress(min(1.0, last.done / last.total),
                                 f"Processing frame {last.done}/{last.total} ({last.fps:.1f} fps)")
                    live.markdown(f"**IN: {last.in_count}  |  OUT: {last.out_count}**")
    bar.empty()
    live.empty()
    if last is None:
        raise VideoError("No frames could be read from this video.")
    return {"video": output.read_bytes(), "progress": last}


def show_result(result):
    last = result["progress"]
    st.success(f"Done: {last.done} frames in {last.elapsed:.1f} s ({last.fps:.1f} fps). Hardware: {HARDWARE}")
    left, right = st.columns(2)
    left.metric("Total IN", last.in_count)
    right.metric("Total OUT", last.out_count)
    st.video(result["video"])
    st.subheader("Crossing events")
    if last.events:
        st.table([{"Time (s)": f"{t:.2f}", "ID": i, "Direction": d} for t, i, d in last.events])
    else:
        st.write("No completed crossings.")


def main():
    st.set_page_config(page_title="People counter")
    st.title("People counter")
    st.write(f"Upload an MP4 (up to {MAX_MB} MB), place the line, choose the entry direction and press Start. "
             "IN and OUT are counted when a person fully crosses the line.")
    upload = st.file_uploader("MP4 video", type=["mp4"])
    if upload is None:
        st.session_state.pop("result", None)
        return
    if st.session_state.get("file_id") != upload.file_id:  # new video: forget old results
        st.session_state["file_id"] = upload.file_id
        st.session_state.pop("result", None)

    # The folder disappears at the end of every run, also when it is interrupted.
    with tempfile.TemporaryDirectory(prefix="counted_", ignore_cleanup_errors=True) as folder:
        try:
            path, info, frame = load_upload(upload, folder)
            note = f"{info.width}x{info.height}, {info.fps:.0f} fps, {info.seconds:.1f} s."
            if info.seconds > MAX_SECONDS:
                note += f" Only the first {MAX_SECONDS} seconds will be processed."
            st.caption(note)
            line, margin = choose_line(info, upload.file_id)
            drawing.draw_line(frame, line, margin)
            st.image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            model = st.radio("Model", list(MODELS), horizontal=True)
            settings = (line, margin, model)
            if st.button("Start", type="primary"):
                st.session_state.pop("result", None)
                st.session_state["result"] = run(path, line, margin, MODELS[model], folder)
                st.session_state["result_settings"] = settings
        except ValueError as error:  # includes VideoError
            st.error(str(error))
            return
    if "result" in st.session_state:
        if st.session_state["result_settings"] != settings:
            st.warning("The settings have changed since this result. Press Start to count again.")
        show_result(st.session_state["result"])


main()
