"""Runs one video: detect -> track -> stitch IDs -> count -> draw."""
import time
from dataclasses import dataclass, field

from . import drawing
from .detector import PersonTracker
from .line_counter import LineCounter
from .stitcher import TrackStitcher
from .video_io import H264Writer, open_video, read_frames

HIGHLIGHT_SECONDS = 0.7
STITCH_SECONDS = 1.5
EDGE_PIXELS = 3


class CrossingAnalyzer:
    """Turns tracked boxes into stable IDs and crossing events."""

    def __init__(self, line, margin, fps, frame_width):
        self.stitcher = TrackStitcher(max_gap=round(STITCH_SECONDS * fps))
        self.counter = LineCounter(line, margin)
        self.frame_width = frame_width

    def update(self, index, people):
        """people: [(raw_id, x1, y1, x2, y2)]. Returns (stable IDs, new events)."""
        # Foot point (bottom centre) is where the person stands on the floor.
        feet = [(raw, (x1 + x2) / 2, y2, y2 - y1,
                 x1 <= EDGE_PIXELS or x2 >= self.frame_width - EDGE_PIXELS)
                for raw, x1, y1, x2, y2 in people]
        ids = self.stitcher.update(index, feet)
        events = [self.counter.update(index, track_id, x, y, cut_off)
                  for track_id, (_raw, x, y, _h, cut_off) in zip(ids, feet)]
        return ids, [event for event in events if event]


@dataclass
class Progress:
    done: int
    total: int
    in_count: int
    out_count: int
    elapsed: float
    fps: float
    events: list = field(default_factory=list)  # (seconds, track_id, direction)


def process_video(path, line, output_path, margin=12.0, weights="yolo11n.pt", image_size=640):
    """Generator of Progress. All state is created here, so every run starts at zero."""
    info, _first = open_video(path)
    tracker = PersonTracker(weights, image_size)
    analyzer = CrossingAnalyzer(line, margin, info.out_fps, info.width)
    counter = analyzer.counter
    highlights = {}  # track_id -> (direction, last highlighted frame)
    start = time.perf_counter()

    with H264Writer(output_path, info) as writer:
        for index, frame in enumerate(read_frames(info)):
            people = tracker.track(frame)
            ids, new_events = analyzer.update(index, people)
            for event in new_events:
                highlights[event.track_id] = (event.direction, index + HIGHLIGHT_SECONDS * info.out_fps)

            drawing.draw_line(frame, line, margin)
            for track_id, (_raw, *box) in zip(ids, people):
                direction, until = highlights.get(track_id, (None, -1))
                drawing.draw_person(frame, track_id, box, direction if index <= until else None)
            drawing.draw_counts(frame, counter.in_count, counter.out_count, index / info.out_fps)
            writer.write(frame)

            elapsed = time.perf_counter() - start
            yield Progress(
                index + 1, info.frames_to_process, counter.in_count, counter.out_count,
                elapsed, (index + 1) / elapsed,
                [(round(e.frame / info.out_fps, 2), e.track_id, e.direction) for e in counter.events],
            )
