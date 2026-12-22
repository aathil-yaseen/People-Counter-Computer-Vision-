"""Everything drawn on the frames. Colours are BGR."""
import cv2
import numpy as np

IN_COLOR = (107, 168, 23)
OUT_COLOR = (47, 73, 226)
LINE_COLOR = (0, 200, 255)
NEUTRAL = (245, 245, 245)
INK = (26, 24, 22)
DIRECTION_COLORS = {"IN": IN_COLOR, "OUT": OUT_COLOR}
FONT = cv2.FONT_HERSHEY_SIMPLEX


def _chip(frame, text, x, y, background, color, scale=0.45):
    """Text on a solid background; (x, y) is the bottom-left corner."""
    (width, height), _ = cv2.getTextSize(text, FONT, scale, 1)
    x = int(np.clip(x, 0, max(0, frame.shape[1] - width - 10)))
    y = max(y, height + 10)
    cv2.rectangle(frame, (x, y - height - 10), (x + width + 10, y), background, -1)
    cv2.putText(frame, text, (x + 5, y - 5), FONT, scale, color, 1, cv2.LINE_AA)


def draw_line(frame, line, margin):
    nx, ny = line.entry_normal
    ends = [(line.ax, line.ay), (line.bx, line.by)]

    def shifted(offset):
        return [(round(x + nx * offset), round(y + ny * offset)) for x, y in ends]

    for offset in (-margin, margin):  # edges of the buffer band
        cv2.line(frame, *shifted(offset), LINE_COLOR, 1, cv2.LINE_AA)
    cv2.line(frame, *shifted(0), LINE_COLOR, 3, cv2.LINE_AA)
    mx, my = (line.ax + line.bx) / 2, (line.ay + line.by) / 2
    tip = (round(mx + nx * 46), round(my + ny * 46))
    cv2.arrowedLine(frame, (round(mx), round(my)), tip, LINE_COLOR, 3, cv2.LINE_AA, tipLength=0.35)
    _chip(frame, "IN", tip[0] + 10, tip[1] + 8, LINE_COLOR, INK)


def draw_trail(frame, points, color):
    if len(points) > 1:
        cv2.polylines(frame, [np.int32(points)], False, color, 2, cv2.LINE_AA)


def draw_person(frame, track_id, person, direction=None):
    """direction: set for a moment after a crossing, to highlight it."""
    color = DIRECTION_COLORS.get(direction, NEUTRAL)
    x1, y1, x2, y2 = map(round, person[1:5])
    cv2.rectangle(frame, (x1, y1), (x2, y2), INK, 4)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3 if direction else 2)
    label = f"{track_id}  {person.confidence:.0%}" + (f"  {direction}" if direction else "")
    _chip(frame, label, x1 - 1, y1, color, NEUTRAL if direction else INK)


def draw_counts(frame, in_count, out_count, seconds):
    cells = ((f"IN {in_count}", IN_COLOR), (f"OUT {out_count}", OUT_COLOR), (f"{seconds:.1f} s", INK))
    for i, (text, color) in enumerate(cells):
        x = 12 + i * 112
        cv2.rectangle(frame, (x, 12), (x + 108, 48), color, -1)
        cv2.putText(frame, text, (x + 12, 38), FONT, 0.7, NEUTRAL, 2, cv2.LINE_AA)


def draw_path_map(frame, line, margin, paths, events):
    """Every foot path on one picture; counted people are coloured by direction."""
    canvas = cv2.addWeighted(cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), 0.45,
                             np.full_like(frame, 255), 0.55, 0)
    crossings = {}
    for event in events:
        crossings.setdefault(event.track_id, []).append(event)
    for track_id, points in sorted(paths.items(), key=lambda item: item[0] in crossings):
        start = 0
        # Each part of a path takes the colour of the crossing it leads to.
        for event in crossings.get(track_id, []):
            end = next((i for i, point in enumerate(points) if point[0] > event.frame), len(points))
            color = DIRECTION_COLORS[event.kind]
            draw_trail(canvas, [p[1:] for p in points[start:end]], color)
            if end:
                cv2.circle(canvas, tuple(np.int32(points[end - 1][1:])), 7, color, -1, cv2.LINE_AA)
            start = max(0, end - 1)
        last = DIRECTION_COLORS[crossings[track_id][-1].kind] if track_id in crossings else (150, 145, 140)
        draw_trail(canvas, [p[1:] for p in points[start:]], last)
    draw_line(canvas, line, margin)
    return canvas
