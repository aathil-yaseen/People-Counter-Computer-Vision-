"""Crossing rule: decides when a tracked person has completed a crossing.

The line has a buffer band on both sides. A track gets a confirmed side only
after its foot point has been beyond the band for `confirm_frames` updates.
A crossing is counted when the confirmed side changes AND the track passed
through the drawn segment, not around one of its ends.

People who reached the line but were not counted are logged with the reason,
so every total can be checked against the footage.
"""
import math
from dataclasses import dataclass, field

ENTRY_DOWN_RIGHT = "Down / Right"
ENTRY_UP_LEFT = "Up / Left"

TURNED_BACK = "TURNED BACK"
WENT_AROUND = "WENT AROUND"
NEAR_END = 0.25  # "went around" is only logged this close to an end, in line lengths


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
class Decision:
    frame: int
    track_id: int
    kind: str  # "IN", "OUT", TURNED_BACK or WENT_AROUND


@dataclass
class _TrackState:
    side: int = 0            # confirmed side: -1 outside, +1 inside, 0 unknown
    pending_side: int = 0    # side being confirmed
    pending_frames: int = 0
    last_point: tuple = None
    last_distance: float = 0.0
    crossed_segment: bool = False  # did the latest line crossing hit the segment?
    crossed_near_end: bool = False  # ...or pass just beside one of its ends?
    far_frames: int = 0            # updates in a row past the line, not confirmed yet
    reached_line: bool = False     # was past the line long enough to mean it
    logged: set = field(default_factory=set)  # rejection reasons already logged


class LineCounter:
    def __init__(self, line, margin=12.0, confirm_frames=2, end_tolerance=0.02):
        self.line = line
        self.margin = margin
        self.confirm_frames = confirm_frames
        self.end_tolerance = end_tolerance
        self.in_count = 0
        self.out_count = 0
        self.events = []    # counted crossings
        self.rejected = []  # reached the line, not counted
        self._tracks = {}

    def update(self, frame, track_id, x, y, cut_off=False):
        """Feed one foot point. Returns a Decision if a crossing just completed.

        cut_off: the box touches the left or right picture edge, so the person
        is only partly visible and the foot point is not reliable. Skip it, and
        forget the side: one person may leave there while another enters, and
        the tracker can give the second person the first one's ID.
        """
        if cut_off:
            self._tracks.pop(track_id, None)
            return None
        state = self._tracks.setdefault(track_id, _TrackState())
        distance = self.line.signed_distance(x, y)
        self._note_line_contact(state, x, y, distance)
        state.last_point, state.last_distance = (x, y), distance
        past_line = state.crossed_segment and distance * state.side < 0
        state.far_frames = state.far_frames + 1 if past_line else 0
        state.reached_line = state.reached_line or state.far_frames >= self.confirm_frames

        if abs(distance) <= self.margin:  # inside the band: undecided
            state.pending_side = state.pending_frames = 0
            return None

        side = 1 if distance > 0 else -1
        if side == state.side:
            state.pending_side = state.pending_frames = 0
            if state.reached_line:
                state.reached_line = False
                self._reject(state, frame, track_id, TURNED_BACK)
            return None
        if side != state.pending_side:
            state.pending_side, state.pending_frames = side, 0
        state.pending_frames += 1
        if state.pending_frames < self.confirm_frames:
            return None

        previous, state.side = state.side, side
        state.pending_side = state.pending_frames = 0
        state.reached_line, state.far_frames = False, 0
        if previous == 0:
            return None  # first known side
        if not state.crossed_segment:
            if state.crossed_near_end:
                self._reject(state, frame, track_id, WENT_AROUND)
            return None
        return self._record(frame, track_id, side)

    def _note_line_contact(self, state, x, y, distance):
        """On a sign change, find where the movement cut the (infinite) line."""
        if state.last_point is None or (state.last_distance > 0) == (distance > 0):
            return
        px, py = state.last_point
        ratio = state.last_distance / (state.last_distance - distance)
        along = self.line.position_along(px + (x - px) * ratio, py + (y - py) * ratio)
        state.crossed_segment = -self.end_tolerance <= along <= 1 + self.end_tolerance
        state.crossed_near_end = -NEAR_END <= along <= 1 + NEAR_END

    def _record(self, frame, track_id, side):
        direction = "IN" if side > 0 else "OUT"
        if side > 0:
            self.in_count += 1
        else:
            self.out_count += 1
        event = Decision(frame, track_id, direction)
        self.events.append(event)
        return event

    def _reject(self, state, frame, track_id, reason):
        """Log each reason once per person; someone lingering would fill the log."""
        if reason not in state.logged:
            state.logged.add(reason)
            self.rejected.append(Decision(frame, track_id, reason))
