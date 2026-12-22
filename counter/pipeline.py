"""Runs one video: detect -> track -> stitch IDs -> count -> draw."""
import time
from dataclasses import dataclass

import numpy as np

from . import drawing
from .detector import PersonTracker
from .line_counter import LineCounter
from .stitcher import TrackStitcher
from .video_io import H264Writer, open_video, read_frames

HIGHLIGHT_SECONDS = 0.7
STITCH_SECONDS = 1.5
TRAIL_SECONDS = 1.2
EDGE_PIXELS = 3


class CrossingAnalyzer:
    """Turns tracked boxes into stable IDs, foot paths and counting decisions."""

    def __init__(self, line, margin, fps, frame_width, frame_height):
        self.stitcher = TrackStitcher(max_gap=round(STITCH_SECONDS * fps))
        self.counter = LineCounter(line, margin)
        self.frame_width, self.frame_height = frame_width, frame_height
        self.paths = {}  # stable ID -> [(frame, x, y)], for drawing only

    def update(self, index, people):
        """people: list of detector.Person. Returns (stable IDs, new crossings)."""
        # Foot point (bottom centre) is where the person stands on the floor.
        feet = [(p.raw_id, (p.x1 + p.x2) / 2, p.y2, p.y2 - p.y1,
                 p.x1 <= EDGE_PIXELS or p.x2 >= self.frame_width - EDGE_PIXELS)
                for p in people]
        ids = self.stitcher.update(index, feet)
        crossings = []
        for track_id, (_raw, x, y, _height, cut_off) in zip(ids, feet):
            if not cut_off and y < 0.985 * self.frame_height:  # feet are in the picture
                self.paths.setdefault(track_id, []).append((index, x, y))
            event = self.counter.update(index, track_id, x, y, cut_off)
            if event:
                crossings.append(event)
        return ids, crossings


@dataclass
class Progress:
    done: int
    total: int
    in_count: int
    out_count: int
    elapsed: float
    frame: np.ndarray  # annotated, BGR

    @property
    def fps(self):
        return self.done / self.elapsed


@dataclass
class Report:
    in_count: int
    out_count: int
    events: list         # counted crossings (Decision)
    rejected: list       # reached the line but not counted (Decision)
    people_per_frame: list
    mean_confidence: float
    path_map: np.ndarray
    fps: float           # of the processed video
    elapsed: float

    @property
    def frames(self):
        return len(self.people_per_frame)

    @property
    def decisions(self):
        """Everything that happened at the line, in order."""
        return sorted(self.events + self.rejected, key=lambda d: d.frame)


class VideoRun:
    """One pass over one video. All state is created here, so every run starts at zero."""

    def __init__(self, path, line, margin=12.0, weights="yolo11n.pt"):
        self.info, self.first_frame = open_video(path)
        self.line, self.margin = line, margin
        self.tracker = PersonTracker(weights)
        self.analyzer = CrossingAnalyzer(line, margin, self.info.out_fps, self.info.width, self.info.height)
        self.people_per_frame, self.confidences = [], []
        self.elapsed = 0.0

    def process(self, output_path):
        """Generator: writes the annotated video and yields Progress for every frame."""
        fps, counter = self.info.out_fps, self.analyzer.counter
        trail_length = round(TRAIL_SECONDS * fps)
        highlights = {}  # track_id -> (direction, last highlighted frame)
        start = time.perf_counter()
        with H264Writer(output_path, self.info) as writer:
            for index, frame in enumerate(read_frames(self.info)):
                people = self.tracker.track(frame)
                ids, crossings = self.analyzer.update(index, people)
                self.people_per_frame.append(len(people))
                self.confidences.extend(p.confidence for p in people)
                for event in crossings:
                    highlights[event.track_id] = (event.kind, index + HIGHLIGHT_SECONDS * fps)

                drawing.draw_line(frame, self.line, self.margin)
                for track_id, person in zip(ids, people):
                    direction, until = highlights.get(track_id, (None, -1))
                    direction = direction if index <= until else None
                    trail = [(x, y) for seen, x, y in self.analyzer.paths.get(track_id, [])[-trail_length:]
                             if seen > index - trail_length]
                    drawing.draw_trail(frame, trail, drawing.DIRECTION_COLORS.get(direction, drawing.NEUTRAL))
                    drawing.draw_person(frame, track_id, person, direction)
                drawing.draw_counts(frame, counter.in_count, counter.out_count, index / fps)
                writer.write(frame)
                self.elapsed = time.perf_counter() - start
                yield Progress(index + 1, self.info.frames_to_process, counter.in_count,
                               counter.out_count, self.elapsed, frame)

    def report(self):
        counter = self.analyzer.counter
        return Report(
            counter.in_count, counter.out_count, counter.events, counter.rejected, self.people_per_frame,
            float(np.mean(self.confidences)) if self.confidences else 0.0,
            drawing.draw_path_map(self.first_frame, self.line, self.margin, self.analyzer.paths, counter.events),
            self.info.out_fps, self.elapsed,
        )
