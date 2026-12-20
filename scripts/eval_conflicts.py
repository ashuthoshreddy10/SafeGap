"""Conflict detection precision / recall vs hand annotation.

Annotation file (data/annotations/<clip>.csv), one row per real near-miss you saw:
  t_s, type, pet_manual_s
type: ped_vehicle or tw_vehicle. pet_manual_s optional (count frames: PET = frames / fps).
Annotate only inside [--start, --end] of the video, and only events inside the conflict zone.

python scripts/eval_conflicts.py --out data/sites/siteA/s1/out \
    --ann data/annotations/siteA_s1.csv --start 0 --end 600 --severities critical serious
"""
import argparse
from pathlib import Path

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--ann", required=True)
ap.add_argument("--start", type=float, default=0)
ap.add_argument("--end", type=float, required=True)
ap.add_argument("--tol", type=float, default=1.5)
ap.add_argument("--severities", nargs="+", default=["critical", "serious"])
a = ap.parse_args()

ev = pd.read_csv(Path(a.out) / "events.csv")
ev = ev[(ev.t_event >= a.start) & (ev.t_event <= a.end) & ev.severity.isin(a.severities)].copy()
ann = pd.read_csv(a.ann)
ann = ann[(ann.t_s >= a.start) & (ann.t_s <= a.end)].reset_index(drop=True)

used = set(); matches = []
for i, g in ann.iterrows():
    cand = ev[~ev.event_id.isin(used)].assign(dt=lambda d: (d.t_event - g.t_s).abs()).sort_values("dt")
    if len(cand) and cand.dt.iloc[0] <= a.tol:
        e = cand.iloc[0]; used.add(e.event_id)
        matches.append({"ann_idx": i, "event_id": e.event_id, "pet_auto": e.pet_s,
                        "pet_manual": g.get("pet_manual_s")})
tp = len(matches); fp = len(ev) - tp; fn = len(ann) - tp
prec = tp / (tp + fp) if tp + fp else float("nan")
rec = tp / (tp + fn) if tp + fn else float("nan")
f1 = 2 * prec * rec / (prec + rec) if prec == prec and rec == rec and prec + rec else float("nan")
m = pd.DataFrame(matches)
m.to_csv(Path(a.out) / "eval_conflicts_matches.csv", index=False)
print(f"Window {a.start:.0f}-{a.end:.0f} s, severities {a.severities}")
print(f"Annotated {len(ann)}, detected {len(ev)}, TP {tp}, FP {fp}, FN {fn}")
print(f"Precision {prec:.2f}  Recall {rec:.2f}  F1 {f1:.2f}  False-negative rate {fn / max(1, len(ann)):.2f}")
if len(m) and m.pet_manual.notna().any():
    mm = m.dropna(subset=["pet_manual"])
    print(f"PET MAE {(mm.pet_auto - mm.pet_manual).abs().mean():.2f} s over {len(mm)} events")
