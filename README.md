# Crossline: people counter

Upload a video, draw a line across an entrance, and get IN and OUT totals you can check against the footage, one crossing at a time.

**Live app:** https://zahsxnq3brhovspyavevfm.streamlit.app/ (it sleeps after 12 hours without visitors; press the wake-up button and wait a moment)

![Results screen: totals, annotated video and the list of decisions](docs/results.jpg)

*The picture shows a generated clip. Reference footage is not published in this repository.*

## Features

- **Draw the line on the video.** Drag its ends or the whole line, with mouse, touch or arrow keys, or type exact coordinates. Click the IN tag to swap the entry direction.
- **Watch it count.** The annotated picture and totals update during processing, and a run can be cancelled.
- **Check every decision.** Each person who reached the line is listed, including those who were *not* counted and why (turned back, or passed beside the line). Select an entry and the video jumps there.
- **See where people walked.** A map of all foot paths shows whether the line is in the right place.
- **Take the results with you.** Annotated MP4, decisions as CSV, and a JSON report with the settings needed to repeat the run.

## Installation

Python 3.12. No GPU needed; an NVIDIA GPU is used when PyTorch finds one.

```
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py            # opens on http://localhost:8501
```

The YOLO weights download automatically on the first run.

Tests and lint:

```
pip install -r requirements-dev.txt
pytest
ruff check .
```

## Usage

1. Upload an MP4 (up to 100 MB; the first 60 seconds are processed).
2. Drag A and B so the line crosses the path people take. Click the IN tag if people enter the other way.
3. Press **Start counting**.
4. On the results page, select entries in the list to check them against the video. **Adjust the line** runs the same video again; **New video** resets everything.

Coordinates are pixels of the picture shown; videos larger than 1280 px are scaled down first. One video is processed at a time, and others wait in a queue. Files on the server are deleted when a run ends; the result stays in memory until the session closes.

## Architecture

```mermaid
flowchart LR
    A[MP4] --> B[video_io<br>check, read, resize]
    B --> C[detector<br>YOLO11 + ByteTrack]
    C --> D[stitcher<br>keep IDs through short gaps]
    D --> E[line_counter<br>crossing rule]
    E --> F[drawing<br>boxes, line, path map]
    F --> G[video_io<br>H.264 MP4]
    E --> H[export<br>CSV, JSON]
    G --> I[ui<br>Streamlit screens]
    H --> I
```

| Path | Job |
|---|---|
| `app.py`, `ui/views.py` | The four screens: upload, line, processing, results |
| `ui/components.py`, `ui/assets/` | Line editor and timeline (plain JavaScript), styles |
| `counter/pipeline.py` | Runs the steps for each frame and builds the report |
| `counter/line_counter.py` | The crossing rule; no video or drawing code |
| `counter/stitcher.py` | Gives a person their old ID back after a short disappearance |
| `counter/detector.py`, `video_io.py`, `drawing.py`, `export.py` | Model, files, pictures, downloads |
| `evaluate.py` | Compares results with hand counts |

`counter/` does not know about Streamlit, so it can be tested and used without the interface.

**Stack:** Python, Ultralytics YOLO11, ByteTrack, PyTorch, OpenCV, FFmpeg, Streamlit, pytest, GitHub Actions.

- **YOLO11n**: pretrained on COCO and small enough for a CPU. YOLO11s can be selected for small or distant people.
- **ByteTrack**: needs no second neural network, and uses low-confidence boxes to keep partly hidden people.

## Crossing rule

The tracked point is the bottom centre of the box (the feet). The line has a buffer band on each side.

1. A person has a confirmed side after 2 processed frames in a row beyond the band.
2. A crossing counts when the confirmed side changes and the path cut the drawn line, not the space past its ends.
3. Boxes touching the left or right picture edge are skipped, because the feet of a half-visible person are not reliable. The confirmed side is also forgotten, because the tracker may hand the ID of someone leaving to someone entering at the same place.
4. Inside the band nothing changes, so standing on the line or turning back counts nothing.
5. The person can be counted again only after completing a crossing the other way.

A new ID appearing within 1.5 seconds, close to where a lost person should be and of similar size, inherits that person's ID and side.

## Test results

Clips are 10-15 second parts of the supplied reference videos at 1280x720, run with YOLO11n and a 12 px buffer. The line is `A x,A y - B x,B y`. Expected counts come from still frames taken every 0.6 s, counted before the app was run on that clip.

| Clip | Line | Entry | Expected IN/OUT | Actual IN/OUT |
|---|---|---|---|---|
| Pedestrian flow, whole video | 620,420 - 1279,550 | Up | 4/0 | 4/0 |
| CCTV People Demo 2, 6-21 s | 300,470 - 1150,470 | Down | 6/3 | 6/3 |
| CCTV People Demo 2, 40-55 s | 200,400 - 1150,400 | Down | 3/3 | 3/3 |
| People Walking, 0-15 s | 0,650 - 1279,650 | Down | 5/3 | 5/3 |
| CCTV People Demo 2, 24-39 s | 200,430 - 1150,430 | Down | 0/3 | 0/2 |
| CCTV People Demo 2, 55-67 s | 200,470 - 1150,470 | Down | 3/2 | 3/2 |

The first four clips were used during development, and the last two to check the result. Four of the six come from the same camera, so this is not a general accuracy figure.

- **CCTV 24-39 s, one missed OUT**: two people walk close together under one umbrella and only one of them is counted.
- **Fixed on People Walking**: this clip first gave 6/5, because the feet of people half outside the picture were trusted. Skipping those boxes gave 5/4. The last extra OUT came from a woman leaving at the right edge while a man walked in at the same place: ByteTrack gave him her ID. Forgetting the side at the edge gives 5/3. The rule was found on this clip, so its result is not independent evidence.
- **Tried and not used**: YOLO11n at 960 px finds all three OUT on CCTV 24-39 s, but adds a false IN there, gives 7/4 instead of 6/3 on CCTV 6-21 s, and is about half as fast.

Processing time for the CCTV 6-21 s clip (15 s, 720p, 25 fps, 375 frames), CPU only:

| Environment | Time | Frames per second | Result IN/OUT |
|---|---|---|---|
| Streamlit Community Cloud, Linux (hosted app) | 28-38 s | 10-14 | 6/3 |
| Laptop on battery, Intel i7-1255U, Windows | 32-59 s | 6-12 | 6/3 |

The automated tests cover the crossing rule (jitter, turning back, lingering, fast jumps, opposite crossings, walking around the line), ID stitching, exports, damaged files, the interface flow, and a full run of the real model on a clip generated during the test. They run on every push.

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

The confidence shown on the results page is how sure YOLO is about its boxes. It is not the counting accuracy.

## Deploy (Streamlit Community Cloud, free)

1. Push this repository to GitHub.
2. On https://share.streamlit.io choose Create app, then the repository, branch `main` and file `app.py`.
3. Under Advanced settings choose Python 3.12, then Deploy.

`packages.txt` holds the Linux libraries OpenCV needs. The app uses no API keys or secrets.

## AI tools and external code

- **Claude Code** (AI coding assistant) was used to write the code, interface, tests and documentation, and to make the expected counts above.
- **Libraries**: Ultralytics YOLO11 and ByteTrack (AGPL-3.0), PyTorch, Streamlit, OpenCV, imageio-ffmpeg. Font: Barlow, from Google Fonts.
- **Test picture**: the generated clip uses a person cut from the sample photo in the Ultralytics package.
- **Custom logic**: the crossing rule, ID stitching, line editor and timeline were written for this project. No library line counter is used.
