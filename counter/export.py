"""Downloadable results."""
import csv
import io
import json


def decisions_csv(report):
    """One row per person who reached the line, counted or not."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["time_s", "track_id", "decision", "counted"])
    for d in report.decisions:
        writer.writerow([f"{d.frame / report.fps:.2f}", d.track_id, d.kind, "yes" if d.kind in ("IN", "OUT") else "no"])
    return out.getvalue()


def report_json(report, video_name, line, margin, model):
    """Settings and results together, so a run can be repeated."""
    return json.dumps({
        "video": video_name,
        "settings": {"line": [line.ax, line.ay, line.bx, line.by], "entry": line.entry,
                     "buffer_px": margin, "model": model},
        "totals": {"in": report.in_count, "out": report.out_count},
        "decisions": [{"time_s": round(d.frame / report.fps, 2), "track_id": d.track_id, "decision": d.kind}
                      for d in report.decisions],
        "processing": {"frames": report.frames, "seconds": round(report.elapsed, 1),
                       "mean_confidence": round(report.mean_confidence, 3)},
    }, indent=2)
