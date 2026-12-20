"""Detections -> smoothed ground-plane trajectories with speed and heading."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from .calibrate import project


def stitch_tracks(det: pd.DataFrame, max_gap_s: float = 1.0, max_dist_m: float = 1.5,
                  min_points: int = 2) -> pd.DataFrame:
    """Join track fragments the tracker split (occlusion, a missed detection or two).

    Fragment B continues fragment A when both are the same road-user group, B starts 0-`max_gap_s`
    after A ends, and B's first position is within `max_dist_m` of where A was heading (A's last
    position + A's end velocity x gap). Matches are made one-to-one, closest first, and chained.
    Needs world X, Y (metres). Adds `orig_track_id` (the tracker's ID) and rewrites `track_id`
    to the ID of the chain's first fragment.
    """
    det = det.copy()
    det["orig_track_id"] = det["track_id"]
    if det.empty:
        return det
    ends = []
    for tid, g in det.sort_values("t").groupby("track_id", sort=False):
        if len(g) < min_points:
            continue
        tail = g.tail(5)
        dt = tail["t"].iloc[-1] - tail["t"].iloc[0]
        v = ((tail[["X", "Y"]].iloc[-1] - tail[["X", "Y"]].iloc[0]) / dt).to_numpy() if dt > 0 else np.zeros(2)
        ends.append({"tid": tid, "group": g["group"].mode().iloc[0],
                     "t0": g["t"].iloc[0], "p0": g[["X", "Y"]].iloc[0].to_numpy(),
                     "t1": g["t"].iloc[-1], "p1": g[["X", "Y"]].iloc[-1].to_numpy(), "v": v})
    cands = []
    for a in ends:
        for b in ends:
            gap = b["t0"] - a["t1"]
            if a is b or a["group"] != b["group"] or not (0 < gap <= max_gap_s):
                continue
            d = float(np.hypot(*(a["p1"] + a["v"] * gap - b["p0"])))
            if d <= max_dist_m:
                cands.append((d, a["tid"], b["tid"]))
    nxt, prv = {}, {}
    for d, a, b in sorted(cands, key=lambda c: c[0]):
        if a not in nxt and b not in prv:
            nxt[a], prv[b] = b, a
    root = {}
    for tid in nxt:
        if tid in prv:
            continue
        cur = tid
        while cur in nxt:
            cur = nxt[cur]
            root[cur] = tid
    if root:
        det["track_id"] = det["track_id"].map(lambda t: root.get(t, t))
    return det


def build_trajectories(det: pd.DataFrame, H, min_duration_s: float = 1.0, bounds=None,
                       stitch: bool = True) -> pd.DataFrame:
    """Adds X, Y (m), vx, vy (m/s), speed_kmh, heading_deg per row.

    Points outside `bounds` (xmin, xmax, ymin, ymax in metres; see calibrate.world_bounds)
    are dropped: far from the calibration points the homography blows up.
    Track fragments are joined first (see stitch_tracks) unless `stitch` is False.
    Tracks shorter than `min_duration_s` are dropped (usually flicker).
    Each track keeps its majority class so a box that flips label mid-track
    does not split statistics.
    """
    if det.empty:
        return det.assign(X=[], Y=[], orig_track_id=[], vx=[], vy=[], speed_kmh=[], heading_deg=[])
    det = det.copy()
    XY = project(H, det[["foot_x", "foot_y"]].to_numpy())
    det["X"], det["Y"] = XY[:, 0], XY[:, 1]
    if bounds is not None:
        x0, x1, y0, y1 = bounds
        det = det[det["X"].between(x0, x1) & det["Y"].between(y0, y1)]
    det = stitch_tracks(det) if stitch else det.assign(orig_track_id=det["track_id"])

    out = []
    for tid, g in det.sort_values("t").groupby("track_id", sort=False):
        g = g.drop_duplicates("t")
        if len(g) < 3 or g["t"].iloc[-1] - g["t"].iloc[0] < min_duration_s:
            continue
        g = g.copy()
        g["group"] = g["group"].mode().iloc[0]
        n = len(g)
        win = min(n if n % 2 == 1 else n - 1, 9)
        if win >= 5:
            g["X"] = savgol_filter(g["X"].to_numpy(), win, 2)
            g["Y"] = savgol_filter(g["Y"].to_numpy(), win, 2)
        t = g["t"].to_numpy()
        vx = np.gradient(g["X"].to_numpy(), t)
        vy = np.gradient(g["Y"].to_numpy(), t)
        g["vx"], g["vy"] = vx, vy
        g["speed_kmh"] = np.hypot(vx, vy) * 3.6
        g["heading_deg"] = np.degrees(np.arctan2(vy, vx))
        out.append(g)
    if not out:
        return det.iloc[0:0].assign(vx=[], vy=[], speed_kmh=[], heading_deg=[])
    return pd.concat(out, ignore_index=True)
