"""End-to-end pipeline run from cached synthetic detections (no detector needed)."""
import json

import cv2
import numpy as np
import pandas as pd

from safegap import calibrate
from safegap.pipeline import run


def test_pipeline_from_cached_detections(tmp_path):
    # 10 px = 1 m; pedestrian crosses at X=10 m, car passes 1.2 s later (as in test_ssm)
    video = tmp_path / "video.mp4"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (400, 200))
    for _ in range(80):
        w.write(np.zeros((200, 400, 3), np.uint8))
    w.release()

    t = np.arange(0, 8, 0.1)
    rows = []
    for tid, grp, X, Y in ((1_000_001, "pedestrian", np.full_like(t, 10.0), 1.4 * t),
                           (7, "car", 10 * (t - 3.7) + 10.0, np.full_like(t, 3.5))):
        for i, (ti, x, y) in enumerate(zip(t, X * 10, Y * 10)):
            rows.append({"frame": i, "t": ti, "track_id": tid, "raw_class": grp, "group": grp, "conf": 0.9,
                         "x1": x - 5, "y1": y - 10, "x2": x + 5, "y2": y, "foot_x": x, "foot_y": y})
    out = tmp_path / "out"; out.mkdir()
    pd.DataFrame(rows).to_csv(out / "detections.csv", index=False)
    (out / "video_meta.json").write_text(json.dumps({"duration_s": 8.0}))

    site = {"image_points": [[0, 0], [400, 0], [400, 200], [0, 200], [200, 100]],
            "world_points": [[0, 0], [40, 0], [40, 20], [0, 20], [20, 10]],
            "conflict_zone": [], "speed_trap": [[0, 20], [300, 20], [300, 50], [0, 50]],
            "posted_limit_kmh": 30}
    calibrate.save_site(site, tmp_path / "site.json")

    s = run(video, tmp_path / "site.json", out)
    assert s["events"] == 1
    ev = pd.read_csv(out / "events.csv")
    assert (out / ev["clip"].iloc[0]).exists()
    assert (out / "frame.jpg").exists()
    sp = pd.read_csv(out / "speeds_per_vehicle.csv")
    assert abs(sp.speed_kmh.iloc[0] - 36.0) < 1.0


def test_rider_on_two_wheeler_is_not_a_pedestrian():
    from safegap.pipeline import drop_riders
    rows = []
    for f in range(10):
        rows.append(dict(frame=f, track_id=1, group="two_wheeler", x1=100 + f, y1=100, x2=140 + f, y2=180))
        rows.append(dict(frame=f, track_id=1000001, group="pedestrian", x1=105 + f, y1=90, x2=135 + f, y2=160))  # rider
        rows.append(dict(frame=f, track_id=1000002, group="pedestrian", x1=300, y1=100, x2=330, y2=180))  # walker
    out = drop_riders(pd.DataFrame(rows))
    assert set(out.track_id) == {1, 1000002}


def test_video_with_no_road_users(tmp_path):
    from safegap.detect_track import COLUMNS
    video = tmp_path / "video.mp4"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (400, 200))
    for _ in range(20):
        w.write(np.zeros((200, 400, 3), np.uint8))
    w.release()
    out = tmp_path / "out"; out.mkdir()
    pd.DataFrame(columns=COLUMNS).to_csv(out / "detections.csv", index=False)
    (out / "video_meta.json").write_text(json.dumps({"duration_s": 2.0}))
    site = {"image_points": [[0, 0], [400, 0], [400, 200], [0, 200]], "world_points": [[0, 0], [40, 0], [40, 20], [0, 20]],
            "conflict_zone": [], "speed_trap": [], "posted_limit_kmh": 30}
    calibrate.save_site(site, tmp_path / "site.json")
    s = run(video, tmp_path / "site.json", out)
    assert s["events"] == 0 and s["tracks"] == 0


def test_review_follows_the_track_pair(tmp_path):
    from safegap.pipeline import read_review, pair_key
    old = pd.DataFrame({"event_id": [1, 2], "track_first": [5, 9], "track_second": [7, 3]})
    (tmp_path / "review.csv").write_text("event_id,decision,note\n2,confirmed,\n")  # older format
    rv = read_review(tmp_path, old)
    assert rv.pair.tolist() == ["3-9"]
    # thresholds changed: the same pair is now event 1, with its tracks in the other order
    new = pd.DataFrame({"event_id": [1], "track_first": [3], "track_second": [9]})
    rv.to_csv(tmp_path / "review.csv", index=False)
    merged = new.assign(pair=pair_key(new)).merge(read_review(tmp_path, new), on="pair", how="left")
    assert merged.decision.tolist() == ["confirmed"]


def test_pedestrian_passed_closely_by_a_two_wheeler_is_kept():
    """A walker seen in 30 frames, overlapped by a passing motorbike in 2 of them, is not a rider:
    the share must be taken over all the walker's frames, not only frames that contain a two-wheeler."""
    from safegap.pipeline import drop_riders
    rows = []
    for f in range(30):
        rows.append(dict(frame=f, track_id=1000003, group="pedestrian", x1=300, y1=100, x2=330, y2=180))
    for f, x in ((14, 295), (15, 300), (16, 420)):  # bike sweeps past; overlaps the walker in frames 14-15
        rows.append(dict(frame=f, track_id=2, group="two_wheeler", x1=x, y1=110, x2=x + 40, y2=185))
    out = drop_riders(pd.DataFrame(rows))
    assert 1000003 in set(out.track_id)


def test_rerun_from_cache_without_the_video(tmp_path):
    """Results ship without some videos (research-use data); re-running thresholds must still work, just without clips."""
    from safegap.detect_track import COLUMNS
    t = np.arange(0, 8, 0.1)
    rows = []
    for tid, grp, X, Y in ((1_000_001, "pedestrian", np.full_like(t, 10.0), 1.4 * t),
                           (7, "car", 10 * (t - 3.7) + 10.0, np.full_like(t, 3.5))):
        for i, (ti, x, y) in enumerate(zip(t, X * 10, Y * 10)):
            rows.append({"frame": i, "t": ti, "track_id": tid, "raw_class": grp, "group": grp, "conf": 0.9,
                         "x1": x - 5, "y1": y - 10, "x2": x + 5, "y2": y, "foot_x": x, "foot_y": y})
    out = tmp_path / "out"; out.mkdir()
    pd.DataFrame(rows, columns=COLUMNS).to_csv(out / "detections.csv", index=False)
    (out / "video_meta.json").write_text(json.dumps({"duration_s": 8.0}))
    site = {"image_points": [[0, 0], [400, 0], [400, 200], [0, 200]], "world_points": [[0, 0], [40, 0], [40, 20], [0, 20]],
            "conflict_zone": [], "speed_trap": [], "posted_limit_kmh": 30}
    calibrate.save_site(site, tmp_path / "site.json")
    s = run(tmp_path / "missing.mp4", tmp_path / "site.json", out)
    assert s["events"] == 1
    assert pd.read_csv(out / "events.csv")["clip"].isna().all()


def test_calibration_explains_missing_metres():
    """New points start at (0, 0): the message must say to type the metres, not blame the points' layout."""
    img = [[100, 100], [900, 120], [880, 500], [120, 480]]
    try:
        calibrate.fit_homography(img, [[0, 0]] * 4)
    except ValueError as e:
        assert "metres" in str(e)
    else:
        raise AssertionError("duplicate world points were accepted")
    _, rmse, _ = calibrate.fit_homography(img, [[0, 0], [10, 0], [10, 6], [0, 6]])
    assert rmse < 1e-6
