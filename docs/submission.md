# Submission text and demo video script

Every number here comes from `docs/validation.md` (VisDrone `eval_vs_gt.json` files), the bundled sample's `summary.json`, or the README. Before pasting, check the MoRTH figures against the report itself and the ₹ prices against current listings.

## Idea form: the 8 elements

**1. Theme.** Protecting Two-Wheeler Riders and Pedestrians, with speed measurement that also serves Safer Speeds on Rural Roads and Highways.

**2. Problem.** In 2024, two-wheeler occupants were 46.2% and pedestrians 20.6% of India's road deaths (MoRTH, *Road Accidents in India 2024*). A stretch becomes an official blackspot only after 5 fatal or grievous crashes, or 10 deaths, within 3 years, and whether a fix worked is judged after a further 3 years. Danger is measured in deaths, years after the fact, and road agencies have no cheap way to measure it at a crossing before then.

**3. Road users and place.** Pedestrians and two-wheeler riders crossing or merging into faster cars, buses and trucks, at unsignalised crossings where highways and arterial roads pass through towns and villages: bus stops, markets, school gates and junctions.

**4. Solution.** SafeGap turns one hour of roadside phone video into a site safety card, offline on one laptop:

- Vehicles (UVH-26, trained on Indian traffic) and people (YOLO11) are detected, tracked and mapped to metres on the ground with a 4–6 point tape-measured calibration.
- Near-misses are timed by post-encroachment time (PET: the gap between one road user leaving a spot and the next one reaching it) and counted only when the two were closing at an injuring speed (15 km/h or more). Slow nudging in queues is recorded but never counted.
- Rates are given per 1,000 pedestrian crossings and per 1,000 two-wheeler passes, so a busier day does not look more dangerous, as well as per hour.
- Vehicle speeds through a speed trap are compared with the posted limit (85th percentile, share over the limit).
- Every counted near-miss becomes a 4-second clip, people blurred, most dangerous first, for an engineer to confirm or reject.
- Filming again after a fix gives a before/after rate ratio with a 95% interval.

**5. Novelty.** It measures danger at a crossing before anyone dies there, from footage anyone can shoot:

- **Speed-aware near-misses for mixed Indian traffic:** a close call counts only if the two road users were closing at an injuring speed (after the Swedish Traffic Conflict Technique, Hydén 1987). Time-gap-only tools flood congested Indian junctions with "critical" events from vehicles edging past each other; on our Cuttack sample, 4 of 5 such flags were this, and SafeGap sets them aside.
- **Exposure-normalised:** conflicts per 1,000 crossings of the people at risk, so sites and before/after visits compare fairly.
- **Indian classes:** a detector trained on Indian traffic (three-wheelers, two-wheelers, tempo-travellers, mini-buses, LCVs).
- **Every count is checkable:** a blurred clip backs each event, and the site card can count only events a person confirmed.

**6. Impact.** A District Road Safety Committee's engineer can:

- rank candidate crossings by critical near-misses per 1,000 crossings;
- pick a fix (zebra and refuge island, speed table, signal timing, lighting);
- film again 4–8 weeks later and see whether near-misses fell, instead of waiting three years for crash records.

Near-misses are leading indicators; SafeGap does not yet show that its rates predict crashes. The pilot below tests that against iRAD crash history.

**7. Evidence.** Validated against hand-labelled tracks on three VisDrone2019-MOT drone clips. No threshold was tuned on these clips.

- **Speed:** once a vehicle is tracked, its speed is within 1.2 km/h of the labelled track at a busy junction (16 of 17 vehicles), and 4.5 km/h on a shallow view at dusk.
- **Near-misses:** 88% of the close calls SafeGap reports (22 of 25) match a labelled one. Restricted to critical and serious events at 15 km/h or more, precision is 0.72 and recall 0.44, so **counts are lower bounds**.
- **Where it fails:** at dusk detection recall falls to 0.39 and the clip's 3 near-misses were missed; a straight-down drone view finds almost nothing. Night, rain and rural highways are not tested yet.
- **Calibration:** a ±10% scale error moves speeds ±10% and counts about ±12%, so comparing sites needs tape-measured calibration.
- **Code:** 22 automated tests pass (`pytest -q`); every result above is reproduced by `scripts/eval_vs_gt.py`.

**8. Feasibility.**

- **Who deploys it:** the technical member of a District Road Safety Committee (PWD, NHAI or state highway division, traffic police engineering cell). No computer-vision expertise is needed.
- **Cost:** about ₹3,500 per kit with an existing phone and office laptop (tripod, power bank, 30 m tape); about ₹95,000 fully new with a 4 GB GPU laptop. Software and models are open source. Running cost is staff time: about 2.5 hours on site per crossing plus review at 20–30 seconds per counted event.
- **Speed:** processing takes 1.6× the video length on a 4 GB laptop GPU, 3–4× on a 4-core CPU, and runs unattended overnight.
- **Pilot (proposed, no partner yet):** 5 crossings on a highway through villages with one district; film 1 hour at peak and 30 minutes at dusk; tape calibration and GPS speed runs; site cards in a week; fix the worst site and re-film after 4–8 weeks. Success means reviewers confirm the counted conflicts, the site ranking agrees with iRAD crash history, and the fix shows a measurable drop.
- **Scale:** one engineer can film about 2 sites a day, and a district can audit 20 crossings in two to three weeks. Outputs are small CSV and JSON files that a state department can rank across districts on one per-1,000-crossings scale.
- **Privacy:** people are blurred in clips; raw video stays on the laptop. Plates are not blurred yet (see `docs/privacy.md`).
- **Licences:** UVH-26 is Apache-2.0; YOLO11 is AGPL-3.0, so a government deployment must keep the code open or license it.

## Demo video script (≤ 2:00)

Record at 1080p from the running app (`streamlit run app.py`). Everything shown uses the bundled Cuttack sample, so it runs straight from the repo. These deep links open each screen directly:

- Calibrate: `http://localhost:8501/calibrate?site=sample_cuttack&session=part2_second_half`
- Review: `http://localhost:8501/review?site=sample_cuttack&session=part2_second_half`
- Site card: `http://localhost:8501/site-card?site=sample_cuttack&session=part2_second_half`

(Older links of the form `/?step=5&site=…&session=…` still work and open the same step.)

| Time | On screen | Voice-over |
| --- | --- | --- |
| 0:00–0:12 | Cuttack sample video playing (credit on screen: "Video: Psubhashish, Wikimedia Commons, CC BY-SA 3.0") | "Two of every three people killed on India's roads are riders or pedestrians. A crossing becomes a blackspot only after people die there, and a fix is judged three years later." |
| 0:12–0:24 | App landing page (`http://localhost:8501/`): headline, then the hero loop of the same junction with SafeGap's tracks, ending on the "NEAR-MISS, CRITICAL" card | "SafeGap measures the danger first. It tracks every road user; here a two-wheeler passes a third of a second before a pedestrian reaches the same spot, closing at 22 kilometres an hour: a critical near-miss." |
| 0:24–0:40 | Calibrate page: click points, then the conflict zone and speed trap | "We click a few ground points with tape-measured distances, so pixels become metres, then outline the crossing and a speed trap." |
| 0:40–0:50 | Process page: closing-speed floor at 15 km/h, press Run, progress bar | "SafeGap detects and tracks every vehicle and person, offline. Close calls below 15 kilometres an hour are logged but not counted." |
| 0:50–1:08 | Review page: play the critical clip at 26.7 s (two-wheeler, then pedestrian, PET 0.32 s, 22 km/h), press Confirm | "Each near-miss is a blurred clip, most dangerous first. Here a pedestrian steps out a third of a second after a motorbike passed at 22 kilometres an hour. The engineer confirms it." |
| 1:08–1:22 | Site card: per-1,000 plates, event map, speed histogram; point at the short-video warning | "The site card gives near-misses per 1,000 crossings and per hour, speeds against the limit, and where conflicts happen. This clip is one minute; a real audit films an hour." |
| 1:22–1:34 | Compare page, basis "per 1,000 movements" | "Film again after a fix, and SafeGap tells you whether the risk per crossing fell, with a 95% interval." |
| 1:34–1:52 | Deck validation slide, then the failures slide | "Against hand-labelled tracks: speeds within 1.2 km/h, and 88% of what it flags is a real close call. It finds under half of them, so counts are lower bounds, and dusk is weak. Night, rain and rural highways come next." |
| 1:52–2:00 | Title card with repo link | "SafeGap. Measure the danger before the deaths." |

Before recording the Review and Compare shots, note that the bundled `review.csv` files are empty: with "Confirmed events only" switched on, the site card and comparison count nothing until you review. The two sample halves stand in for "before" and "after" only to show the comparison; say so on screen if the Compare shot is used.
