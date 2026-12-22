"""Pretrained YOLO person detector with ByteTrack."""
from pathlib import Path
from typing import NamedTuple

import torch
from ultralytics import YOLO

TRACKER_CONFIG = str(Path(__file__).with_name("tracker.yaml"))
WEIGHTS_FOLDER = Path(__file__).resolve().parent.parent  # downloaded here on first use
PERSON_CLASS = 0  # COCO


def device_name():
    """What the model runs on: Ultralytics picks a CUDA GPU when there is one."""
    return torch.cuda.get_device_name() if torch.cuda.is_available() else "CPU"


class Person(NamedTuple):
    """One tracked box in one frame, in pixels."""

    raw_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float


class PersonTracker:
    """Create one per video: the tracker state lives inside the model object."""

    def __init__(self, weights="yolo11n.pt", image_size=640):
        self.model = YOLO(WEIGHTS_FOLDER / weights)
        self.image_size = image_size

    def track(self, frame):
        """Returns a list of Person for a BGR frame."""
        boxes = self.model.track(
            frame, persist=True, tracker=TRACKER_CONFIG, classes=[PERSON_CLASS],
            conf=0.1, imgsz=self.image_size, verbose=False,
        )[0].boxes
        if boxes.id is None:
            return []
        return [Person(int(raw_id), *map(float, box), float(confidence))
                for raw_id, box, confidence in zip(boxes.id, boxes.xyxy, boxes.conf)]
