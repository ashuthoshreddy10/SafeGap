"""Validate SafeGap against human-annotated trajectories (e.g. the TRAF dataset).

Replaces GPS runs and hand-counting: the same calibration is applied to both the
annotated tracks (reference) and SafeGap's tracks, then we compare
  1. detection: per-frame recall / precision of road-user positions
  2. tracking: ID switches per 100 reference tracks
  3. speed: per-vehicle speed through the trap, SafeGap vs reference
  4. near-misses: PET events from SafeGap vs PET events computed on reference tracks

It does NOT test the metre scale (both sides share one calibration); say so in results.

Annotation file: any delimited text with one row per (frame, agent). Tell the script
which columns hold what. TRAF example (check the real header first!):
  python scripts/eval_vs_gt.py --out data/sites/traf_01/s1/out \
      --site data/sites/traf_01/site.json --gt path/to/annotation.txt \
      --cols frame,id,x,y,type --delim "," --fps 30 --gt-point center
If types are numeric codes, pass --type-map '{"1":"car","2":"bus","3":"truck","4":"rickshaw","5":"pedestrian","6":"scooter","7":"motorcycle"}'
(the codes above are placeholders: read the dataset's README for the real ones).
"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1]))

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from safegap import calibrate, kinematics, ssm
from safegap.classes import to_group

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True, help="SafeGap session out/ folder")
ap.add_argument("--site", required=True)
ap.add_argument("--gt", required=True)
ap.add_argument("--cols", default="frame,id,x,y,type",
                help="names for the annotation columns, in file order; must include frame,id,x,y,type")
ap.add_argument("--delim", default=",")
ap.add_argument("--header", action="store_true", help="file has a header row to skip")
ap.add_argument("--fps", type=float, default=30.0, help="video fps, to turn frames into seconds")
ap.add_argument("--gt-point", choices=["foot", "center"], default="center",
                help="what the annotated x,y mean; 'center' shifts it down by --center-offset px")
ap.add_argument("--center-offset", type=float, default=0.0,
                help="pixels to add to y for centre-annotated agents (half a typical box height)")
ap.add_argument("--type-map", default=None, help="JSON mapping raw type codes to names")
ap.add_argument("--match-px", type=float, default=40.0, help="max pixel distance to call a detection a match")
ap.add_argument("--tol", type=float, default=1.5, help="seconds tolerance when matching near-miss events")
ap.add_argument("--dist-m", type=float, default=3.0, help="metres tolerance when matching near-miss events")
ap.add_argument("--severities", nargs="+", default=["critical", "serious"])
ap.add_argument("--min-rel-kmh", type=float, default=ssm.DEFAULT_MIN_REL_KMH,
                help="grade the reference with the same speed threshold the SafeGap run used (0 = v1)")
ap.add_argument("--no-stitch", action="store_true", help="the SafeGap run used --no-stitch")
ap.add_argument("--t-min", type=float, default=None, help="evaluate only from this video time (s), e.g. the second half")
ap.add_argument("--t-max", type=float, default=None, help="evaluate only up to this video time (s)")
ap.add_argument("--json-name", default="eval_vs_gt.json")
a = ap.parse_args()

out = Path(a.out)
site = calibrate.load_site(a.site)
H, rmse, _ = calibrate.site_homography(site)
zone = calibrate.polygon_world(site, "conflict_zone", H)
trap = calibrate.polygon_world(site, "speed_trap", H)

# ---------------------------------------------------------------- load reference
cols = a.cols.split(",")
gt = pd.read_csv(a.gt, sep=a.delim, header=0 if a.header else None, engine="python")
gt = gt.iloc[:, :len(cols)]
gt.columns = cols
tmap = json.loads(a.type_map) if a.type_map else {}
gt["raw_class"] = gt["type"].astype(str).map(lambda v: tmap.get(v, v))
gt["group"] = gt["raw_class"].map(to_group)
gt["t"] = gt["frame"] / a.fps
gt["track_id"] = gt["id"].astype(int)
gt["foot_x"] = gt["x"].astype(float)
gt["foot_y"] = gt["y"].astype(float) + (a.center_offset if a.gt_point == "center" else 0.0)

det = pd.read_csv(out / "detections.csv")
pred_traj = pd.read_csv(out / "trajectories.csv")
# the reference is not stitched: its IDs are human-made and already continuous
gt_traj = kinematics.build_trajectories(gt[["frame", "t", "track_id", "group", "foot_x", "foot_y"]], H,
                                         bounds=calibrate.world_bounds(site), stitch=False)
# SafeGap's stitched IDs: tracker ID -> trajectory ID (identity for runs made before stitching)
stitched = (pred_traj.drop_duplicates("orig_track_id").set_index("orig_track_id")["track_id"].to_dict()
            if "orig_track_id" in pred_traj else {})

# only compare frames both sides cover
t0, t1 = max(gt["t"].min(), det["t"].min()), min(gt["t"].max(), det["t"].max())
if a.t_min is not None:
    t0 = max(t0, a.t_min)
if a.t_max is not None:
    t1 = min(t1, a.t_max)
report = {"window_s": [float(t0), float(t1)], "calibration_rmse_m": rmse,
          "settings": {"min_rel_kmh": a.min_rel_kmh, "stitching": not a.no_stitch}}

# ---------------------------------------------------------------- 1+2 detection and ID switches
from scipy.optimize import linear_sum_assignment

det_frames = sorted(det.loc[(det.t >= t0) & (det.t <= t1), "frame"].unique())
gt_by_frame = {f: g for f, g in gt.groupby("frame")}
tp = fp = fn = 0
last_match: dict[int, int] = {}
last_match_st: dict[int, int] = {}
pair_counts: dict[tuple[int, int], int] = {}
id_switches = id_switches_st = 0
for f in det_frames:
    g = gt_by_frame.get(f)
    p = det[det.frame == f]
    if g is None:
        fp += len(p); continue
    if p.empty:
        fn += len(g); continue
    D = np.hypot(g.foot_x.values[:, None] - p.foot_x.values[None, :],
                 g.foot_y.values[:, None] - p.foot_y.values[None, :])
    r, c = linear_sum_assignment(D)
    ok = D[r, c] <= a.match_px
    m = int(ok.sum()); tp += m; fn += len(g) - m; fp += len(p) - m
    for gi, pi in zip(r[ok], c[ok]):
        gid, pid = int(g.track_id.values[gi]), int(p.track_id.values[pi])
        if gid in last_match and last_match[gid] != pid:
            id_switches += 1
        last_match[gid] = pid
        sid = stitched.get(pid, pid)
        if gid in last_match_st and last_match_st[gid] != sid:
            id_switches_st += 1
        last_match_st[gid] = sid
        pair_counts[(gid, sid)] = pair_counts.get((gid, sid), 0) + 1
n_gt_tracks = gt.loc[(gt.t >= t0) & (gt.t <= t1), "track_id"].nunique()
report["detection"] = {
    "frames": len(det_frames), "tp": tp, "fp": fp, "fn": fn,
    "recall": tp / max(1, tp + fn), "precision": tp / max(1, tp + fp),
    "id_switches_per_100_tracks": 100 * id_switches / max(1, n_gt_tracks),
    "id_switches_per_100_tracks_after_stitching": 100 * id_switches_st / max(1, n_gt_tracks),
}

# ---------------------------------------------------------------- 3 speeds
gt_speed, _ = ssm.speed_stats(gt_traj, trap, site.get("posted_limit_kmh"))
gt_speed = gt_speed[gt_speed.t_enter.between(t0, t1)]
pr_speed = pd.read_csv(out / "speeds_per_vehicle.csv").set_index("track_id")
# same vehicle = the SafeGap track this reference track was matched to most often above
best_pid: dict[int, tuple[int, int]] = {}
for (gid, pid), n in pair_counts.items():
    if n > best_pid.get(gid, (None, 0))[1]:
        best_pid[gid] = (pid, n)
pairs = []
for _, r in gt_speed.iterrows():
    pid = best_pid.get(int(r.track_id), (None, 0))[0]
    if pid in pr_speed.index:
        pairs.append({"gt_kmh": r.speed_kmh, "safegap_kmh": float(pr_speed.loc[pid, "speed_kmh"])})
sp = pd.DataFrame(pairs)
report["speed"] = ({"matched": len(sp), "reference_vehicles": len(gt_speed),
                    "mae_kmh": float((sp.safegap_kmh - sp.gt_kmh).abs().mean()),
                    "bias_kmh": float((sp.safegap_kmh - sp.gt_kmh).mean())}
                   if len(sp) else {"matched": 0, "reference_vehicles": len(gt_speed)})

# ---------------------------------------------------------------- 4 near-misses
ref_ev = ssm.pet_events(gt_traj, zone, min_rel_kmh=a.min_rel_kmh)
ref_ev = ref_ev[ref_ev.severity.isin(a.severities) & ref_ev.t_event.between(t0, t1)]
ref_ev.to_csv(out / "reference_events.csv", index=False)
pr_ev = pd.read_csv(out / "events.csv")
pr_ev = pr_ev[pr_ev.severity.isin(a.severities) & pr_ev.t_event.between(t0, t1)]
used, matched = set(), []
for _, r in ref_ev.iterrows():
    cand = pr_ev[~pr_ev.event_id.isin(used)].assign(dt=lambda d: (d.t_event - r.t_event).abs(),
                                                    dm=lambda d: np.hypot(d.X - r.X, d.Y - r.Y))
    cand = cand[(cand.dt <= a.tol) & (cand.dm <= a.dist_m)].sort_values("dt")
    if len(cand):
        e = cand.iloc[0]; used.add(e.event_id)
        matched.append({"ref_t": r.t_event, "ref_pet": r.pet_s, "safegap_pet": e.pet_s})
m = pd.DataFrame(matched)
tp_e = len(m); fp_e = len(pr_ev) - tp_e; fn_e = len(ref_ev) - tp_e
report["near_misses"] = {
    "severities": a.severities, "match": f"within {a.tol} s and {a.dist_m} m", "reference": len(ref_ev), "safegap": len(pr_ev),
    "tp": tp_e, "fp": fp_e, "fn": fn_e,
    "precision": tp_e / max(1, tp_e + fp_e), "recall": tp_e / max(1, tp_e + fn_e),
    "pet_mae_s": float((m.safegap_pet - m.ref_pet).abs().mean()) if len(m) else None,
}

(out / a.json_name).write_text(json.dumps(report, indent=2, default=float))
print(json.dumps(report, indent=2, default=float))
print("\nNote: both sides share one calibration, so this does not measure metre-scale error.")
