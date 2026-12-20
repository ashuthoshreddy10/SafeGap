"""Build the landing page's media from the bundled Cuttack sample, so everything shown is reproducible.

    python scripts/make_landing_media.py

Writes static/landing/:
  hero_loop.mp4 / hero_poster.jpg  10 s of the real sample video with SafeGap's own tracks, speeds, conflict
                                   zone and the critical near-miss at 26.7 s drawn on. People are blurred
                                   (pedestrians fully, the top of two-wheeler boxes) exactly as in review clips.
  site_card.webp                   a crop of the app screenshot in docs/img (regenerate that first if the UI changed).
  review_clip.jpg                  the critical event's moment, cut from its own (blurred) review clip.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from safegap.clips import BLUR_SHARE, _ffmpeg  # noqa: E402

SITE = ROOT / "data/sites/sample_cuttack"
SESS = SITE / "part2_second_half"
OUT = ROOT / "static/landing"
T0, T1 = 19.6, 29.6           # the loop: ~7 s of traffic, the near-miss at 26.72 s, then 3 s holding the result
WIDTH = 960
CROP_Y = 170                  # drop the sky: a cinematic strip of the junction

# group colours (BGR); the near-miss pair turns red
GROUP_BGR = {"pedestrian": (0, 180, 244), "two_wheeler": (197, 209, 79), "car": (247, 162, 122),
             "auto": (250, 139, 167), "heavy": (184, 163, 148)}
SHORT = {"pedestrian": "PED", "two_wheeler": "2W", "car": "CAR", "auto": "AUTO", "heavy": "BUS/TRUCK"}
RED = (38, 38, 220)
AMBER = (0, 180, 244)
FONT = cv2.FONT_HERSHEY_DUPLEX


def corner_box(img, x1, y1, x2, y2, col, t=2):
    """Corner brackets instead of a full rectangle: reads as 'tracked' without hiding the road user."""
    L = max(6, int(min(x2 - x1, y2 - y1) * 0.28))
    for (xa, ya, dx, dy) in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
        cv2.line(img, (xa, ya), (xa + dx * L, ya), col, t, cv2.LINE_AA)
        cv2.line(img, (xa, ya), (xa, ya + dy * L), col, t, cv2.LINE_AA)


def chip(img, x, y, text, bg, fg=(255, 255, 255), scale=0.42):
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, 1)
    x = int(min(max(x, 2), img.shape[1] - tw - 12)); y = int(max(y, th + 8))
    cv2.rectangle(img, (x, y - th - 7), (x + tw + 10, y + 3), bg, -1, cv2.LINE_AA)
    cv2.putText(img, text, (x + 5, y - 2), FONT, scale, fg, 1, cv2.LINE_AA)


def interp_boxes(df, t):
    """Boxes of every track at time t, linearly interpolated between the 12.5 Hz detection samples."""
    out = []
    for tid, g in df.groupby("track_id"):
        if not (g.t.iloc[0] - 0.05 <= t <= g.t.iloc[-1] + 0.05):
            continue
        i = np.searchsorted(g.t.values, t)
        if i == 0 or i >= len(g):
            r = g.iloc[min(i, len(g) - 1)]
            out.append((tid, r, r.x1, r.y1, r.x2, r.y2)); continue
        a, b = g.iloc[i - 1], g.iloc[i]
        w = (t - a.t) / max(b.t - a.t, 1e-6)
        if b.t - a.t > 0.5:  # a gap: do not slide a box across it
            continue
        box = [a[k] + w * (b[k] - a[k]) for k in ("x1", "y1", "x2", "y2")]
        out.append((tid, b if w > .5 else a, *box))
    return out


def render():
    meta = json.loads((SESS / "out/video_meta.json").read_text())
    site = json.loads((SITE / "site.json").read_text())
    traj = pd.read_csv(SESS / "out/trajectories.csv")
    raw = pd.read_csv(SESS / "out/detections.csv")          # every person box, riders included, for blurring
    ev = pd.read_csv(SESS / "out/events.csv")
    e = ev[(ev.severity == "critical") & (ev.t_event.between(T0, T1))].iloc[0]
    pair = {int(e.track_first), int(e.track_second)}

    traj = traj[traj.t.between(T0 - 1.5, T1 + 0.2)].sort_values(["track_id", "t"])
    raw = raw[raw.t.between(T0 - 0.2, T1 + 0.2) & raw.group.isin(BLUR_SHARE)].sort_values(["track_id", "t"])
    trails = {tid: g[["t", "foot_x", "foot_y"]].values for tid, g in traj.groupby("track_id")}

    cap = cv2.VideoCapture(str(SESS / "video.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS) or meta["fps"]
    cap.set(cv2.CAP_PROP_POS_MSEC, T0 * 1000)
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    s = WIDTH / W
    size = (WIDTH, int((H - CROP_Y) * s) // 2 * 2)
    P = lambda x, y: (int(x * s), int((y - CROP_Y) * s))  # noqa: E731  full-frame pixels -> output pixels
    zone = np.array([P(x, y) for x, y in site["conflict_zone"]], np.int32)

    tmpdir = Path(tempfile.mkdtemp())
    raw_path = tmpdir / "raw.mp4"
    vw = cv2.VideoWriter(str(raw_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    poster = None
    n = int((T1 - T0) * fps)
    for k in range(n):
        ok, frame = cap.read()
        if not ok:
            break
        t = T0 + k / fps
        # privacy first, on the full-resolution frame
        for _, r, x1, y1, x2, y2 in interp_boxes(raw, t):
            yb = y1 + (y2 - y1) * BLUR_SHARE[r.group]
            xa, ya, xb, yb2 = max(0, int(x1)), max(0, int(y1)), max(0, int(x2)), max(0, int(yb))
            roi = frame[ya:yb2, xa:xb]
            if roi.size:
                kk = max(15, (max(roi.shape[:2]) // 2) * 2 + 1)
                frame[ya:yb2, xa:xb] = cv2.GaussianBlur(roi, (kk, kk), 0)
        img = cv2.resize(frame[CROP_Y:], size, interpolation=cv2.INTER_AREA)
        # grade the footage down so the overlay carries the eye
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] *= 0.72; hsv[..., 2] *= 0.78
        img = cv2.cvtColor(hsv.clip(0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)

        lay = img.copy()
        cv2.fillPoly(lay, [zone], AMBER)
        img = cv2.addWeighted(lay, 0.10, img, 0.90, 0)
        cv2.polylines(img, [zone], True, AMBER, 2, cv2.LINE_AA)
        chip(img, zone[:, 0].min() + 4, zone[:, 1].min() - 6, "CONFLICT ZONE", (0, 130, 180), scale=0.38)

        hot = e.t_event - 1.6 <= t
        labels = []
        for tid, r, x1, y1, x2, y2 in interp_boxes(traj, t):
            col = RED if (tid in pair and hot) else GROUP_BGR.get(r.group, (200, 200, 200))
            tr = trails.get(tid)
            if tr is not None:
                pts = tr[(tr[:, 0] <= t) & (tr[:, 0] >= t - 1.4)]
                for j in range(1, len(pts)):
                    a = (j / len(pts))
                    p1 = P(*pts[j - 1, 1:]); p2 = P(*pts[j, 1:])
                    cv2.line(img, p1, p2, tuple(int(c * a + 30 * (1 - a)) for c in col), 2, cv2.LINE_AA)
            bx = [*P(x1, y1), *P(x2, y2)]
            if (bx[2] - bx[0] > 0.22 * size[0] or bx[3] - bx[1] > 0.3 * size[1]) and tid not in pair:
                continue  # half-out-of-frame giants: clutter, not information
            is_pair = tid in pair and hot
            corner_box(img, *bx, col, 3 if is_pair else 2)
            moving = r.group != "pedestrian" and r.speed_kmh >= 8
            if is_pair or moving:
                label = SHORT.get(r.group, r.group.upper())
                if r.group != "pedestrian" and r.speed_kmh >= 4:
                    label += f" {r.speed_kmh:.0f} km/h"
                labels.append((is_pair, bx[0], bx[1] - 4, label, RED if is_pair else (35, 38, 40)))
        # labels last, pair first, and never two on top of each other
        placed = []
        for is_pair, lx, ly, label, bg in sorted(labels, key=lambda v: not v[0]):
            if any(abs(lx - px) < 70 and abs(ly - py) < 16 for px, py in placed):
                continue
            placed.append((lx, ly)); chip(img, lx, ly, label, bg, scale=0.38)

        # the near-miss: a ring that rings out from the shared spot, then the verdict card stays
        cx, cy = P(e.img_x, e.img_y)
        if t >= e.t_event:
            age = t - e.t_event
            for ph in (0.0, 0.5):
                a = (age - ph) % 1.2
                if age >= ph:
                    rr = int(10 + a * 55); al = max(0.0, 1 - a / 1.2)
                    ov = img.copy(); cv2.circle(ov, (cx, cy), rr, RED, 3, cv2.LINE_AA)
                    img = cv2.addWeighted(ov, al, img, 1 - al, 0)
            cv2.circle(img, (cx, cy), 7, RED, -1, cv2.LINE_AA); cv2.circle(img, (cx, cy), 7, (255, 255, 255), 2, cv2.LINE_AA)
            k_in = min(1.0, age / 0.35)
            x0 = 18; y0 = 18 + int((1 - k_in) * -20)
            ov = img.copy()
            cv2.rectangle(ov, (x0, y0), (x0 + 300, y0 + 88), (24, 22, 20), -1)
            img = cv2.addWeighted(ov, 0.88 * k_in, img, 1 - 0.88 * k_in, 0)
            cv2.rectangle(img, (x0, y0), (x0 + 6, y0 + 88), RED, -1)
            cv2.putText(img, "NEAR-MISS  |  CRITICAL", (x0 + 18, y0 + 26), FONT, 0.5, (120, 130, 245), 1, cv2.LINE_AA)
            big = f"PET {e.pet_s:.2f} s"
            cv2.putText(img, big, (x0 + 18, y0 + 60), FONT, 0.95, (255, 255, 255), 1, cv2.LINE_AA)
            bw = cv2.getTextSize(big, FONT, 0.95, 1)[0][0]
            cv2.putText(img, f"closing {e.rel_speed_kmh:.0f} km/h", (x0 + 30 + bw, y0 + 58), FONT, 0.5, (210, 215, 220), 1, cv2.LINE_AA)
            cv2.putText(img, f"{e.group_first.replace('_', '-')} then {e.group_second}", (x0 + 18, y0 + 80), FONT, 0.42,
                        (170, 178, 186), 1, cv2.LINE_AA)
        cv2.putText(img, f"t = {t:5.1f} s", (size[0] - 112, size[1] - 14), FONT, 0.45, (220, 225, 228), 1, cv2.LINE_AA)
        vw.write(img)
        if poster is None and t >= e.t_event + 1.0:
            poster = img.copy()
    vw.release(); cap.release()

    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(raw_path), "-c:v", "libx264", "-preset", "slow",
                    "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(OUT / "hero_loop.mp4")],
                   check=True)
    cv2.imwrite(str(OUT / "hero_poster.jpg"), poster, [cv2.IMWRITE_JPEG_QUALITY, 86])
    shutil.rmtree(tmpdir, ignore_errors=True)
    print("hero_loop.mp4", (OUT / "hero_loop.mp4").stat().st_size // 1024, "KB")


def screenshots():
    """A crop of the README site-card screenshot (2x capture) for the product section."""
    from PIL import Image

    crops = {"site_card": ((745, 700, 2735, 2440), ROOT / "docs/img/site_card.png")}
    for name, (box, src) in crops.items():
        if not src.exists():
            continue
        im = Image.open(src).convert("RGB").crop(box)
        im.thumbnail((1400, 1400))
        im.save(OUT / f"{name}.webp", quality=84, method=6)
        print(f"{name}.webp", (OUT / f"{name}.webp").stat().st_size // 1024, "KB")


def review_frame():
    """The moment of the critical event, cut from its own review clip (people already blurred there)."""
    clip = SESS / "out/clips/event_0003.mp4"   # event 3: two-wheeler then pedestrian, PET 0.32 s, closing 22 km/h
    cap = cv2.VideoCapture(str(clip))
    cap.set(cv2.CAP_PROP_POS_MSEC, 1900)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return
    k = frame.shape[1] / 1080                    # clips are scaled to 960 wide; events are in video pixels
    ev = pd.read_csv(SESS / "out/events.csv").set_index("event_id").loc[3]
    cx, cy, w, h = int(ev.img_x * k), int(ev.img_y * k), 440, 330
    x0 = min(max(cx - w // 2, 0), frame.shape[1] - w)
    y0 = min(max(cy - int(h * .62), 0), frame.shape[0] - h)
    crop = cv2.resize(frame[y0:y0 + h, x0:x0 + w], (w * 2, h * 2), interpolation=cv2.INTER_LANCZOS4)
    cv2.imwrite(str(OUT / "review_clip.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 82])
    print("review_clip.jpg", (OUT / "review_clip.jpg").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    render()
    screenshots()
    review_frame()
