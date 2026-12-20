"""End-to-end run for one video session.

python -m safegap.pipeline --video data/sites/siteA/s1/video.mp4 \
    --site data/sites/siteA/site.json --out data/sites/siteA/s1/out
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import calibrate, kinematics, ssm
from .clips import export_clip

DEFAULT_VEHICLE_WEIGHTS = "models/uvh26_yolov11s.pt"


def drop_riders(det: pd.DataFrame, overlap: float = 0.4) -> pd.DataFrame:
    """The COCO person model also finds the person riding a bicycle or motorbike. Drop a person
    track when most of its boxes lie largely (>= overlap of the person box) inside a two-wheeler
    box in the same frame, so a rider is counted once, as the two-wheeler."""
    ped = det[det.group == "pedestrian"].reset_index()
    tw = det.loc[det.group == "two_wheeler", ["frame", "x1", "y1", "x2", "y2"]]
    if ped.empty or tw.empty:
        return det
    m = ped.merge(tw, on="frame", suffixes=("", "_v"))
    iw = (np.minimum(m.x2, m.x2_v) - np.maximum(m.x1, m.x1_v)).clip(lower=0)
    ih = (np.minimum(m.y2, m.y2_v) - np.maximum(m.y1, m.y1_v)).clip(lower=0)
    m["rider"] = iw * ih >= overlap * (m.x2 - m.x1) * (m.y2 - m.y1)
    # share over ALL of the person's boxes: frames with no two-wheeler in view count as "not riding"
    rider_rows = m.groupby("index").rider.any().reindex(ped["index"], fill_value=False)
    share = rider_rows.groupby(ped.set_index("index").track_id).mean()
    return det[~det.track_id.isin(share[share > 0.5].index)]


def pair_key(df):
    """Order-free id of an event's two tracks. Event numbers change when thresholds change; track pairs do not."""
    a, b = df["track_first"], df["track_second"]
    return np.minimum(a, b).astype(str) + "-" + np.maximum(a, b).astype(str)


def read_review(o, ev):
    rv = pd.read_csv(o / "review.csv") if (o / "review.csv").exists() else pd.DataFrame()
    if "pair" not in rv:  # older file keyed by event number
        rv = (rv.merge(ev[["event_id", "track_first", "track_second"]], on="event_id").assign(pair=pair_key)
              if len(rv) else pd.DataFrame(columns=["pair", "decision", "note"]))
    return rv[["pair", "decision", "note"]]


def run(video, site_path, out_dir, vehicle_weights=DEFAULT_VEHICLE_WEIGHTS,
        person_weights="models/yolo11s.pt", target_fps=10.0, imgsz=960,
        reuse_detections=True, max_clips=300, bands=ssm.DEFAULT_BANDS, progress=None,
        min_rel_kmh=ssm.DEFAULT_MIN_REL_KMH, stitch=True):
    """Detect (or reuse cached detections), track, measure, grade and clip one session.
    `min_rel_kmh=0, stitch=False` reproduces SafeGap v1 results."""
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    site = calibrate.load_site(site_path)
    H, rmse, _ = calibrate.site_homography(site)

    det_path, meta_path = out / "detections.csv", out / "video_meta.json"
    if reuse_detections and det_path.exists() and meta_path.exists():
        det = pd.read_csv(det_path); meta = json.loads(meta_path.read_text())
    else:
        from .detect_track import run_tracking

        if not Path(person_weights).exists():
            person_weights = Path(person_weights).name  # let ultralytics fetch it
        det, meta = run_tracking(video, vehicle_weights, str(person_weights),
                                 target_fps, imgsz, progress=progress)
        meta_path.write_text(json.dumps(meta, indent=2))
        det.to_csv(det_path, index=False)  # raw cache; the rider filter runs on every load, so it can change
    det = drop_riders(det)

    if not (out / "frame.jpg").exists():  # lets the app draw the site card without the video
        import cv2

        cap = cv2.VideoCapture(str(video)); cap.set(cv2.CAP_PROP_POS_MSEC, 1000)
        ok, frame = cap.read(); cap.release()
        if ok:
            cv2.imwrite(str(out / "frame.jpg"), frame)

    traj = kinematics.build_trajectories(det, H, bounds=calibrate.world_bounds(site), stitch=stitch)
    traj.to_csv(out / "trajectories.csv", index=False)

    trap = calibrate.polygon_world(site, "speed_trap", H)
    zone = calibrate.polygon_world(site, "conflict_zone", H)
    limit = site.get("posted_limit_kmh")
    per_vehicle, speed_summary = ssm.speed_stats(traj, trap, limit)
    per_vehicle.to_csv(out / "speeds_per_vehicle.csv", index=False)
    speed_summary.to_csv(out / "speed_summary.csv", index=False)

    events = ssm.pet_events(traj, zone, bands=bands, min_rel_kmh=min_rel_kmh, keep_low_speed=True)
    counted = events[events["severity"].isin(ssm.SEVERITIES)]
    clips_dir = out / "clips"
    if clips_dir.exists() and Path(video).exists():  # old clips may belong to other events now; remade below
        for old in clips_dir.glob("event_*.mp4"):
            old.unlink()
    events["clip"] = ""
    if Path(video).exists():  # re-runs from cached detections may not have the video: no clips then
        for i, ev in ssm.review_order(counted).head(max_clips).iterrows():  # most dangerous first
            p = export_clip(video, det, ev.to_dict(), clips_dir / f"event_{int(ev.event_id):04d}.mp4")
            events.at[i, "clip"] = p.relative_to(out).as_posix()  # "/" so results made on Windows open elsewhere
    events.to_csv(out / "events.csv", index=False)

    review_path = out / "review.csv"
    if not review_path.exists():
        pd.DataFrame(columns=["pair", "decision", "note"]).to_csv(review_path, index=False)

    expo = ssm.exposure(traj, zone)
    summary = {
        "video": Path(video).as_posix(),
        "duration_s": meta["duration_s"],
        "calibration_rmse_m": rmse,
        "tracks": int(traj["track_id"].nunique()) if len(traj) else 0,
        "tracks_by_group": traj.groupby("group")["track_id"].nunique().to_dict() if len(traj) else {},
        "events": int(len(counted)),
        "events_by_severity": {sv: int((counted["severity"] == sv).sum()) for sv in ssm.SEVERITIES},
        "low_speed_interactions": int((events["severity"] == "low_speed").sum()),
        "rates_per_hour": ssm.rates_per_hour(events, meta["duration_s"]),
        "exposure_movements": expo,
        "rates_per_1000_movements": ssm.rates_per_1000(events, expo),
        "track_fragments_joined": int(traj["orig_track_id"].nunique() - traj["track_id"].nunique()) if len(traj) else 0,
        "speed_summary": speed_summary.to_dict("records"),
        "posted_limit_kmh": limit,
        "severity_bands_s": bands,
        "min_relative_speed_kmh": min_rel_kmh,
        "stitching": stitch,
        "models": {"vehicle": meta.get("vehicle_model"), "person": meta.get("person_model")},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vehicle-weights", default=DEFAULT_VEHICLE_WEIGHTS)
    ap.add_argument("--person-weights", default="models/yolo11s.pt")
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--redetect", action="store_true", help="ignore cached detections.csv")
    ap.add_argument("--min-rel-kmh", type=float, default=ssm.DEFAULT_MIN_REL_KMH,
                    help="closing speed below which a close call is a low-speed interaction, not a conflict (0 = v1)")
    ap.add_argument("--no-stitch", action="store_true", help="do not join track fragments (v1 behaviour)")
    ap.add_argument("--max-clips", type=int, default=300)
    a = ap.parse_args()
    s = run(a.video, a.site, a.out, a.vehicle_weights, a.person_weights, a.fps, a.imgsz,
            reuse_detections=not a.redetect, max_clips=a.max_clips, min_rel_kmh=a.min_rel_kmh,
            stitch=not a.no_stitch)
    print(json.dumps(s, indent=2, default=float))


if __name__ == "__main__":
    main()
