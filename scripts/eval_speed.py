"""Speed accuracy vs GPS ground truth.

GPS file (data/gps/speed_runs.csv), one row per pass of your test vehicle:
  pass_id, t_video_enter_s, gps_speed_kmh
t_video_enter_s = video time (seconds) when the test vehicle enters the speed trap;
read it off the video player. gps_speed_kmh = steady speed the GPS logger showed.

python scripts/eval_speed.py --out data/sites/siteA/s1/out --gps data/gps/speed_runs.csv
"""
import argparse
from pathlib import Path

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--gps", required=True)
ap.add_argument("--tol", type=float, default=1.5, help="seconds allowed between annotated and detected entry")
a = ap.parse_args()

pv = pd.read_csv(Path(a.out) / "speeds_per_vehicle.csv")
gps = pd.read_csv(a.gps)
rows = []
for _, g in gps.iterrows():
    cand = pv.assign(dt=(pv.t_enter - g.t_video_enter_s).abs()).sort_values("dt")
    if cand.empty or cand.dt.iloc[0] > a.tol:
        rows.append({**g.to_dict(), "matched": False})
        continue
    m = cand.iloc[0]
    rows.append({**g.to_dict(), "matched": True, "track_id": m.track_id,
                 "safegap_kmh": m.speed_kmh, "error_kmh": m.speed_kmh - g.gps_speed_kmh})
res = pd.DataFrame(rows)
res.to_csv(Path(a.out) / "eval_speed.csv", index=False)
ok = res[res.matched]
print(res.to_string(index=False))
if len(ok):
    print(f"\nMatched {len(ok)}/{len(res)} passes")
    print(f"Speed MAE: {ok.error_kmh.abs().mean():.2f} km/h   bias: {ok.error_kmh.mean():+.2f} km/h   "
          f"max abs error: {ok.error_kmh.abs().max():.2f} km/h")
