"""Crossing rule: decides when a tracked person has completed a crossing.

The line has a buffer band on both sides. A track gets a confirmed side only
after its foot point has been beyond the band for `confirm_frames` updates.
A crossing is counted when the confirmed side changes AND the track passed
through the drawn segment, not around one of its ends.
"""
import math
from dataclasses import dataclass

ENTRY_DOWN_RIGHT = "Down / Right"
ENTRY_UP_LEFT = "Up / Left"


@dataclass(frozen=True)
class CountingLine:
    ax: float
    ay: float
    bx: float
    by: float
    entry: str = ENTRY_DOWN_RIGHT

    def __post_init__(self):
        if self.length < 10:
            raise ValueError("The two line points must be at least 10 pixels apart.")
        if self.entry not in (ENTRY_DOWN_RIGHT, ENTRY_UP_LEFT):
            raise ValueError(f"Unknown entry direction: {self.entry}")

    @property
    def length(self):
        return math.hypot(self.bx - self.ax, self.by - self.ay)

    @property
    def entry_normal(self):
        """Unit vector perpendicular to the line, pointing the way people ENTER."""
        nx = -(self.by - self.ay) / self.length
        ny = (self.bx - self.ax) / self.length
        # Make it point down (flat lines) or right (steep lines), so the order
        # in which the two points were given does not matter.
        dominant = ny if abs(ny) >= abs(nx) else nx
        if dominant < 0:
            nx, ny = -nx, -ny
        if self.entry == ENTRY_UP_LEFT:
            nx, ny = -nx, -ny
        return nx, ny

    def signed_distance(self, x, y):
        """Pixels from the line; positive on the inside (entry) side."""
        nx, ny = self.entry_normal
        return (x - self.ax) * nx + (y - self.ay) * ny

    def position_along(self, x, y):
        """0 at point A, 1 at point B; outside 0..1 is beyond the ends."""
        dx, dy = self.bx - self.ax, self.by - self.ay
        return ((x - self.ax) * dx + (y - self.ay) * dy) / self.length**2


@dataclass(frozen=True)
class CrossingEvent:
    frame: int
    track_id: int
    direction: str  # "IN" or "OUT"


@dataclass
class _TrackState:
    side: int = 0            # confirmed side: -1 outside, +1 inside, 0 unknown
    pending_side: int = 0    # side being confirmed
    pending_frames: int = 0
    last_point: tuple = None
    last_distance: float = 0.0
    crossed_segment: bool = False  # did the latest line crossing hit the segment?


class LineCounter:
    def __init__(self, line, margin=12.0, confirm_frames=2, end_tolerance=0.02):
        self.line = line
        self.margin = margin
        self.confirm_frames = confirm_frames
        self.end_tolerance = end_tolerance
        self.in_count = 0
        self.out_count = 0
        self.events = []
        self._tracks = {}

    def update(self, frame, track_id, x, y, cut_off=False):
        """Feed one foot point. Returns a CrossingEvent if one just completed.

        cut_off: the box touches the left or right picture edge, so the person
        is only partly visible and the foot point is not reliable. Skip it.
        """
        if cut_off:
            return None
        state = self._tracks.setdefault(track_id, _TrackState())
        distance = self.line.signed_distance(x, y)
        self._note_line_contact(state, x, y, distance)
        state.last_point, state.last_distance = (x, y), distance

        if abs(distance) <= self.margin:  # inside the band: undecided
            state.pending_side = state.pending_frames = 0
            return None

        side = 1 if distance > 0 else -1
        if side == state.side:
            state.pending_side = state.pending_frames = 0
            return None
        if side != state.pending_side:
            state.pending_side, state.pending_frames = side, 0
        state.pending_frames += 1
        if state.pending_frames < self.confirm_frames:
            return None

        previous, state.side = state.side, side
        state.pending_side = state.pending_frames = 0
        if previous == 0 or not state.crossed_segment:
            return None  # first known side, or walked around the end of the line
        return self._record(frame, track_id, side)

    def _note_line_contact(self, state, x, y, distance):
        """On a sign change, find where the movement cut the (infinite) line."""
        if state.last_point is None or (state.last_distance > 0) == (distance > 0):
            return
        px, py = state.last_point
        ratio = state.last_distance / (state.last_distance - distance)
        along = self.line.position_along(px + (x - px) * ratio, py + (y - py) * ratio)
        state.crossed_segment = -self.end_tolerance <= along <= 1 + self.end_tolerance

    def _record(self, frame, track_id, side):
        direction = "IN" if side > 0 else "OUT"
        if side > 0:
            self.in_count += 1
        else:
            self.out_count += 1
        event = CrossingEvent(frame, track_id, direction)
        self.events.append(event)
        return event
