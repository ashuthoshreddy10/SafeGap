"""Calibration-scale sensitivity: scale every world point by 0.9 and 1.1, re-run from
cached detections, and report how speeds and PET move.

python scripts/scale_sensitivity.py --video data/sites/traf_01/s1/video.mp4 \
    --site data/sites/traf_01/site.json --out data/sites/traf_01/s1/out
Writes <out>/scale_sensitivity.json. Needs detections.csv in --out (run the pipeline first).
"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1]))

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

from safegap import calibrate, ssm
from safegap.pipeline import run

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--site", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--scales", nargs="+", type=float, default=[0.9, 1.0, 1.1])
a = ap.parse_args()

out = Path(a.out)
assert (out / "detections.csv").exists(), "run the pipeline first so detections are cached"
site = calibrate.load_site(a.site)
res = {}
for k in a.scales:
    tmp = out.parent / f"_scale_{k}"
    tmp.mkdir(exist_ok=True)
    for f in ("detections.csv", "video_meta.json", "frame.jpg"):
        if (out / f).exists():
            shutil.copy(out / f, tmp / f)
    s = dict(site, world_points=[[x * k, y * k] for x, y in site["world_points"]])
    calibrate.save_site(s, tmp / "site.json")
    run(a.video, tmp / "site.json", tmp, max_clips=0)
    sp = pd.read_csv(tmp / "speed_summary.csv")
    ev = pd.read_csv(tmp / "events.csv")
    ev = ev[ev.severity.isin(ssm.SEVERITIES)]  # counted conflicts; low-speed interactions are not events
    allrow = sp[sp.group == "all"].iloc[0]
    res[str(k)] = {"p50_kmh": allrow.p50, "p85_kmh": allrow.p85, "n_vehicles": int(allrow.n),
                   "events": len(ev), "median_pet_s": float(ev.pet_s.median()) if len(ev) else None}
    shutil.rmtree(tmp)
(out / "scale_sensitivity.json").write_text(json.dumps(res, indent=2, default=float))
print(json.dumps(res, indent=2, default=float))
