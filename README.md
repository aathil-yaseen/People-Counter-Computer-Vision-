# People Counter

A web app that detects people in an MP4 video, tracks them, and counts how many cross a line in each direction.

**Live app:** https://zahsxnq3brhovspyavevfm.streamlit.app/ (it sleeps after 12 hours without visitors; press the wake-up button and wait a moment)

## Setup

Python 3.12. No GPU needed.

```
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py            # opens on http://localhost:8501
```

The YOLO weights download automatically on the first run.

To run the tests:

```
pip install -r requirements-dev.txt
pytest
```

## Use

1. Upload an MP4 (up to 100 MB; the first 60 seconds are processed).
2. Type the coordinates of line points A and B. They are pixels of the picture shown, which updates with the line; videos larger than 1280 px are scaled down first.
3. Choose which direction is entry. The green arrow shows it.
4. Press Start. Uploading another video stops the current run and resets everything. One video is processed at a time; others wait in a queue.

Files on the server are deleted when a run ends; the result stays in memory until the session closes.

## How it works

| File | Job |
|---|---|
| `app.py` | Web interface (Streamlit) |
| `counter/pipeline.py` | Runs the steps for each frame |
| `counter/detector.py` | YOLO11 person detection and ByteTrack |
| `counter/stitcher.py` | Gives a person their old ID back after a short disappearance |
| `counter/line_counter.py` | The crossing rule |
| `counter/video_io.py`, `drawing.py` | Reading, writing and drawing |
| `evaluate.py` | Compares results with hand counts |

- **YOLO11n**: pretrained on COCO and small enough for a CPU. YOLO11s can be selected for small or distant people.
- **ByteTrack**: needs no second neural network, and uses low-confidence boxes to keep partly hidden people.

## Crossing rule

The tracked point is the bottom centre of the box (the feet). The line has a buffer band on each side.

1. A person has a confirmed side after 2 processed frames in a row beyond the band.
2. A crossing counts when the confirmed side changes and the path cut the drawn line, not the space past its ends.
3. Boxes touching the left or right picture edge are skipped, because the feet of a half-visible person are not reliable.
4. Inside the band nothing changes, so standing on the line or turning back counts nothing.
5. The person can be counted again only after completing a crossing the other way.

A new ID appearing within 1.5 seconds, close to where a lost person should be and of similar size, inherits that person's ID and side.

## Known limitations

| Failure | Effect on totals |
|---|---|
| Person first detected already on the line or past it | Crossing missed |
| Hidden for longer than 1.5 s while crossing | Crossing missed |
| Two people swap IDs near the line | Possible missed or extra count |
| Feet hidden, so the box bottom jumps for 2+ frames | Possible extra count |
| Very small, distant or tightly packed people | Not detected, so undercounted |
| Crossing while touching the left or right picture edge | Missed; keep the line away from the edges |
| Edited video with scene changes | Possible extra counts; use one continuous shot |
| Moving camera | Not supported; the line is fixed in the picture |

## Test results

Clips are 10-15 second parts of the supplied reference videos at 1280x720, run with YOLO11n and a 12 px buffer. The line is `A x,A y - B x,B y`. Expected counts come from still frames taken every 0.6 s, counted before the app was run on that clip.

| Clip | Line | Entry | Expected IN/OUT | Actual IN/OUT |
|---|---|---|---|---|
| Pedestrian flow, whole video | 620,420 - 1279,550 | Up | 4/0 | 4/0 |
| CCTV People Demo 2, 6-21 s | 300,470 - 1150,470 | Down | 6/3 | 6/3 |
| CCTV People Demo 2, 40-55 s | 200,400 - 1150,400 | Down | 3/3 | 3/3 |
| People Walking, 0-15 s | 0,650 - 1279,650 | Down | 5/3 | 5/4 |
| CCTV People Demo 2, 24-39 s | 200,430 - 1150,430 | Down | 0/3 | 0/2 |
| CCTV People Demo 2, 55-67 s | 200,470 - 1150,470 | Down | 3/2 | 3/2 |

The first four clips were used during development, and the last two to check the result. Four of the six come from the same camera, so this is not a general accuracy figure.

Observations:

- **People Walking, one extra OUT**: a woman leaves at the right edge while a man walks in at the same place, and ByteTrack moves her ID to him. The ID jumps up the picture and looks like a crossing.
- **CCTV 24-39 s, one missed OUT**: two people walk close together under one umbrella and only one of them is counted. YOLO11s counts all three OUT but adds one false IN.
- **Fixed during development**: the feet of people half outside the picture were trusted, which gave 6/5 on People Walking. Those boxes are now skipped.

Unit tests cover jitter, turning back, lingering, fast jumps, opposite crossings, ID changes and walking around the line. Vertical and HEVC videos, damaged files, two users at once and removing a video during processing were also checked.

Processing time for the CCTV 6-21 s clip (15 s, 720p, 25 fps, 375 frames), CPU only:

| Environment | Time | Result IN/OUT |
|---|---|---|
| Streamlit Community Cloud, Linux (hosted app) | 27.6 s | 6/3 |
| Laptop, Intel i7-1255U, Windows | 25.5 s | 6/3 |

## Deploy (Streamlit Community Cloud, free)

1. Push this repository to GitHub.
2. On https://share.streamlit.io choose Create app, then the repository, branch `main` and file `app.py`.
3. Under Advanced settings choose Python 3.12, then Deploy.

`packages.txt` holds the Linux libraries OpenCV needs.

## AI tools and external code

- **Claude Code** (AI coding assistant) was used to write the code, tests and documentation, and to make the expected counts above.
- **Libraries**: Ultralytics YOLO11 and ByteTrack (AGPL-3.0), Streamlit, OpenCV, imageio-ffmpeg.
- **Custom logic**: the crossing rule and ID stitching were written for this project. No library line counter is used.
