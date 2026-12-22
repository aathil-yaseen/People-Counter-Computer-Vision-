"""Compare the app's totals with hand counts.  python evaluate.py videos/clips.json

clips.json: [{"video": "a.mp4", "line": [ax, ay, bx, by], "entry": "Down / Right",
              "margin": 12, "expected_in": 3, "expected_out": 2}]
"""
import argparse
import json
from pathlib import Path

from counter.line_counter import ENTRY_DOWN_RIGHT, CountingLine
from counter.pipeline import VideoRun


def main(config_path):
    config = Path(config_path)
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    print("| Clip | Expected IN/OUT | Actual IN/OUT | Time (s) |\n|---|---|---|---|")
    for clip in json.loads(config.read_text(encoding="utf-8")):
        source = config.parent / clip["video"]
        line = CountingLine(*clip["line"], clip.get("entry", ENTRY_DOWN_RIGHT))
        run = VideoRun(source, line, clip.get("margin", 12))
        for _step in run.process(str(out_dir / source.name)):
            pass
        report = run.report()
        print(f"| {source.name} | {clip['expected_in']}/{clip['expected_out']} "
              f"| {report.in_count}/{report.out_count} | {report.elapsed:.1f} |", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare the app's totals with hand counts.")
    parser.add_argument("config", help="JSON file with clips, lines and expected counts")
    main(parser.parse_args().config)
