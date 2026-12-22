"""Reconnects a person whose tracker ID changed after a short disappearance.

ByteTrack sometimes gives a returning person a new ID. The counter would then
forget which side they came from. A new ID therefore inherits a recently lost
identity when its position and box height fit where that person should be.
"""
import math
from dataclasses import dataclass


@dataclass
class _Identity:
    x: float
    y: float
    height: float
    frame: int
    cut_off: bool
    vx: float = 0.0
    vy: float = 0.0


class TrackStitcher:
    def __init__(self, max_gap, gate=0.6, max_height_ratio=1.5):
        self.max_gap = max_gap                    # frames a person may be missing
        self.gate = gate                          # allowed error, in box heights
        self.max_height_ratio = max_height_ratio
        self._identities = {}
        self._raw_to_stable = {}
        self._next_id = 1

    def update(self, frame, detections):
        """detections: [(raw_id, x, y, height, cut_off)]. Returns stable IDs, same order.

        cut_off means the box touches the left or right picture edge. Someone
        there is entering or leaving, so those are never reconnected.
        """
        result = [None] * len(detections)
        used = set()
        # Known IDs first, so a new ID can never steal a visible identity.
        for i, (raw_id, *_rest) in enumerate(detections):
            stable = self._raw_to_stable.get(raw_id)
            if stable is not None and stable not in used:
                result[i] = stable
                used.add(stable)

        pairs = []
        for i, (_raw, x, y, height, cut_off) in enumerate(detections):
            if result[i] is None and not cut_off:
                for stable, person in self._identities.items():
                    error = self._match_error(person, frame, x, y, height)
                    if stable not in used and error is not None:
                        pairs.append((error, i, stable))
        for _error, i, stable in sorted(pairs):  # closest match wins
            if result[i] is None and stable not in used:
                result[i] = stable
                used.add(stable)

        for i, (raw_id, x, y, height, cut_off) in enumerate(detections):
            if result[i] is None:
                result[i] = self._next_id
                self._next_id += 1
            self._raw_to_stable[raw_id] = result[i]
            self._remember(result[i], frame, x, y, height, cut_off)
        return result

    def _match_error(self, person, frame, x, y, height):
        gap = frame - person.frame
        if person.cut_off or not 1 <= gap <= self.max_gap:
            return None
        ratio = max(height, person.height) / max(1.0, min(height, person.height))
        if ratio > self.max_height_ratio:
            return None
        error = math.hypot(x - person.x - person.vx * gap, y - person.y - person.vy * gap)
        error /= max(height, person.height)
        return error if error <= self.gate else None

    def _remember(self, stable, frame, x, y, height, cut_off):
        old = self._identities.get(stable)
        new = _Identity(x, y, height, frame, cut_off)
        if old and frame > old.frame:
            gap = frame - old.frame
            new.vx = 0.7 * old.vx + 0.3 * (x - old.x) / gap
            new.vy = 0.7 * old.vy + 0.3 * (y - old.y) / gap
        self._identities[stable] = new
