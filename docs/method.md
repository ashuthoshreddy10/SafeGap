# SafeGap method

## Pipeline
1. Detect vehicles with UVH-26 YOLOv11 (13 Indian vehicle types plus "Others") and pedestrians with COCO YOLO11 (`person`), sampled at 10 fps.
2. Track each model's detections with ByteTrack; pedestrian IDs are offset by 1,000,000.
   A person track is dropped when most of its boxes lie largely (>= 40% of the person box) inside a two-wheeler box: that is the rider, already counted as the two-wheeler.
3. Ground contact point = bottom centre of each box; projected to metres with a homography fitted to 4+ taped ground points (RANSAC when more than 4).
   Points that project outside the calibrated area (calibration-point bounding box padded by its own extent on each side) are dropped; near the horizon the homography produces absurd coordinates.
4. Join track fragments. The tracker loses a road user who is hidden behind a bus for a moment and gives them a new ID when they reappear. Fragment B is joined to fragment A when both are the same type, B starts within 1 s of A's end, and B's first position is within 1.5 m of where A was heading (A's last position + A's end velocity × the gap). Joins are one-to-one, closest first, and chain. The tracker's own ID is kept as `orig_track_id`. `--no-stitch` turns this off.
5. Smooth each track (Savitzky-Golay, window up to 9 samples, order 2); speed and heading from the smoothed positions.
6. Speed: path length inside the speed-trap polygon / time inside (minimum 0.5 s). A vehicle must also move at least 3 m (net) inside the trap; parked or fully queued vehicles are not "passes".
7. PET: trajectories are densified so no step exceeds 0.25 m, binned into 0.5 m ground cells inside the conflict zone. For each pair of road users sharing a cell, PET = entry time of the second - exit time of the first. The minimum PET per pair is kept. Only pedestrian-vehicle and two-wheeler-vs-larger-vehicle pairs with crossing angle >= 30 degrees are reported, and the faster of the two must move at >= 5 km/h in the shared cell (two near-stationary users in a queue have noise-driven headings, not a conflict).
8. **Severity uses time and speed.** A close call counts as a conflict only if the two road users were closing at >= 15 km/h in the shared cell. Closing speed is the relative speed |v1 − v2| from each user's speed and heading: about the vehicle's speed for a pedestrian, and the speed an impact would have had. Slower close calls are written to `events.csv` as `low_speed` for transparency but never counted, clipped or queued for review.
   - Why: grading by time alone fills a congested town junction, where vehicles and two-wheelers nudge past each other at walking pace, with "critical" events, so it would outrank a fast highway crossing where fewer but deadlier conflicts happen. On the bundled Cuttack sample, 4 of the 5 events v1 flagged (3 critical, 1 serious) had both road users below 10 km/h. Injury severity rises steeply with impact speed, and deaths in this theme happen at speed.
   - Basis: the Swedish Traffic Conflict Technique grades a conflict by both its time margin and the conflicting speed (Hydén 1987). SafeGap applies the simplest form of that idea, a speed floor, so every count remains easy to explain.
   - The 15 km/h floor is a design choice, not a calibrated injury threshold. It is set on the Process page or with `--min-rel-kmh`; `0` reproduces v1. docs/validation.md reports results at both settings.
   - Within a pair, the smallest PET among cells above the floor is kept.
9. PET bands: critical < 1.0 s, serious < 2.0 s, potential <= 3.0 s.
   - The 2.0 s boundary follows Marisamynathan & Vedagiri (2020, Transport 35(1), Section 3), who set it from the 15th percentile of pedestrian PET at Mumbai signalized crosswalks: PET <= 2 s = "highly dangerous interaction", 2 < PET <= 5.5 s = "interaction", PET > 5.5 s = no interaction.
   - SafeGap splits their "highly dangerous" class at 1.0 s (critical vs serious) so the worst events are ranked first in review.
   - The "potential" band stops at 3.0 s rather than their 5.5 s to keep the review queue short; set it to 5.5 s on the Process page to reproduce their "interaction" class.
   - Their thresholds come from signalized urban crosswalks; unsignalized highway crossings may differ, so treat the bands as a ranking, not an absolute risk scale.
10. Every counted event gets a 4-second clip, ordered most dangerous first (severity band, then closing speed, then the smaller gap); a reviewer confirms or rejects it. Pedestrians are blurred whole and two-wheeler boxes over their top 55% (the rider's head); see docs/privacy.md.
11. **Exposure.** Movements through the conflict zone are counted per road-user type: a track that moves at least 2 m (net) inside the zone. A pedestrian waiting at the kerb or a parked car is not a movement. Each event is charged to the road user it endangers most (a pedestrian if one is involved, otherwise the two-wheeler), giving conflicts per 1,000 pedestrian crossings and per 1,000 two-wheeler passes.
    - Why: per-hour rates rise with traffic. Between the two halves of the Cuttack sample, cars moving through the zone rose from 0 to 20; a "fix" that only drove pedestrians away would also look like a success per hour.
    - Limits: track fragments the stitcher cannot join still inflate the counts; people crossing in a dense group may be one track.
12. Before/after: Poisson rate ratio with a log-normal 95% interval (0.5 added to zero counts), per 1,000 at-risk movements by default or per hour.

## Known limitations
- Same-direction conflicts (rear-end, sideswipe), a major cause of two-wheeler deaths on highways, are not measured: pairs within 30 degrees of each other need time-to-collision, which is on the roadmap.
- PET is measured between box ground points (vehicle centre-bottom), not bumpers. For a 4 m car at 36 km/h this shifts PET by roughly 0.2 s. Report this; a footprint-polygon version is future work.
- Homography assumes a flat road; error grows outside the calibrated area.
- Occlusion by buses and trucks breaks tracks; film from >= 6 m height.
- Night and rain degrade detection and have not been tested; report those conditions separately.
- UVH-26 training frames are daytime Bengaluru CCTV; highway and rural scenes are out of distribution.
- Straight-down (nadir) drone views are out of distribution too: on VisDrone clip uav0000305 SafeGap found under 1% of the labelled road users (docs/validation.md). Use an oblique, elevated camera.
- Small, distant road users are missed: recall was 58% (busy junction, 16 m up) and 39% (long dusk arterial), with 2-4 ID switches per labelled track in dense crowds; joining fragments removes only 2-7% of them. Near-miss counts are therefore lower bounds, and dense-crowd counts should be reviewed by hand.
- Counted near-misses depend on calibration through the speed floor: a ±10% scale error moved them about ±12% at the VisDrone junction. Tape-measure calibration points before comparing sites; a before/after pair at one site shares its calibration.

## References
- Hydén, C. (1987). The development of a method for traffic safety evaluation: the Swedish Traffic Conflicts Technique. Bulletin 70, Lund Institute of Technology.
- Shah, H., Vedagiri, P. (2018). Proactive pedestrian safety evaluation at unsignalized intersections in India using surrogate safety measures. TRB 97th Annual Meeting.
- Marisamynathan, S., Vedagiri, P. (2020). Pedestrian safety evaluation of signalized intersections using surrogate safety measures. Transport 35(1). doi:10.3846/transport.2020.12157
- Sharma, A. et al. (2025). The Urban Vision Hackathon Dataset and Models (UVH-26). arXiv:2511.02563
- MoRTH (2026). Road Accidents in India 2024.
