"""Turn one VisDrone2019-MOT sequence into a SafeGap session + a ground-truth file.

python scripts/visdrone_to_safegap.py --seq <VisDrone>/sequences/uav0000137_00458_v \
    --ann <VisDrone>/annotations/uav0000137_00458_v.txt --site vd_137 --fps 30

Writes data/sites/<site>/s1/video.mp4 and data/sites/<site>/gt.csv with columns
frame,id,x,y,type (frame 0-based like SafeGap's detections; x,y = box bottom centre).
Run eval_vs_gt.py with --cols frame,id,x,y,type --header --gt-point foot.

VisDrone drones drift slowly, so every frame is registered to frame 0 (ORB features +
RANSAC homography, i.e. the road plane) and the labels are moved with it: the output
behaves like a fixed camera, which the pixel->metre homography needs.

VisDrone annotation columns: frame,id,left,top,w,h,score,category,truncation,occlusion.
Categories: 0 ignored, 1 pedestrian, 2 people (sitting/riding), 3 bicycle, 4 car, 5 van,
6 truck, 7 tricycle, 8 awning-tricycle, 9 bus, 10 motor, 11 others.
"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1]))

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from safegap.clips import _ffmpeg

# canonical SafeGap group names. Category 2 "people" (sitting/riding humans) is left out: riders
# would be counted twice, once with their two-wheeler.
CATS = {1: "pedestrian", 3: "two_wheeler", 4: "car", 5: "car", 6: "heavy",
        7: "auto", 8: "auto", 9: "heavy", 10: "two_wheeler"}

ap = argparse.ArgumentParser()
ap.add_argument("--seq", required=True, help="folder of numbered JPG frames")
ap.add_argument("--ann", required=True, help="VisDrone MOT annotation .txt")
ap.add_argument("--site", required=True)
ap.add_argument("--session", default="s1")
ap.add_argument("--fps", type=float, default=30.0, help="frame rate to encode the frames at")
ap.add_argument("--max-width", type=int, default=1920, help="downscale wider frames to this width")
ap.add_argument("--no-stabilize", action="store_true")
ap.add_argument("--data", default="data/sites")
a = ap.parse_args()

sess = Path(a.data) / a.site / a.session
sess.mkdir(parents=True, exist_ok=True)
frames = sorted(Path(a.seq).glob("*.jpg"))
assert frames, f"no frames in {a.seq}"
first = int(frames[0].stem)

f0 = cv2.imread(str(frames[0]))
s = min(1.0, a.max_width / f0.shape[1])
W, H = int(f0.shape[1] * s) // 2 * 2, int(f0.shape[0] * s) // 2 * 2
S = np.diag([W / f0.shape[1], H / f0.shape[0], 1.0])  # original px -> output px

orb = cv2.ORB_create(4000)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
feat = 960 / f0.shape[1]  # match features on a ~960 px copy for speed
F = np.diag([feat, feat, 1.0])


def keypoints(img):
    g = cv2.cvtColor(cv2.resize(img, None, fx=feat, fy=feat), cv2.COLOR_BGR2GRAY)
    return orb.detectAndCompute(g, None)


k0, d0 = keypoints(f0)
ff = subprocess.Popen([_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                       "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                       "-crf", "20", "-pix_fmt", "yuv420p", str(sess / "video.mp4")], stdin=subprocess.PIPE)
Hs, inliers, prev = {}, [], np.eye(3)
for i, fp in enumerate(frames):
    img = cv2.imread(str(fp))
    Hf = np.eye(3)
    if not a.no_stabilize and i > 0:
        k, d = keypoints(img)
        m = bf.match(d, d0) if d is not None else []
        if len(m) >= 20:
            p = np.float32([k[x.queryIdx].pt for x in m]); q = np.float32([k0[x.trainIdx].pt for x in m])
            Hm, mask = cv2.findHomography(p, q, cv2.RANSAC, 2.0)
            if Hm is not None and mask.sum() >= 30:
                Hf = np.linalg.inv(F) @ Hm @ F; inliers.append(int(mask.sum()))
            else:
                Hf = prev
        else:
            Hf = prev
    prev = Hf
    Ho = S @ Hf  # frame i (original px) -> frame 0 (output px)
    Hs[int(fp.stem) - first] = Ho
    ff.stdin.write(cv2.warpPerspective(img, Ho, (W, H)).tobytes())
ff.stdin.close(); ff.wait()

ann = pd.read_csv(a.ann, header=None).iloc[:, :8]
ann.columns = ["frame", "id", "left", "top", "w", "h", "score", "cat"]
ann = ann[ann.cat.isin(CATS)].copy()
ann["frame"] -= first
pts = np.c_[ann.left + ann.w / 2, ann.top + ann.h, np.ones(len(ann))]
out = np.array([Hs[f] @ p for f, p in zip(ann.frame, pts)])
gt = pd.DataFrame({"frame": ann.frame.values, "id": ann.id.values,
                   "x": out[:, 0] / out[:, 2], "y": out[:, 1] / out[:, 2], "type": ann.cat.map(CATS).values})
gt = gt[gt.x.between(0, W) & gt.y.between(0, H)]
gt.to_csv(Path(a.data) / a.site / "gt.csv", index=False)
(sess / "session.json").write_text(json.dumps({
    "phase": "baseline", "condition": "day", "source": f"VisDrone2019-MOT val {Path(a.seq).name}",
    "stabilized": not a.no_stabilize, "fps_assumed": a.fps}))
print(f"{len(frames)} frames -> {sess / 'video.mp4'} ({W}x{H}); median ORB inliers "
      f"{int(np.median(inliers)) if inliers else '-'}; {len(gt)} labels, {gt.id.nunique()} tracks: "
      f"{gt.groupby('type').id.nunique().to_dict()}")
