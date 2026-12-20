# SafeGap: near-miss and speed audit from one phone video

Road Safety Innovation Challenge and Hackathon 2027 · **Theme: Protecting Two-Wheeler Riders and Pedestrians**, with speed analysis that also serves *Safer Speeds on Rural Roads and Highways*.

## 1. Theme and problem
**Theme:** Protecting Two-Wheeler Riders and Pedestrians.

**Problem.** In 2024, two-wheeler occupants were 46.2% and pedestrians 20.6% of India's road deaths (MoRTH, *Road Accidents in India 2024*). A crossing is recognised as dangerous only after people die there: a stretch becomes an official blackspot after 5 fatal or grievous crashes, or 10 deaths, within 3 years, and whether a fix worked is judged after another 3 years. Road agencies have no quick, cheap way to measure danger at a crossing *before* the deaths, or to check within weeks whether a fix helped.

**Who gets hurt, where and when.** Pedestrians and two-wheeler riders crossing or merging into faster cars, buses and trucks, at unsignalised crossings where highways and arterial roads run through towns and villages: bus stops, markets, school gates and junctions. Risk is highest at speed and in poor light.

## 2. Solution overview
SafeGap turns one hour of roadside phone video into a **site safety card**:
- **Near-misses**, timed by post-encroachment time (PET: the gap between one road user leaving a spot and the next one reaching it), and counted only when the two were closing at a speed that could injure (default 15 km/h). Slow nudging in queues is recorded but never counted.
- **Rates that account for traffic:** conflicts per 1,000 pedestrian crossings and per 1,000 two-wheeler passes, as well as per hour, so a busier day does not look more dangerous.
- **Vehicle speeds** through a speed trap against the posted limit (85th percentile, share over the limit).
- **Proof for every count:** each near-miss has a 4-second clip, with people blurred, ordered most dangerous first, for an engineer to confirm or reject.
- **Before/after:** film again after a fix; SafeGap reports the change in conflict rate with a 95% interval.

| Site safety card | Review queue |
| --- | --- |
| ![Site card](docs/img/site_card.png) | ![Review](docs/img/review.png) |

**Who uses it.** A road engineer, or the District Road Safety Committee's technical member (PWD, NHAI/state highway division, traffic police engineering cell), to rank candidate crossings, choose a fix (zebra and refuge island, speed table, signal, lighting) and check it within weeks. It runs offline on one laptop; no CV expertise is needed, only a tape measure for calibration.

**Pilot plan (proposed; no partner agreed yet).**
1. With one District Road Safety Committee, pick 5 unsignalised crossings on a highway through villages, chosen from local knowledge and iRAD crash records.
2. At each, film 1 hour at the morning peak and 30 minutes at dusk from an overbridge, rooftop or pole; tape-measure 5-6 calibration points; drive 3 GPS-logged speed runs through the trap.
3. Process, review every counted event, and deliver site cards in a week. Measure precision after review and speed error against GPS (`scripts/eval_speed.py`, `scripts/eval_conflicts.py`).
4. The committee fixes the worst site; SafeGap films it again 4-8 weeks later and reports the change per 1,000 crossings.
5. **Success:** counted conflicts that reviewers confirm; site ranking that agrees with iRAD crash history; a measurable drop after the fix.

**After the pilot and at scale.** One trained engineer can film about 2 sites a day, and processing runs unattended overnight. Review time grows with the number of counted events, at about 20-30 seconds each: at the very congested Cuttack sample junction SafeGap counts about 160 per hour of video (roughly an hour of review), while quieter crossings need far less. Reviewing a random sample of events instead of all of them (with the precision this measures) keeps busy sites manageable. A district can audit 20 candidate crossings in about two to three weeks. The outputs are small CSV and JSON files, so a state transport department can rank sites across districts on one per-1,000-crossings scale. Each new site needs only a vantage point at least 6 m up, a tape measure and about 15 minutes of calibration.

The app opens on a landing page that explains SafeGap with its own output: a 10-second loop of the Cuttack sample with SafeGap's tracks and the critical near-miss drawn on, an animated top-down crossing that shows how one near-miss is timed, and the validation numbers with the conditions not yet tested. Every picture on it is rebuilt from the repo by `python scripts/make_landing_media.py`. The six steps sit in a sidebar with the site and session picker, a status line (calibrated, processed, how many near-misses reviewed) and a badge on each step. The interface uses the Overpass typeface, bundled in `static/fonts/` under the SIL Open Font License, so it works offline; animations switch off when the computer asks for reduced motion.

![SafeGap landing page](docs/img/landing.jpg)

## 3. How it works
Detection (UVH-26 for 13 Indian vehicle types + YOLO11 for people) → ByteTrack → riders dropped as separate people → homography to metres → track fragments joined → smoothing → speed trap + PET grid with closing-speed grading → exposure counts → event clips (blurred, most dangerous first) → human review → site card and before/after comparison.

Method, thresholds, references and limitations: [docs/method.md](docs/method.md). Privacy and licences: [docs/privacy.md](docs/privacy.md).

## 4. Setup and run
Python 3.10-3.13. **Linux / macOS:**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py     # UVH-26 + YOLO11 weights, prints the class mapping
pytest -q                              # 22 automated checks
streamlit run app.py                   # opens http://localhost:8501
```
**Windows (PowerShell):** run each line separately.
```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\download_models.py
python -m pytest -q
streamlit run app.py
```
NVIDIA GPU (optional, about 5x faster): before `pip install -r requirements.txt`, run `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126`.

The bundled sample site `sample_cuttack` opens with results already computed (events, clips, speeds), so no GPU or model download is needed to see the demo. If Hugging Face is unreachable, `download_models.py` cannot fetch UVH-26 and the pipeline falls back to COCO vehicle classes: it still runs, but autos and Indian vehicle types are detected less well.

In the app (the sidebar lists the six steps; links like `/site-card?site=sample_cuttack&session=part2_second_half` open a step directly, and the address bar always holds the link to what is on screen): create a site → upload a session → click 4-6 calibration points and type their metres → draw the conflict zone and speed trap → Process → Review → Site card → Compare.

Command line alternative:
```bash
python -m safegap.pipeline --video data/sites/siteA/before_day1/video.mp4 \
  --site data/sites/siteA/site.json --out data/sites/siteA/before_day1/out
```
Add `--min-rel-kmh 0 --no-stitch` to reproduce SafeGap v1 (grading by time gap only, no track joining).

**Processing time** (imgsz 960, 10 fps, both detectors, including model load and clip export):

| Machine | Time per minute of video | Measured |
| --- | --- | --- |
| Laptop, GTX 1650 Ti (4 GB) | about 1.6 min | 2.2-min clip in 3 min 38 s |
| Cloud VM, 4 CPU cores, no GPU | about 3-4 min | 67 s sample clips in 193 s and 252 s |
| Laptop, Intel Core i5-10300H, no GPU | about 11 min | 67 s sample clip in 12 min 41 s |

Re-runs from cached detections (for example after changing thresholds) take under a minute.

## 5. Data and components
**Components and cost per audit kit** (indicative Indian retail prices, December 2026; verify before budgeting):

| Item | Purpose | Approx. cost (₹) |
| --- | --- | --- |
| Smartphone filming 1080p, 25-30 fps | Camera | 0 (an existing phone) to 12,000 |
| Tripod with phone clamp, railing clamp | Steady elevated view | 1,500-3,000 |
| Power bank, 20,000 mAh | 1-hour recordings | 1,500 |
| Measuring tape, 30 m | Calibration points | 500 |
| Laptop | Processing and review | 0 (existing office laptop, CPU) or 60,000-80,000 (4 GB NVIDIA GPU, 5-7x faster) |
| Software and models | SafeGap, UVH-26, YOLO11 | 0 (open source) |
| **Total** | | **about ₹3,500 with existing phone and laptop; about ₹95,000 fully new with GPU** |

Running cost per site is staff time: about 1 hour of travel and setup, 1 hour filming, 15 minutes of calibration, unattended processing, and review at about 20-30 seconds per counted event.

**Data and models**
- Bundled sample: "Moving vehicles in Link road, Cuttack, Odisha" by Psubhashish, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Moving_vehicles_in_Link_road,_Cuttack,_Odisha.webm), CC BY-SA 3.0; re-encoded to MP4 without audio and split into two 67 s halves. Its calibration is approximate (vanishing geometry + an assumed 9 m carriageway, see `site.json` → `calibration_note`); its derived outputs are shared under CC BY-SA 3.0. The two halves stand in for "before" and "after" only to demonstrate the comparison; no change happened between them.
- Validation video and labels: VisDrone2019-MOT val (Zhu et al., "Detection and Tracking Meet Drones Challenge", TPAMI 2021; [github.com/VisDrone/VisDrone-Dataset](https://github.com/VisDrone/VisDrone-Dataset)), sequences uav0000137_00458_v, uav0000339_00001_v and uav0000305_00000_v. Research use; not redistributed: `scripts/visdrone_to_safegap.py` rebuilds the sessions (download steps in [docs/validation.md](docs/validation.md)).
- Calibration: approximate, from road features (see docs/calibration_without_tape.md).
- Models: UVH-26 YOLOv11-S (IISc AIM, Apache-2.0), YOLO11-S COCO (Ultralytics, AGPL-3.0; see docs/privacy.md for what that means for a deployment).
- Ground truth: VisDrone's hand-labelled boxes with track IDs (riders and sitting people excluded), compared with `scripts/eval_vs_gt.py`. Details: [docs/validation.md](docs/validation.md).

## 6. Results
All numbers are produced by `scripts/eval_vs_gt.py` against VisDrone's hand-labelled tracks (re-run on 20 December 2026; method, settings and library versions in [docs/validation.md](docs/validation.md)). No threshold was tuned on these clips.

| Metric | vd137 busy junction (oblique) | vd339 arterial at dusk (shallow) | vd305 intersection (straight down) |
| --- | --- | --- | --- |
| Detection recall / precision | 0.58 / 0.77 | 0.39 / 0.86 | 0.00 / 0.05 |
| ID switches per 100 labelled tracks (after joining fragments) | 375 | 194 | – |
| Speed MAE, same vehicle (km/h) | 1.2 (16 of 17 vehicles) | 4.5 (9 of 13) | – |
| SafeGap near-misses that are real close calls | **0.88** (22 of 25) | – (0 found) | – (0 found) |
| Near-miss precision / recall (critical+serious, ≥ 15 km/h, within 1.5 s and 3 m) | 0.72 / 0.44 (41 labelled) | – / 0.00 (3 labelled) | – / 0.00 (5 labelled) |
| PET MAE on matched events (s) | 0.67 | – | – |
| Clip length | 7.8 s | 9.2 s | 6.1 s |

**What it says.**
- Once a vehicle is tracked, its speed is accurate (1.2 km/h error at the junction).
- What SafeGap counts is real: 88% of its near-misses match a labelled close call.
- It misses many: detection loses small, distant and crowded road users, so **near-miss counts are lower bounds**, and the dusk clip's 3 conflicts were all missed.
- A straight-down view does not work with these models; film from an elevated, oblique position.

**Where it fails or is untested.**
- **Night and rain: not tested.** Dusk glare already halves detection.
- **Rural highways: not tested.** The validation scenes are Chinese urban traffic from drones; the Indian sample is a congested town junction with no ground truth.
- **Same-direction conflicts** (rear-end, sideswipe) are not measured.
- **Calibration:** the clips' calibrations are approximate. A ±10% scale error moves speeds ±10% and counted near-misses about ±12%, so comparing sites needs tape-measured calibration.

**Speed grading on the Indian sample.** On the Cuttack sample's second half, grading by time gap alone (v1) flagged 5 "near-misses". Four were a car, an auto or a bus/truck and a two-wheeler edging past each other in the queue at closing speeds of 7-11 km/h; with the 15 km/h floor they are recorded as low-speed interactions and not counted. The pedestrian who stepped in front of a motorbike closing at 22 km/h stays critical. Joining track fragments recovers two more events the broken tracks had hidden (another pedestrian and two-wheeler at 24 km/h, and a car and two-wheeler at 17 km/h), so v2 counts 3 events (2 critical, 1 serious) on this clip.

**Earlier published figures.** v1 of this README reported near-miss precision / recall 0.66 / 0.34 at the junction. Re-running v1's settings with today's libraries gives 0.84 / 0.48 instead; the labelled reference itself shifts with the OpenCV version used to stabilise the drone video. Details in docs/validation.md.

Validation tools: `scripts/overlay_gt.py` (check annotation alignment on a frame), `scripts/eval_vs_gt.py`, `scripts/scale_sensitivity.py` (±10% calibration scale), and for your own footage `scripts/eval_speed.py` (GPS runs) and `scripts/eval_conflicts.py` (hand-counted near-misses, template in `data/annotations/`).

### Failure gallery
Where SafeGap goes wrong on the validation clips. Green dot = human label, orange box = SafeGap; frames from VisDrone2019-MOT (Zhu et al., TPAMI 2021), shown for research illustration.

| | |
| --- | --- |
| ![False alarm](docs/failures/1_false_alarm.jpg) **False alarm.** One motorcyclist is found first by the person model, then by the vehicle model under a new ID, so SafeGap scores a crossing between them. | ![Missed near-miss](docs/failures/2_missed_near_miss.jpg) **Missed near-miss.** One of the two road users is hidden behind a car, so there is no track and no PET. |
| ![ID switch](docs/failures/3_id_switch.jpg) **ID switch.** A distant cyclist in a crowd gets 11 SafeGap IDs in 6.6 s. | ![Dusk miss](docs/failures/4_dusk_miss.jpg) **Dusk.** Small figures in glare are missed; all labelled conflicts on this clip were missed. |
| ![Top-down view](docs/failures/5_top_down_view.jpg) **Straight-down view.** The models were trained on angled CCTV and find almost nothing; film at an angle. | |

Fixes these point to (future work): merge a person track that turns into a two-wheeler track at the same spot; footprint-based PET; a higher `imgsz` for small, far road users.

Limitations: see docs/method.md.

## 7. Demo and pitch
- Demo video (≤ 2 min): <link>
- Pitch deck: [docs/SafeGap_deck.pdf](docs/SafeGap_deck.pdf) (also `.pptx`); Drive link: <link>
- Idea submission text and demo script: [docs/submission.md](docs/submission.md)

## 8. Team contributions
- A: CV pipeline and PET engine
- B: Streamlit app and integration
- C: Filming, ground truth, validation
- D: Documentation, deck, video, submission
