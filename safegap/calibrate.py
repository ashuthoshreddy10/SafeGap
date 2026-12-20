"""Site calibration: image pixels <-> ground-plane metres.

A site file (JSON) holds:
  image_points:  [[x, y], ...]   pixel clicks on the first frame (>= 4)
  world_points:  [[X, Y], ...]   the same points in metres, in a local frame you
                                  define with a tape (e.g. kerb corner = (0, 0))
  conflict_zone: [[x, y], ...]   pixel polygon where crossings happen
  speed_trap:    [[x, y], ...]   pixel polygon a vehicle drives through
  posted_limit_kmh: int
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


def load_site(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_site(site: dict, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(site, f, indent=2)


def fit_homography(image_points, world_points):
    """Return (H, rmse_m, per_point_error_m). H maps pixels -> metres."""
    img = np.asarray(image_points, dtype=np.float64)
    wld = np.asarray(world_points, dtype=np.float64)
    if len(img) < 4 or len(img) != len(wld):
        raise ValueError("Need at least 4 matching image/world points.")
    if len(np.unique(wld.round(3), axis=0)) < len(wld):  # usually metres not typed yet: every new point starts at (0, 0)
        raise ValueError("Each point needs its own metres: two or more points share the same position. "
                         "Type the tape-measured X and Y of every point in the table, then press Save metres.")
    method = cv2.RANSAC if len(img) > 4 else 0
    H, _ = cv2.findHomography(img, wld, method, 0.5)
    if H is None:
        raise ValueError("Calibration failed: the points may lie on one line. Spread them across the road surface.")
    proj = project(H, img)
    err = np.linalg.norm(proj - wld, axis=1)
    return H, float(np.sqrt(np.mean(err**2))), err


def project(H, pts) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 1, 2)
    if len(pts) == 0:
        return np.zeros((0, 2))
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def site_homography(site: dict):
    return fit_homography(site["image_points"], site["world_points"])


def world_bounds(site: dict, pad: float = 1.0):
    """(xmin, xmax, ymin, ymax) of the calibration points, padded by `pad` x their extent.
    Projections far outside it (e.g. near the horizon) are unreliable and get dropped."""
    w = np.asarray(site["world_points"], dtype=np.float64)
    lo, hi = w.min(0), w.max(0)
    ext = np.maximum(hi - lo, 1.0) * pad
    return lo[0] - ext[0], hi[0] + ext[0], lo[1] - ext[1], hi[1] + ext[1]


def polygon_world(site: dict, key: str, H) -> np.ndarray | None:
    poly = site.get(key)
    if not poly or len(poly) < 3:
        return None
    return project(H, poly)


def inside(poly: np.ndarray | None, xy: np.ndarray) -> np.ndarray:
    """Boolean mask of points inside a polygon (all True if no polygon)."""
    xy = np.asarray(xy, dtype=np.float64)
    if poly is None:
        return np.ones(len(xy), dtype=bool)
    from matplotlib.path import Path as MplPath

    return MplPath(poly).contains_points(xy)
