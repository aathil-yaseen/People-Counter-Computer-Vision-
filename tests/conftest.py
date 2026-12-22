"""A short generated clip, so tests run the real model without any private footage."""
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import pytest
import ultralytics


@pytest.fixture(scope="session")
def walking_clip(tmp_path_factory):
    """Two cut-out people swap sides and come back: 2 IN and 2 OUT over y=500."""
    photo = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    person = cv2.resize(photo[395:910, 45:250], None, fx=0.6, fy=0.6)
    height, width = person.shape[:2]
    top = [round(y) for y in (*np.linspace(20, 380, 45), *np.linspace(380, 20, 45))]
    path = tmp_path_factory.mktemp("clip") / "walking.mp4"
    writer = imageio_ffmpeg.write_frames(str(path), (1280, 720), fps=25, pix_fmt_in="bgr24", macro_block_size=2)
    writer.send(None)
    for i in range(len(top)):
        frame = np.full((720, 1280, 3), 140, np.uint8)
        for x, y in ((300, top[i]), (800, top[(i + 45) % 90])):
            frame[y:y + height, x:x + width] = person
        writer.send(frame.tobytes())
    writer.close()
    return path
