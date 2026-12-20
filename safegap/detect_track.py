"""Detection + tracking -> detections table (one row per box per sampled frame).

Vehicles: UVH-26 YOLOv11 weights (India-specific classes).
Pedestrians: COCO YOLO11 `person` class (UVH-26 has no pedestrian class).
Each model keeps its own ByteTrack state; person IDs are offset so they never clash.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import cv2
import pandas as pd

from .classes import to_group

PERSON_ID_OFFSET = 1_000_000
COLUMNS = ["frame", "t", "track_id", "raw_class", "group", "conf", "x1", "y1", "x2", "y2", "foot_x", "foot_y"]
COCO_VEHICLE_IDS = [1, 2, 3, 5, 7]  # bicycle, car, motorcycle, bus, truck


def _boxes_to_rows(result, frame_idx, t, id_offset, rows):
    boxes = result.boxes
    if boxes is None or boxes.id is None:
        return
    names = result.names
    xyxy = boxes.xyxy.cpu().numpy()
    ids = boxes.id.cpu().numpy().astype(int)
    cls = boxes.cls.cpu().numpy().astype(int)
    conf = boxes.conf.cpu().numpy()
    for (x1, y1, x2, y2), tid, c, p in zip(xyxy, ids, cls, conf):
        raw = names[int(c)]
        rows.append(
            {
                "frame": frame_idx,
                "t": t,
                "track_id": int(tid) + id_offset,
                "raw_class": raw,
                "group": to_group(raw),
                "conf": float(p),
                "x1": float(x1), "y1": float(y1), "x2": float(x2), "y2": float(y2),
                # ground contact point = bottom centre of the box
                "foot_x": float((x1 + x2) / 2),
                "foot_y": float(y2),
            }
        )


def run_tracking(
    video_path: str | Path,
    vehicle_weights: str | None,
    person_weights: str = "yolo11s.pt",
    target_fps: float = 10.0,
    imgsz: int = 960,
    conf: float = 0.25,
    device: str | None = None,
    progress: Callable[[float], None] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Returns (detections, video_meta)."""
    from ultralytics import YOLO  # imported lazily so the rest of the code works without it

    person_model = YOLO(person_weights)
    if vehicle_weights and Path(vehicle_weights).exists():
        vehicle_model = YOLO(vehicle_weights)
        vehicle_classes = None
    else:
        # Fallback: COCO vehicles from the person model's weights (worse on Indian classes).
        vehicle_model = YOLO(person_weights)
        vehicle_classes = COCO_VEHICLE_IDS

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise IOError(f"Cannot open video {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, round(fps / target_fps))

    common = dict(persist=True, tracker="bytetrack.yaml", conf=conf, imgsz=imgsz, verbose=False)
    if device:
        common["device"] = device

    rows: list[dict] = []
    idx = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            t = idx / fps
            rv = vehicle_model.track(frame, classes=vehicle_classes, **common)[0]
            _boxes_to_rows(rv, idx, t, 0, rows)
            rp = person_model.track(frame, classes=[0], **common)[0]
            _boxes_to_rows(rp, idx, t, PERSON_ID_OFFSET, rows)
            if progress and n_frames:
                progress(min(1.0, idx / n_frames))
        idx += 1
    cap.release()

    meta = {
        "fps": fps,
        "frames": idx,
        "duration_s": idx / fps,
        "width": width,
        "height": height,
        "sample_step": step,
        "vehicle_model": vehicle_weights if vehicle_classes is None else f"COCO fallback ({person_weights})",
        "person_model": person_weights,
    }
    return pd.DataFrame(rows, columns=COLUMNS), meta
