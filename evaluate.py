"""Compare actual with hand-counted totals.  python evaluate.py videos/clips.json

clips.json: [{"video": "a.mp4", "line": [ax, ay, bx, by], "entry": "Down / Right",
              "margin": 12, "expected_in": 3, "expected_out": 2}]
"""
import json
import sys
from pathlib import Path

from counter.line_counter import ENTRY_DOWN_RIGHT, CountingLine
from counter.pipeline import process_video


def main(config_path):
    config = Path(config_path)
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    print("| Clip | Expected IN/OUT | Actual IN/OUT | Time (s) |\n|---|---|---|---|")
    for clip in json.loads(config.read_text(encoding="utf-8")):
        source = config.parent / clip["video"]
        line = CountingLine(*clip["line"], clip.get("entry", ENTRY_DOWN_RIGHT))
        for last in process_video(source, line, str(out_dir / source.name), clip.get("margin", 12)):
            pass
        print(f"| {source.name} | {clip['expected_in']}/{clip['expected_out']} "
              f"| {last.in_count}/{last.out_count} | {last.elapsed:.1f} |", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
