"""Short browser-playable clips around each event, with the two road users boxed."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import pandas as pd

BLUR_SHARE = {"pedestrian": 1.0, "two_wheeler": 0.55}  # fraction of the box, from the top, that is blurred
COLORS = {"first": (0, 165, 255), "second": (0, 0, 255), "other": (180, 180, 180)}


def _ffmpeg():
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def export_clip(video_path, det: pd.DataFrame, event: dict, out_path,
                before_s: float = 2.0, after_s: float = 2.0, blur_people: bool = True,
                max_width: int = 960) -> Path:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened() or not cap.get(cv2.CAP_PROP_FRAME_WIDTH):
        cap.release()
        raise IOError(f"Cannot read video {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    start = max(0.0, event["t_event"] - before_s)
    end = event["t_event"] + after_s
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    scale = min(1.0, max_width / w)
    size = (int(w * scale) // 2 * 2, int(h * scale) // 2 * 2)

    window = det[(det["t"] >= start - 0.2) & (det["t"] <= end + 0.2)]
    ids = {event["track_first"]: "first", event["track_second"]: "second"}

    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)  # Windows locks the file while the handle is open
    tmp = Path(tmp)
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    t = start
    while t <= end:
        ok, frame = cap.read()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        near = window.iloc[(window["t"] - t).abs().argsort()[:200]]
        near = near[(near["t"] - t).abs() < 0.11]
        for _, r in near.iterrows():
            x1, y1, x2, y2 = map(int, (r.x1, r.y1, r.x2, r.y2))
            if blur_people and r.group in BLUR_SHARE:
                # whole pedestrian; the top of a two-wheeler box, where the rider's head is
                yb = y1 + int((y2 - y1) * BLUR_SHARE[r.group])
                roi = frame[max(0, y1):max(0, yb), max(0, x1):max(0, x2)]
                if roi.size:
                    k = max(31, (max(roi.shape[:2]) // 3) | 1)  # stronger blur for larger (closer) people
                    frame[max(0, y1):max(0, yb), max(0, x1):max(0, x2)] = cv2.GaussianBlur(roi, (k, k), 0)
            role = ids.get(r.track_id)
            if role:
                cv2.rectangle(frame, (x1, y1), (x2, y2), COLORS[role], 3)
                cv2.putText(frame, f"{r.group} #{r.track_id}", (x1, max(15, y1 - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLORS[role], 2)
        label = f"PET {event['pet_s']:.2f}s  {event['severity']}  t={t:6.1f}s"
        cv2.rectangle(frame, (0, 0), (430, 34), (0, 0, 0), -1)
        cv2.putText(frame, label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        writer.write(cv2.resize(frame, size))
    writer.release(); cap.release()

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Re-encode to H.264 so browsers (and Streamlit) can play it.
    cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-i", str(tmp), "-c:v", "libx264",
           "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
    try:
        subprocess.run(cmd, check=True)
        tmp.unlink(missing_ok=True)
    except Exception:
        tmp.replace(out_path)  # still saved, may not play inline in some browsers
    return out_path
