"""Pretrained YOLO person detector with ByteTrack."""
from pathlib import Path

from ultralytics import YOLO

TRACKER_CONFIG = str(Path(__file__).with_name("tracker.yaml"))
WEIGHTS_FOLDER = Path(__file__).resolve().parent.parent  # downloaded here on first use
PERSON_CLASS = 0  # COCO


class PersonTracker:
    """Create one per video: the tracker state lives inside the model object."""

    def __init__(self, weights="yolo11n.pt", image_size=640):
        self.model = YOLO(WEIGHTS_FOLDER / weights)
        self.image_size = image_size

    def track(self, frame):
        """Returns [(raw_id, x1, y1, x2, y2)] for people in a BGR frame."""
        boxes = self.model.track(
            frame, persist=True, tracker=TRACKER_CONFIG, classes=[PERSON_CLASS],
            conf=0.1, imgsz=self.image_size, verbose=False,
        )[0].boxes
        if boxes.id is None:
            return []
        return [(int(i), *map(float, box)) for i, box in zip(boxes.id, boxes.xyxy)]
