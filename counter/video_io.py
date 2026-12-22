"""Video validation, reading and browser-friendly (H.264) writing."""
import os
from dataclasses import dataclass

import cv2
import imageio_ffmpeg

MAX_MB = 100
MAX_SECONDS = 60       # longer clips are processed up to this point
MAX_SIDE = 1280        # larger frames are scaled down
DARK_FRAMES = 300      # how far to look past a black start
TARGET_FPS = 30        # 50/60 fps clips are sampled down to about this


class VideoError(ValueError):
    """A problem with the upload that the user can understand and fix."""


@dataclass(frozen=True)
class VideoInfo:
    path: str
    width: int   # working size, after any downscaling
    height: int
    fps: float
    frames: int
    stride: int  # process every Nth source frame

    @property
    def out_fps(self):
        return self.fps / self.stride

    @property
    def seconds(self):
        return self.frames / self.fps

    @property
    def frames_to_process(self):
        limit = min(self.frames, int(MAX_SECONDS * self.fps))
        return max(1, -(-limit // self.stride))


def open_video(path):
    """Validate the file. Returns (VideoInfo, first frame that is not black)."""
    if not path:
        raise VideoError("Please upload an MP4 video first.")
    if not str(path).lower().endswith(".mp4"):
        raise VideoError("Only MP4 files are supported.")
    size_mb = os.path.getsize(path) / 1e6
    if size_mb > MAX_MB:
        raise VideoError(f"The file is {size_mb:.0f} MB; the limit is {MAX_MB} MB.")
    capture = cv2.VideoCapture(str(path))
    try:
        ok, frame = capture.read()
        first = frame
        # Some videos fade in from black; skip that so the line can be placed.
        for _ in range(DARK_FRAMES):
            if not ok or frame.mean() > 20:
                break
            ok, frame = capture.read()
        frame = frame if ok else first
        if frame is None:
            raise VideoError("This file could not be read. It may be damaged or not a real MP4 video.")
        fps = capture.get(cv2.CAP_PROP_FPS)
        fps = fps if 1 <= fps <= 240 else 25.0
        frames = max(1, int(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
    finally:
        capture.release()
    h, w = frame.shape[:2]
    scale = min(1.0, MAX_SIDE / max(h, w))
    # H.264 needs even dimensions
    width, height = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
    info = VideoInfo(str(path), width, height, fps, frames, max(1, round(fps / TARGET_FPS)))
    return info, cv2.resize(frame, (width, height))


def read_frames(info):
    """Yield the sampled, resized frames."""
    capture = cv2.VideoCapture(info.path)
    try:
        for index in range(info.frames_to_process * info.stride):
            if not capture.grab():
                break
            if index % info.stride == 0:
                ok, frame = capture.retrieve()
                if ok:
                    yield cv2.resize(frame, (info.width, info.height))
    finally:
        capture.release()


class H264Writer:
    """OpenCV's own MP4 codec does not play in browsers, so ffmpeg is used."""

    def __init__(self, path, info):
        self._writer = imageio_ffmpeg.write_frames(
            path, (info.width, info.height), fps=info.out_fps, codec="libx264",
            pix_fmt_in="bgr24", pix_fmt_out="yuv420p", macro_block_size=2,
            output_params=["-preset", "veryfast", "-movflags", "+faststart"],
        )
        self._writer.send(None)

    def __enter__(self):
        return self

    def write(self, frame):
        self._writer.send(frame.tobytes())

    def __exit__(self, *_exc):
        self._writer.close()
