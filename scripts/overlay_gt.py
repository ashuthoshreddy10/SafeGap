"""Alignment check: draw annotated points for one frame on that video frame.

If the dots don't sit on the road users, frame numbering, fps or columns are wrong.
python scripts/overlay_gt.py --video data/sites/traf_01/s1/video.mp4 --gt ann.txt \
    --cols frame,id,x,y,type --frame 300 --png overlay.png
"""
import argparse

import cv2
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--gt", required=True)
ap.add_argument("--cols", default="frame,id,x,y,type")
ap.add_argument("--delim", default=",")
ap.add_argument("--header", action="store_true")
ap.add_argument("--frame", type=int, default=None, help="video frame index; default = first annotated frame")
ap.add_argument("--frame-offset", type=int, default=0, help="added to annotation frame numbers")
ap.add_argument("--png", default="overlay.png")
a = ap.parse_args()

cols = a.cols.split(",")
gt = pd.read_csv(a.gt, sep=a.delim, header=0 if a.header else None, engine="python").iloc[:, :len(cols)]
gt.columns = cols
gt["frame"] = gt["frame"].astype(int) + a.frame_offset
f = a.frame if a.frame is not None else int(gt["frame"].min())
cap = cv2.VideoCapture(a.video)
cap.set(cv2.CAP_PROP_POS_FRAMES, f)
ok, img = cap.read()
assert ok, f"cannot read frame {f}"
rows = gt[gt.frame == f]
for _, r in rows.iterrows():
    x, y = int(float(r.x)), int(float(r.y))
    cv2.circle(img, (x, y), 6, (0, 0, 255), -1)
    cv2.putText(img, f"{r.id}:{r.type}", (x + 6, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
cv2.imwrite(a.png, img)
print(f"frame {f}: {len(rows)} annotated agents -> {a.png}")
