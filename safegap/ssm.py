"""Surrogate safety measures: speeds through a trap and post-encroachment time (PET).

PET (crossing conflicts): for a ground cell that two road users both pass
through, PET = time the second user enters the cell - time the first user left it.
Small PET = they missed each other by a small margin.

Severity uses time AND speed, as in the Swedish Traffic Conflict Technique (Hyden 1987):
a 0.3 s gap between two users creeping through a queue is not the same danger as a
0.3 s gap ahead of a motorbike at 40 km/h. PET bands (seconds) follow Indian crosswalk
studies (Marisamynathan & Vedagiri 2020); pairs whose relative speed in the shared cell is
below `min_rel_kmh` are kept as "low_speed" interactions, not counted as conflicts.
Rates are reported per hour and per 1,000 movements of the road users at risk
(pedestrian crossings, two-wheeler passes), so a busier day does not look more dangerous.
See docs/method.md.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .calibrate import inside
from .classes import MOTOR_VEHICLES, is_conflict_pair

DEFAULT_BANDS = {"critical": 1.0, "serious": 2.0, "potential": 3.0}
DEFAULT_MIN_REL_KMH = 15.0
SEVERITIES = ("critical", "serious", "potential")  # counted conflicts; "low_speed" is recorded, never counted
VULNERABLE_ORDER = ("pedestrian", "two_wheeler")


# ----------------------------------------------------------------- speeds
def speed_stats(traj: pd.DataFrame, trap_world, posted_limit_kmh: float | None,
                min_time_s: float = 0.5, min_disp_m: float = 3.0):
    """Per-vehicle mean speed inside the trap, and a summary by class.
    Vehicles that move less than `min_disp_m` inside the trap (parked, queued) are not passes."""
    rows = []
    veh = traj[traj["group"].isin(MOTOR_VEHICLES)]
    for tid, g in veh.groupby("track_id"):
        m = inside(trap_world, g[["X", "Y"]].to_numpy())
        gi = g[m].sort_values("t")
        if len(gi) < 3:
            continue
        dt = gi["t"].iloc[-1] - gi["t"].iloc[0]
        if dt < min_time_s:
            continue
        if np.hypot(gi["X"].iloc[-1] - gi["X"].iloc[0], gi["Y"].iloc[-1] - gi["Y"].iloc[0]) < min_disp_m:
            continue
        dist = np.hypot(np.diff(gi["X"]), np.diff(gi["Y"])).sum()
        rows.append({
            "track_id": tid,
            "group": gi["group"].iloc[0],
            "t_enter": float(gi["t"].iloc[0]),
            "t_exit": float(gi["t"].iloc[-1]),
            "speed_kmh": float(dist / dt * 3.6),
        })
    per_vehicle = pd.DataFrame(rows, columns=["track_id", "group", "t_enter", "t_exit", "speed_kmh"])

    def summarise(df, label):
        s = df["speed_kmh"]
        return {
            "group": label,
            "n": int(len(s)),
            "p50": float(s.quantile(0.50)) if len(s) else None,
            "p85": float(s.quantile(0.85)) if len(s) else None,
            "p95": float(s.quantile(0.95)) if len(s) else None,
            "share_over_limit": float((s > posted_limit_kmh).mean())
            if (len(s) and posted_limit_kmh) else None,
        }

    summary = [summarise(per_vehicle, "all")]
    for grp, df in per_vehicle.groupby("group"):
        summary.append(summarise(df, grp))
    return per_vehicle, pd.DataFrame(summary)


# ----------------------------------------------------------------- PET
def _densify(g: pd.DataFrame, max_step_m: float) -> pd.DataFrame:
    """Linear interpolation so no step jumps over a grid cell."""
    t = g["t"].to_numpy(); X = g["X"].to_numpy(); Y = g["Y"].to_numpy()
    fx = g["foot_x"].to_numpy(); fy = g["foot_y"].to_numpy()
    hd = g["heading_deg"].to_numpy(); sp = g["speed_kmh"].to_numpy()
    T, XX, YY, FX, FY, HD, SP = [t[0]], [X[0]], [Y[0]], [fx[0]], [fy[0]], [hd[0]], [sp[0]]
    for i in range(1, len(t)):
        d = math.hypot(X[i] - X[i - 1], Y[i] - Y[i - 1])
        k = max(1, int(math.ceil(d / max_step_m)))
        for j in range(1, k + 1):
            a = j / k
            T.append(t[i - 1] + a * (t[i] - t[i - 1]))
            XX.append(X[i - 1] + a * (X[i] - X[i - 1]))
            YY.append(Y[i - 1] + a * (Y[i] - Y[i - 1]))
            FX.append(fx[i - 1] + a * (fx[i] - fx[i - 1]))
            FY.append(fy[i - 1] + a * (fy[i] - fy[i - 1]))
            HD.append(hd[i]); SP.append(sp[i])
    return pd.DataFrame({"t": T, "X": XX, "Y": YY, "foot_x": FX, "foot_y": FY,
                         "heading_deg": HD, "speed_kmh": SP})


def _angle_diff(a: float, b: float) -> float:
    d = abs((a - b + 180) % 360 - 180)
    return d


def cell_occupancy(traj: pd.DataFrame, zone_world, cell_m: float = 0.5) -> pd.DataFrame:
    """One row per (track, cell): when the track entered and left that cell."""
    occ = []
    for tid, g in traj.groupby("track_id"):
        g = g.sort_values("t")
        d = _densify(g, cell_m / 2)
        m = inside(zone_world, d[["X", "Y"]].to_numpy())
        d = d[m]
        if d.empty:
            continue
        d = d.assign(cx=np.floor(d["X"] / cell_m).astype(int),
                     cy=np.floor(d["Y"] / cell_m).astype(int))
        grp = g["group"].iloc[0]
        for (cx, cy), c in d.groupby(["cx", "cy"]):
            occ.append({
                "track_id": tid, "group": grp, "cx": cx, "cy": cy,
                "t_in": float(c["t"].min()), "t_out": float(c["t"].max()),
                "heading_deg": float(c["heading_deg"].median()),
                "speed_kmh": float(c["speed_kmh"].median()),
                "foot_x": float(c["foot_x"].mean()), "foot_y": float(c["foot_y"].mean()),
                "X": float(c["X"].mean()), "Y": float(c["Y"].mean()),
            })
    return pd.DataFrame(occ)


def severity(pet: float, bands=DEFAULT_BANDS) -> str | None:
    if pet < bands["critical"]:
        return "critical"
    if pet < bands["serious"]:
        return "serious"
    if pet <= bands["potential"]:
        return "potential"
    return None


def _relative_speed(a: dict, b: dict) -> float:
    """|v_a - v_b| in km/h from each user's speed and heading in the shared cell: the closing
    speed an impact would have had. For a pedestrian and a vehicle it is about the vehicle speed."""
    ha, hb = math.radians(a["heading_deg"]), math.radians(b["heading_deg"])
    return math.hypot(a["speed_kmh"] * math.cos(ha) - b["speed_kmh"] * math.cos(hb),
                      a["speed_kmh"] * math.sin(ha) - b["speed_kmh"] * math.sin(hb))


EVENT_COLUMNS = ["event_id", "t_event", "track_first", "group_first", "track_second", "group_second",
                 "pet_s", "severity", "rel_speed_kmh", "angle_deg", "speed_first_kmh", "speed_second_kmh",
                 "X", "Y", "img_x", "img_y", "overlap_flag"]


def pet_events(traj: pd.DataFrame, zone_world, cell_m: float = 0.5,
               bands=DEFAULT_BANDS, min_crossing_angle: float = 30.0,
               min_vehicle_kmh: float = 5.0, min_rel_kmh: float = DEFAULT_MIN_REL_KMH,
               keep_low_speed: bool = False) -> pd.DataFrame:
    """One event per pair of road users that conflict inside the zone: the smallest PET at which
    they were closing at >= `min_rel_kmh`. Pairs that only ever met slower than that become one
    "low_speed" row each when `keep_low_speed` (for transparency), otherwise they are dropped.
    The faster of the two must also move at >= `min_vehicle_kmh` (heading noise of queued users).
    `min_rel_kmh=0` reproduces SafeGap v1 (PET-only grading)."""
    occ = cell_occupancy(traj, zone_world, cell_m)
    if occ.empty:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    real: dict[tuple, dict] = {}
    slow: dict[tuple, dict] = {}
    max_pet = bands["potential"]
    for _, c in occ.groupby(["cx", "cy"]):
        if c["track_id"].nunique() < 2:
            continue
        c = c.sort_values("t_in").to_dict("records")
        for i in range(len(c)):
            a = c[i]
            for j in range(i + 1, len(c)):
                b = c[j]
                if b["t_in"] - a["t_out"] > max_pet:
                    break
                if a["track_id"] == b["track_id"]:
                    continue
                if not is_conflict_pair(a["group"], b["group"]):
                    continue
                if max(a["speed_kmh"], b["speed_kmh"]) < min_vehicle_kmh:
                    continue
                ang = _angle_diff(a["heading_deg"], b["heading_deg"])
                ang = min(ang, 180 - ang) if a["group"] == "pedestrian" or b["group"] == "pedestrian" else ang
                if ang < min_crossing_angle:
                    continue  # same-direction following is a TTC problem, not PET
                pet = b["t_in"] - a["t_out"]
                overlap = pet < 0
                pet = max(0.0, pet)
                rel = _relative_speed(a, b)
                best = real if rel >= min_rel_kmh else slow
                key = tuple(sorted((a["track_id"], b["track_id"])))
                if key not in best or pet < best[key]["pet_s"]:
                    best[key] = {
                        "t_event": b["t_in"],
                        "track_first": a["track_id"], "group_first": a["group"],
                        "track_second": b["track_id"], "group_second": b["group"],
                        "pet_s": round(pet, 3), "rel_speed_kmh": round(rel, 1), "angle_deg": round(ang, 1),
                        "speed_first_kmh": round(a["speed_kmh"], 1),
                        "speed_second_kmh": round(b["speed_kmh"], 1),
                        "X": b["X"], "Y": b["Y"],
                        "img_x": b["foot_x"], "img_y": b["foot_y"],
                        "overlap_flag": overlap,  # co-occupancy: check clip (box error or real contact)
                    }
    rows = [dict(e, severity=severity(e["pet_s"], bands)) for e in real.values()]
    if keep_low_speed:
        rows += [dict(e, severity="low_speed") for k, e in slow.items() if k not in real]
    ev = pd.DataFrame(rows)
    if ev.empty:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    ev = ev.dropna(subset=["severity"]).sort_values("t_event").reset_index(drop=True)
    ev.insert(0, "event_id", range(1, len(ev) + 1))
    return ev[EVENT_COLUMNS]


def review_order(events: pd.DataFrame) -> pd.DataFrame:
    """Most dangerous first: severity band, then closing speed, then the smaller gap."""
    rank = {s: i for i, s in enumerate(SEVERITIES + ("low_speed",))}
    key = events["severity"].map(rank).fillna(len(rank))
    rel = events["rel_speed_kmh"] if "rel_speed_kmh" in events else pd.Series(0.0, index=events.index)
    return (events.assign(_k=key, _r=-rel.fillna(0), _p=events["pet_s"])
            .sort_values(["_k", "_r", "_p"]).drop(columns=["_k", "_r", "_p"]))


def at_risk_group(group_first: str, group_second: str) -> str:
    """The road user an event endangers most: a pedestrian if one is involved, else the two-wheeler."""
    pair = {group_first, group_second}
    return next((g for g in VULNERABLE_ORDER if g in pair), "other")


def exposure(traj: pd.DataFrame, zone_world, min_disp_m: float = 2.0) -> dict:
    """Movements through the conflict zone per group: tracks that move at least `min_disp_m`
    (net) inside it. A pedestrian waiting at the kerb or a parked car is not a movement.
    Track fragmentation inflates these counts; stitching (kinematics.stitch_tracks) limits it."""
    out = {}
    if traj.empty:
        return out
    m = inside(zone_world, traj[["X", "Y"]].to_numpy())
    z = traj[m].sort_values("t")
    for grp, g in z.groupby("group"):
        first, last = g.groupby("track_id")[["X", "Y"]].first(), g.groupby("track_id")[["X", "Y"]].last()
        disp = np.hypot(last.X - first.X, last.Y - first.Y)
        out[grp] = int((disp >= min_disp_m).sum())
    return out


def rates_per_1000(events: pd.DataFrame, expo: dict) -> dict:
    """Counted conflicts per 1,000 movements of the road users at risk, by at-risk group and severity."""
    ev = events[events["severity"].isin(SEVERITIES)]
    risk = ev.apply(lambda r: at_risk_group(r.group_first, r.group_second), axis=1) if len(ev) else pd.Series(dtype=str)
    out = {}
    for grp in VULNERABLE_ORDER:
        n = expo.get(grp, 0)
        sub = ev[risk == grp] if len(ev) else ev
        out[grp] = {"movements": n, **{s: (1000 * int((sub["severity"] == s).sum()) / n if n else None)
                                       for s in SEVERITIES}}
    n_all = sum(expo.get(g, 0) for g in VULNERABLE_ORDER)
    out["all_vulnerable"] = {"movements": n_all, **{s: (1000 * int((ev["severity"] == s).sum()) / n_all if n_all else None)
                                                    for s in SEVERITIES}}
    return out


# ----------------------------------------------------------------- rates and comparison
def rates_per_hour(events: pd.DataFrame, duration_s: float) -> dict:
    hours = max(duration_s, 1e-9) / 3600
    out = {"hours": hours, "all": int(events["severity"].isin(SEVERITIES).sum()) / hours}
    for s in ("critical", "serious", "potential"):
        out[s] = int((events["severity"] == s).sum()) / hours
    return out


def compare_rates(count_before: int, hours_before: float, count_after: int, hours_after: float):
    """Rate ratio after/before with a 95% CI (Poisson, log-normal approximation).
    The denominators are any exposure: hours, or thousands of at-risk movements.
    Adds 0.5 to zero counts so the CI exists; report this in the results."""
    a = count_before if count_before > 0 else 0.5
    b = count_after if count_after > 0 else 0.5
    rr = (b / hours_after) / (a / hours_before)
    se = math.sqrt(1 / a + 1 / b)
    lo, hi = rr * math.exp(-1.96 * se), rr * math.exp(1.96 * se)
    return {"rate_before": count_before / hours_before, "rate_after": count_after / hours_after,
            "rate_ratio": rr, "ci_low": lo, "ci_high": hi,
            "significant": hi < 1 or lo > 1}
