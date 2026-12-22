"""Everything drawn on the frames."""
import cv2

IN_COLOR = (80, 200, 80)
OUT_COLOR = (60, 90, 240)
LINE_COLOR = (0, 220, 255)
BOX_COLOR = (230, 160, 40)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def _text(frame, text, org, color, scale=0.6):
    cv2.putText(frame, text, org, FONT, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(frame, text, org, FONT, scale, color, 1, cv2.LINE_AA)


def draw_line(frame, line, margin):
    nx, ny = line.entry_normal
    a, b = (line.ax, line.ay), (line.bx, line.by)
    for offset in (-margin, margin):  # edges of the buffer band
        cv2.line(frame, *[(round(x + nx * offset), round(y + ny * offset)) for x, y in (a, b)],
                 LINE_COLOR, 1, cv2.LINE_AA)
    cv2.line(frame, *[(round(x), round(y)) for x, y in (a, b)], LINE_COLOR, 3, cv2.LINE_AA)
    _text(frame, "A", (round(line.ax) + 5, round(line.ay) - 8), LINE_COLOR)
    _text(frame, "B", (round(line.bx) - 18, round(line.by) - 8), LINE_COLOR)
    mx, my = (line.ax + line.bx) / 2, (line.ay + line.by) / 2
    tip = (round(mx + nx * 60), round(my + ny * 60))
    cv2.arrowedLine(frame, (round(mx), round(my)), tip, IN_COLOR, 3, cv2.LINE_AA, tipLength=0.3)
    _text(frame, "IN", (tip[0] + 8, tip[1]), IN_COLOR, 0.7)


def draw_person(frame, track_id, box, direction=None):
    """direction: set for a moment after a crossing, to highlight it."""
    color = {"IN": IN_COLOR, "OUT": OUT_COLOR}.get(direction, BOX_COLOR)
    x1, y1, x2, y2 = map(round, box)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3 if direction else 2)
    cv2.circle(frame, ((x1 + x2) // 2, y2), 4, color, -1)
    _text(frame, f"ID {track_id}" + (f" {direction}" if direction else ""), (x1, max(15, y1 - 6)), color, 0.5)


def draw_counts(frame, in_count, out_count, seconds):
    cv2.rectangle(frame, (0, 0), (330, 40), (30, 30, 30), -1)
    _text(frame, f"IN: {in_count}", (10, 28), IN_COLOR, 0.8)
    _text(frame, f"OUT: {out_count}", (110, 28), OUT_COLOR, 0.8)
    _text(frame, f"{seconds:5.1f}s", (240, 28), (255, 255, 255), 0.7)
