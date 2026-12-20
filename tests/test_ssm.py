"""Synthetic checks: a pedestrian crosses, a car passes the same spot 1.2 s later."""
import numpy as np
import pandas as pd

from safegap import calibrate, kinematics, ssm


def _track(tid, group, t, X, Y):
    return pd.DataFrame({"track_id": tid, "group": group, "t": t, "X": X, "Y": Y,
                         "foot_x": X * 10, "foot_y": Y * 10})


def _traj():
    t = np.arange(0, 8, 0.1)
    # pedestrian walks across the road (Y 0 -> 7 m) at 1.4 m/s, at X = 10 m
    ped = _track(1_000_001, "pedestrian", t, np.full_like(t, 10.0), 1.4 * t)
    # car drives along the road (X increasing) at 10 m/s in lane at Y = 3.5 m.
    # Pedestrian is at Y=3.5 at t=2.5 s; car reaches X=10 at t = 2.5 + 1.2 = 3.7 s.
    car = _track(7, "car", t, 10 * (t - 3.7) + 10.0, np.full_like(t, 3.5))
    det = pd.concat([ped, car])
    # identity homography: pixels already in metres for this test
    H = np.eye(3)
    det["foot_x"], det["foot_y"] = det["X"], det["Y"]
    return kinematics.build_trajectories(det, H)


def test_pet_detected_and_close_to_truth():
    traj = _traj()
    ev = ssm.pet_events(traj, zone_world=None, cell_m=0.5)
    assert len(ev) == 1
    e = ev.iloc[0]
    assert e.group_first == "pedestrian" and e.group_second == "car"
    # true PET at the shared cell is ~1.2 s minus the time each spends in a 0.5 m cell
    assert 0.8 <= e.pet_s <= 1.3, e.pet_s
    assert e.severity == "serious" or e.severity == "critical"


def test_speed_trap():
    traj = _traj()
    trap = np.array([[0, 2], [30, 2], [30, 5], [0, 5]], dtype=float)
    pv, summary = ssm.speed_stats(traj, trap, posted_limit_kmh=30)
    car = pv[pv.group == "car"].iloc[0]
    assert abs(car.speed_kmh - 36.0) < 1.0
    assert summary.iloc[0].share_over_limit == 1.0


def test_homography_recovers_scale():
    img = [[100, 400], [500, 400], [520, 100], [80, 100], [300, 250]]
    H_true = np.array([[0.02, 0.001, -1.0], [0.0005, -0.03, 12.0], [0.0, 0.0002, 1.0]])
    wld = calibrate.project(H_true, img)
    H, rmse, _ = calibrate.fit_homography(img, wld)
    assert rmse < 1e-3


def test_compare_rates():
    r = ssm.compare_rates(40, 2.0, 10, 2.0)
    assert r["rate_ratio"] == 0.25 and r["significant"]


def test_stationary_pair_is_not_a_conflict_and_parked_car_is_not_a_pass():
    t = np.arange(0, 6, 0.1)
    rng = np.random.default_rng(0)
    # pedestrian and car both standing at the same spot, positions jittering by a few cm
    ped = _track(1_000_002, "pedestrian", t, 10 + rng.normal(0, 0.03, len(t)), 3.5 + rng.normal(0, 0.03, len(t)))
    car = _track(8, "car", t, 10.2 + rng.normal(0, 0.03, len(t)), 3.6 + rng.normal(0, 0.03, len(t)))
    det = pd.concat([ped, car])
    det["foot_x"], det["foot_y"] = det["X"], det["Y"]
    traj = kinematics.build_trajectories(det, np.eye(3))
    assert ssm.pet_events(traj, zone_world=None).empty
    trap = np.array([[0, 2], [30, 2], [30, 5], [0, 5]], dtype=float)
    pv, _ = ssm.speed_stats(traj, trap, posted_limit_kmh=30)
    assert pv.empty


def test_points_outside_calibrated_area_are_dropped():
    det = _track(9, "car", np.arange(0, 3, 0.1), np.linspace(0, 10, 30), np.full(30, 2.0))
    det["foot_x"], det["foot_y"] = det["X"], det["Y"]
    det.loc[det.index[15], ["foot_x", "foot_y"]] = 1e6, 1e6  # horizon blow-up
    traj = kinematics.build_trajectories(det, np.eye(3), bounds=(-5, 20, -5, 10))
    assert len(traj) == 29 and traj.speed_kmh.max() < 40


def test_class_names_map_to_groups():
    from safegap.classes import to_group
    expected = {
        # UVH-26
        "Hatchback": "car", "Sedan": "car", "SUV": "car", "MUV": "car", "Van": "car", "Bus": "heavy",
        "Mini-bus": "heavy", "Truck": "heavy", "LCV": "heavy", "Tempo-traveller": "heavy",
        "Three-wheeler": "auto", "Two-wheeler": "two_wheeler", "Bicycle": "two_wheeler", "Other": "other",
        # COCO
        "person": "pedestrian", "car": "car", "motorcycle": "two_wheeler", "bus": "heavy", "truck": "heavy",
        "bicycle": "two_wheeler", "carrot": "other", "train": "other",
        # variants
        "two_wheeler": "two_wheeler", "TwoWheeler": "two_wheeler", "e-rickshaw": "auto", "cycle-rickshaw": "auto",
        "autorickshaw": "auto", "minibus": "heavy",
    }
    got = {k: to_group(k) for k in expected}
    assert got == expected


def _crossing(v_car_kmh, gap_s=0.6):
    """Pedestrian crosses at X=10 m; a car at `v_car_kmh` reaches that spot `gap_s` after the
    pedestrian has left it (centre-to-centre), along Y = 3.5 m."""
    t = np.arange(0, 12, 0.1)
    v = v_car_kmh / 3.6
    ped = _track(1_000_001, "pedestrian", t, np.full_like(t, 10.0), 1.4 * t)          # at Y=3.5 at t=2.5 s
    car = _track(7, "car", t, v * (t - (2.5 + gap_s)) + 10.0, np.full_like(t, 3.5))
    det = pd.concat([ped, car]); det["foot_x"], det["foot_y"] = det["X"], det["Y"]
    return kinematics.build_trajectories(det, np.eye(3))


def test_fast_close_call_is_counted_with_its_closing_speed():
    ev = ssm.pet_events(_crossing(40), zone_world=None)
    assert len(ev) == 1 and ev.iloc[0].severity in ("critical", "serious")
    assert 35 <= ev.iloc[0].rel_speed_kmh <= 45  # pedestrian vs car: about the car's speed


def test_crawling_close_call_is_recorded_but_not_counted():
    traj = _crossing(8)  # same gap, car creeping at 8 km/h: a queue, not a danger
    assert ssm.pet_events(traj, zone_world=None).empty
    ev = ssm.pet_events(traj, zone_world=None, keep_low_speed=True)
    assert ev.severity.tolist() == ["low_speed"]
    assert ssm.rates_per_hour(ev, 3600)["all"] == 0
    # v1 behaviour (PET only) is one switch away
    assert len(ssm.pet_events(traj, zone_world=None, min_rel_kmh=0)) == 1


def test_review_order_puts_the_most_dangerous_first():
    ev = pd.DataFrame({"event_id": [1, 2, 3, 4], "severity": ["serious", "critical", "critical", "low_speed"],
                       "rel_speed_kmh": [50, 20, 45, 60], "pet_s": [1.5, 0.5, 0.9, 0.1]})
    assert ssm.review_order(ev).event_id.tolist() == [3, 2, 1, 4]


def test_exposure_counts_movements_not_loiterers():
    t = np.arange(0, 5, 0.1)
    walker = _track(1_000_001, "pedestrian", t, np.full_like(t, 10.0), 1.4 * t)       # 7 m across
    waiter = _track(1_000_002, "pedestrian", t, np.full_like(t, 2.0), np.full_like(t, 0.2))
    bike = _track(5, "two_wheeler", t, 8 * t, np.full_like(t, 2.0))
    traj = pd.concat([walker, waiter, bike])
    assert ssm.exposure(traj, None) == {"pedestrian": 1, "two_wheeler": 1}


def test_rates_per_1000_use_the_road_user_at_risk():
    ev = pd.DataFrame({"severity": ["critical", "serious", "critical", "low_speed"],
                       "group_first": ["pedestrian", "car", "two_wheeler", "pedestrian"],
                       "group_second": ["car", "two_wheeler", "heavy", "car"]})
    r = ssm.rates_per_1000(ev, {"pedestrian": 200, "two_wheeler": 500, "car": 900})
    assert r["pedestrian"]["critical"] == 5.0                     # 1 per 200 crossings
    assert r["two_wheeler"]["critical"] == 2.0 and r["two_wheeler"]["serious"] == 2.0
    assert r["all_vulnerable"]["movements"] == 700


def test_compare_rates_with_exposure():
    # 20 conflicts in 4,000 crossings before, 6 in 3,000 after: rate halves, interval reported
    r = ssm.compare_rates(20, 4.0, 6, 3.0)
    assert abs(r["rate_ratio"] - 0.4) < 1e-9 and r["ci_low"] < r["rate_ratio"] < r["ci_high"]


def _world(tid, group, t, X, Y):
    return pd.DataFrame({"track_id": tid, "group": group, "t": t, "X": X, "Y": Y})


def test_stitch_joins_a_track_split_by_occlusion():
    t1, t2 = np.arange(0, 2, 0.1), np.arange(2.6, 5, 0.1)  # 0.7 s hidden behind a bus
    det = pd.concat([_world(4, "car", t1, 10 * t1, np.full_like(t1, 3.0)),
                     _world(9, "car", t2, 10 * t2, np.full_like(t2, 3.0))])
    out = kinematics.stitch_tracks(det)
    assert out.track_id.nunique() == 1 and set(out.orig_track_id) == {4, 9}


def test_stitch_leaves_different_road_users_apart():
    t1, t2 = np.arange(0, 2, 0.1), np.arange(2.3, 5, 0.1)
    far = pd.concat([_world(4, "car", t1, 10 * t1, np.full_like(t1, 3.0)),            # heading to X=23 at 2.3 s
                     _world(9, "car", t2, 10 * t2 - 6, np.full_like(t2, 3.0))])        # starts at X=17: 6 m off
    assert kinematics.stitch_tracks(far).track_id.nunique() == 2
    other_type = pd.concat([_world(4, "car", t1, 10 * t1, np.full_like(t1, 3.0)),
                            _world(9, "two_wheeler", t2, 10 * t2, np.full_like(t2, 3.0))])
    assert kinematics.stitch_tracks(other_type).track_id.nunique() == 2
    overlapping = pd.concat([_world(4, "pedestrian", t1, np.full_like(t1, 5.0), 1.4 * t1),
                             _world(9, "pedestrian", t1 + 0.5, np.full_like(t1, 5.5), 1.4 * t1)])
    assert kinematics.stitch_tracks(overlapping).track_id.nunique() == 2


def test_stitch_chains_and_matches_one_to_one():
    parts = [(1, 0.0, 1.0), (2, 1.4, 2.4), (3, 2.8, 4.0)]  # one walker, three fragments
    det = pd.concat([_world(i, "pedestrian", np.arange(a, b, 0.1), np.full(len(np.arange(a, b, 0.1)), 5.0),
                            1.4 * np.arange(a, b, 0.1)) for i, a, b in parts])
    out = kinematics.stitch_tracks(det)
    assert out.track_id.unique().tolist() == [1]
