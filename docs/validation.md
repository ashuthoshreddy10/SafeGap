# Validation against human-labelled tracks (VisDrone2019-MOT)

The plan named TRAF (Chandra et al., CVPR 2019) as ground truth, but its Google Drive folder is access-restricted. We used **VisDrone2019-MOT val** instead (Zhu et al., TPAMI 2021). It contains drone video of Chinese urban traffic with every pedestrian, bicycle, motorbike, tricycle, car, van, truck and bus boxed and given a track ID by hand, frame by frame.

We used the copy at `huggingface.co/datasets/vanthanh/VisDrone2019-MOT` (`VisDrone2019-MOT-val.zip`, 1.6 GB); the official download links are on [github.com/VisDrone/VisDrone-Dataset](https://github.com/VisDrone/VisDrone-Dataset). The VisDrone README states no licence and asks for citation, so we treat the data as research-use only. Its videos, labels and derived outputs are not committed; `.gitignore` keeps only each site's `site.json`.

## Clips

The val split has 7 sequences. Four don't fit a fixed-camera audit: a basketball court, a night flight with large camera motion, a straight highway with almost no crossings, and a moving street flight. We kept three that cover different viewpoints:

| Site | Sequence | View | Length | Labelled tracks used |
| --- | --- | --- | --- | --- |
| `vd137_junction` | uav0000137_00458_v | oblique (~41° down, ~16 m up), dense junction with cyclists and pedestrians | 7.8 s | 37 car, 54 two-wheeler, 27 pedestrian |
| `vd339_crosswalk_dusk` | uav0000339_00001_v | shallow (~14° down), long arterial with zebra crossing, low sun | 9.2 s | 20 car, 1 heavy, 6 auto, 9 two-wheeler, 17 pedestrian |
| `vd305_intersection` | uav0000305_00000_v | straight down (nadir) over a signalised intersection | 6.1 s | 38 car, 4 heavy, 2 auto, 12 two-wheeler, 5 pedestrian |

## Preparation

`scripts/visdrone_to_safegap.py` turns a sequence into a SafeGap session plus `gt.csv` (frame, id, foot x, foot y, type):

- The drone drifts slowly, so each frame is registered to frame 0 (ORB features, RANSAC homography) and warped. The labels are moved by the same homography, so the result behaves like a fixed camera.
- The frame rate is assumed to be 30 fps, because VisDrone ships frames, not video. Labels and SafeGap share that clock, so speed errors are unaffected, but absolute km/h scale with the true frame rate.
- Categories map to SafeGap groups as follows:
  - pedestrian → pedestrian
  - bicycle and motor → two_wheeler
  - car and van → car
  - truck and bus → heavy
  - tricycle and awning-tricycle → auto
- Category 2 "people" (sitting or riding humans) is left out: a rider is one road user, the two-wheeler.
- Label alignment was checked with `scripts/overlay_gt.py` on the first and last frame of each clip.

Calibration is approximate; no tape measurements exist for these scenes. Each `site.json` has a `calibration_note`:

- **Nadir clip:** treated as a uniform scale, 21.5 px/m, from the median car length.
- **Oblique clips:**
  - Built from a pinhole model: a level horizon taken from the road's vanishing point, a scale taken from zebra-stripe spacing (~1 m period), and an assumed focal length of 1060 px.
  - Check: car lengths in 137 come out at 3.9–4.3 m, and car width in 339 at 1.85 m.

No threshold was tuned on these clips. The v2 changes (15 km/h closing-speed floor, track joining) were designed on the Cuttack sample before these clips were run, and the floor was not changed afterwards; the 10 and 20 km/h rows below are reported for transparency, not used to choose.

## Results (SafeGap v2, re-run 20 December 2026)

Produced by `scripts/eval_vs_gt.py` (40 px detection match; near-misses = critical + serious, matched within 1.5 s and 3 m). The labelled reference tracks go through the same PET and closing-speed grading as SafeGap, so both sides count the same thing. Raw output: each session's `out/eval_vs_gt.json`. Run on Python 3.13, ultralytics 8.4.250, torch 2.16 (CPU), opencv-python 5.1, UVH-26 YOLOv11-S + YOLO11-S.

| Metric | vd137 junction | vd339 dusk arterial | vd305 nadir |
| --- | --- | --- | --- |
| Detection recall / precision | 0.58 / 0.77 | 0.39 / 0.86 | 0.00 / 0.05 |
| ID switches per 100 labelled tracks: tracker / after joining fragments | 384 / 375 | 208 / 194 | – |
| Speed MAE / bias, same vehicle (km/h) | 1.2 / −0.8 (16 of 17 vehicles) | 4.5 / −4.3 (9 of 13) | – (no labelled pass) |
| Near-misses ≥ 15 km/h: labelled / SafeGap / matched | 41 / 25 / 18 | 3 / 0 / 0 | 5 / 0 / 0 |
| Near-miss precision / recall | 0.72 / 0.44 | – / 0.00 | – / 0.00 |
| SafeGap near-misses that match a labelled close call of any speed | **22 of 25 (0.88)** | – | – |
| PET MAE on matched events (s) | 0.67 | – | – |

**Reading the two precision figures.** 0.72 asks for agreement on both the gap and the 15 km/h line. At this junction the median labelled close call is at 16 km/h, right on the line, so a pair measured at 14 km/h on one side and 16 km/h on the other counts as a miss. 0.88 asks whether what SafeGap counts is a real close call at all: 22 of its 25 are.

**What each v2 change did** (vd137, same cached detections):

| Setting | Labelled | SafeGap | Matched | Precision | Recall |
| --- | --- | --- | --- | --- | --- |
| v1: time gap only, no joining | 64 | 37 | 31 | 0.84 | 0.48 |
| Joining fragments only | 64 | 42 | 34 | 0.81 | 0.53 |
| Speed floor 10 km/h + joining | 57 | 37 | 28 | 0.76 | 0.49 |
| **Speed floor 15 km/h + joining (default)** | 41 | 25 | 18 | 0.72 | 0.44 |
| Speed floor 20 km/h + joining | 29 | 17 | 12 | 0.71 | 0.41 |

Joining fragments finds 3 more labelled near-misses. The speed floor removes slow interactions from both sides; it does not make SafeGap's counted events less real (0.88 above).

**Scale check** (`scripts/scale_sensitivity.py`, world points ×0.9 / ×1.0 / ×1.1):
- p85 speed, vd137: 18.3 / 20.4 / 22.3 km/h, so speeds move ±10%.
- Counted near-misses (all bands), vd137: 32 / 36 / 41. Closing speed scales with the metre scale, so events near the floor cross it: about ±12% per ±10% scale. **Ranking different sites therefore needs tape-measured calibration.** A before/after comparison at one site shares one calibration, so the error cancels.

**Reproducing the published v1 numbers.** Re-running v1 settings (`--min-rel-kmh 0 --no-stitch`) with today's libraries gives near-miss precision / recall 0.84 / 0.48 on vd137 (published earlier: 0.66 / 0.34), detection 0.58 / 0.77 (0.58 / 0.81), speed MAE 1.1 km/h (0.9). The labelled reference itself changed (64 events against 68 earlier; vd339 3 against 6), so the frame stabilisation in `visdrone_to_safegap.py` (ORB + RANSAC) does not give identical results across OpenCV versions, and the detector and tracker versions differ too. The earlier rider filter also deleted some people (fixed). The direction of every finding holds; exact figures depend on library versions, which are recorded above.

## What this shows

- **Speed:** once a vehicle is tracked, its speed matches the labelled track (MAE 1.2 km/h at the junction). Error grows with distance: 4.5 km/h on the shallow dusk view, where a pixel covers more road far away.
- **Detection is the weak link.** Small, distant or crowded road users are missed (recall 0.39–0.58), and tracks break in dense crowds (2–4 ID switches per labelled track; joining fragments removes only 2–7% of them). Near-miss counts are therefore **lower bounds**.
- **What SafeGap counts is real:** 88% of its counted near-misses at the junction match a labelled close call.
- **Viewpoint:**
  - UVH-26 was trained on elevated, oblique CCTV views; a straight-down drone view is outside what it has learned to see (recall under 1%). Use an oblique camera.
  - On the dusk clip, all 3 labelled conflicts were missed: most pedestrians there are small figures far away in the glare.
- **What this doesn't test:**
  - The clips are 6–9 s long, so event counts are small and per-hour rates would be meaningless; we report none.
  - Labels and SafeGap share one approximate calibration, so this checks detection, tracking and the PET logic, not metre scale.
  - The scenes are Chinese urban traffic seen from drones, not Indian highways seen from an overbridge. **No night, rain or rural-highway footage has been tested.** That is the first job of the pilot (README section 2).

## Reproduce

Download and unzip the validation split (1.6 GB), then convert, run and score each clip:
```
python -c "from huggingface_hub import hf_hub_download; hf_hub_download('vanthanh/VisDrone2019-MOT', 'VisDrone2019-MOT-val.zip', repo_type='dataset', local_dir='.')"
unzip VisDrone2019-MOT-val.zip            # <val> below = VisDrone2019-MOT-val
python scripts/visdrone_to_safegap.py --seq <val>/sequences/uav0000137_00458_v --ann <val>/annotations/uav0000137_00458_v.txt --site vd137_junction
python -m safegap.pipeline --video data/sites/vd137_junction/s1/video.mp4 --site data/sites/vd137_junction/site.json --out data/sites/vd137_junction/s1/out
python scripts/eval_vs_gt.py --out data/sites/vd137_junction/s1/out --site data/sites/vd137_junction/site.json --gt data/sites/vd137_junction/gt.csv --header --gt-point foot --fps 30
```
Add `--min-rel-kmh 0 --no-stitch` to both the pipeline and `eval_vs_gt.py` for v1 settings. Repeat for `339_00001` → `vd339_crosswalk_dusk` and `305_00000` → `vd305_intersection`. The `site.json` files are committed.
