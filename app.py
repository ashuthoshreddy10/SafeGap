"""SafeGap Streamlit app: sessions -> calibrate -> process -> review -> site card -> compare.

streamlit run app.py
Data layout: data/sites/<site>/site.json and data/sites/<site>/<session>/{video.mp4, out/}
"""
from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from safegap import calibrate, landing, ssm
from safegap.pipeline import read_review, pair_key, run as run_pipeline

DATA = Path("data/sites")
DATA.mkdir(parents=True, exist_ok=True)
st.set_page_config(page_title="SafeGap", page_icon="static/brand/mark.svg", layout="wide")


# ------------------------------------------------------------ helpers
def sites():
    return sorted(p.name for p in DATA.iterdir() if p.is_dir())


def sessions(site):
    # a session with results but no video (fresh clone of the sample site) still opens
    return sorted(p.name for p in (DATA / site).iterdir()
                  if p.is_dir() and ((p / "video.mp4").exists() or (p / "out" / "summary.json").exists()))


MIN_MOVEMENTS = 30  # below this a per-1,000 rate swings by hundreds with one event
SEV_RGB = {"critical": (220, 38, 38), "serious": (249, 115, 22), "potential": (234, 179, 8),
           "low_speed": (122, 130, 121)}  # grey: recorded, never counted


def frame_of(site, sess):
    """First frame of the session video, or the frame saved by the pipeline if the video is absent."""
    v = DATA / site / sess / "video.mp4"
    if v.exists():
        return first_frame(str(v))
    f = DATA / site / sess / "out" / "frame.jpg"
    return cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2RGB) if f.exists() else None


def site_file(site):
    return DATA / site / "site.json"


def load_site(site):
    f = site_file(site)
    if f.exists():
        return calibrate.load_site(f)
    return {"name": site, "image_points": [], "world_points": [], "conflict_zone": [],
            "speed_trap": [], "posted_limit_kmh": 50}


@st.cache_data
def first_frame(video_path: str, t_s: float = 1.0):
    cap = cv2.VideoCapture(video_path)
    cap.set(cv2.CAP_PROP_POS_MSEC, t_s * 1000)
    ok, frame = cap.read()
    cap.release()
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) if ok else None


def draw_overlay(img, site):
    img = img.copy()
    for i, (x, y) in enumerate(site.get("image_points", [])):
        cv2.circle(img, (int(x), int(y)), 8, (255, 220, 0), -1)
        cv2.putText(img, str(i + 1), (int(x) + 10, int(y) - 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 220, 0), 2)
    for key, col in (("conflict_zone", (255, 60, 60)), ("speed_trap", (60, 200, 255))):
        pts = site.get(key) or []
        if len(pts) >= 2:
            cv2.polylines(img, [np.array(pts, np.int32)], len(pts) >= 3, col, 3)
    return img


def out_dir(site, sess):
    return DATA / site / sess / "out"


def read_events(site, sess):
    o = out_dir(site, sess)
    if not (o / "events.csv").exists():
        return None, None
    ev = pd.read_csv(o / "events.csv")
    if "clip" in ev:  # results written on Windows store clips\\event_0001.mp4
        ev["clip"] = ev["clip"].fillna("").astype(str).str.replace("\\", "/", regex=False)
    ev = ev.assign(pair=pair_key(ev)).merge(read_review(o, ev), on="pair", how="left")
    ev["decision"] = ev["decision"].fillna("pending")
    if "rel_speed_kmh" not in ev:  # results from SafeGap v1 (PET-only grading)
        ev["rel_speed_kmh"] = np.nan
    return ev, json.loads((o / "summary.json").read_text())


def counted(ev):
    """Events that count as conflicts (low-speed interactions are kept for transparency only)."""
    return ev[ev["severity"].isin(ssm.SEVERITIES)]


def exposure_of(site, sess, summary):
    """Movements of road users through the conflict zone; recomputed for results made before v2."""
    if "exposure_movements" in summary:
        return summary["exposure_movements"]
    f = out_dir(site, sess) / "trajectories.csv"
    if not f.exists():
        return {}
    s = load_site(site)
    H, _, _ = calibrate.site_homography(s)
    return ssm.exposure(pd.read_csv(f), calibrate.polygon_world(s, "conflict_zone", H))


CSS = """<style>
@property --n {syntax: '<integer>'; initial-value: 0; inherits: false;}
:root {--ease: cubic-bezier(.16, 1, .3, 1); --asphalt: #25282B; --stone: #FFFFFF; --cap: #F4B400; --sign: #0A6B4C;}

/* one orchestrated entrance: the milestone is planted, its cap is painted, the lane line is drawn,
   then the page's blocks rise in order */
.ms-row {display: flex; flex-wrap: wrap; align-items: flex-end; gap: .5rem 1.75rem; margin: 0 0 .9rem;}
.ms {display: inline-flex; flex-direction: column; min-width: 11rem; background: var(--stone);
     border: 2px solid var(--asphalt); border-radius: 3rem 3rem .3rem .3rem; overflow: hidden; text-align: center;
     box-shadow: 0 10px 0 -6px rgba(37, 40, 43, .18); animation: plant .8s var(--ease) both;}
.ms-cap {color: var(--asphalt); font-weight: 800; font-size: .95rem; padding: .7rem 1.75rem .3rem;
         background: linear-gradient(var(--cap), var(--cap)) no-repeat left / 0% 100%;
         animation: paint .7s .2s var(--ease) forwards;}
.ms-cap span, .ms-body {animation: fade .5s .45s both;}
.ms-body {color: var(--asphalt); font-weight: 800; font-size: 1.9rem; line-height: 1.1; letter-spacing: -.015em;
          padding: .45rem 1.75rem .65rem;}
.ms-note {max-width: 62ch; color: #535A52; font-size: 1rem; line-height: 1.5; margin: 0 0 .5rem; animation: fade .6s .55s both;}
.lane {height: 4px; margin: 0 0 1.6rem; border-radius: 2px;
       background: repeating-linear-gradient(90deg, var(--asphalt) 0 34px, transparent 34px 56px);
       animation: draw 1.3s .35s var(--ease) both;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > * {animation: rise .7s var(--ease) both;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(3) {animation-delay: 0.50s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(4) {animation-delay: 0.57s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(5) {animation-delay: 0.64s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(6) {animation-delay: 0.71s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(7) {animation-delay: 0.78s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(8) {animation-delay: 0.85s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(9) {animation-delay: 0.92s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(10) {animation-delay: 0.99s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(11) {animation-delay: 1.06s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(12) {animation-delay: 1.13s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(13) {animation-delay: 1.20s;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :nth-child(14) {animation-delay: 1.27s;}

@keyframes plant {from {transform: translateY(22px) scale(.97); opacity: 0;}}
@keyframes paint {to {background-size: 100% 100%;}}
@keyframes fade {from {opacity: 0;}}
@keyframes draw {from {clip-path: inset(0 100% 0 0);}}
@keyframes rise {from {transform: translateY(14px); opacity: 0;}}
@keyframes count {from {--n: 0;}}
@keyframes grow {from {transform: scaleX(0);}}
@keyframes drop {from {transform: scale(0); opacity: 0;}}
@keyframes ping {from {transform: scale(1); opacity: .85;} to {transform: scale(2.8); opacity: 0;}}

/* stat plates: white sign plates on the concrete page */
.plates {display: grid; grid-template-columns: repeat(auto-fit, minmax(8.75rem, 1fr)); gap: .9rem; margin: .2rem 0 .6rem;}
.plate {background: var(--stone); border: 2px solid var(--asphalt); border-radius: .55rem; padding: .85rem 1rem .9rem;
        transition: transform .25s var(--ease), box-shadow .25s var(--ease);}
.plate:hover {transform: translateY(-3px); box-shadow: 0 8px 0 -3px rgba(37, 40, 43, .16);}
.plate-label {font-size: .9rem; color: #535A52; display: flex; align-items: center; gap: .45rem;}
.plate-val {font-size: 2.5rem; font-weight: 800; line-height: 1.05; letter-spacing: -.02em; margin: .3rem 0 .15rem;
            font-variant-numeric: tabular-nums;}
.plate-val .cnt {--n: var(--to); counter-reset: n var(--n); animation: count 1.5s .6s var(--ease) both;}
.plate-val .cnt::after {content: counter(n) attr(data-suffix);}
.plate-sub {font-size: .85rem; color: #535A52;}
.dot {width: .65rem; height: .65rem; border-radius: 50%; flex: none;}
.gauge {position: relative; height: 6px; margin-top: .6rem; background: #E3E6E1; border-radius: 3px;}
.gauge i {position: absolute; inset: 0 auto 0 0; border-radius: 3px; transform-origin: left; animation: grow 1.4s .7s var(--ease) both;}
.gauge b {position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--asphalt);}
.pill {display: inline-block; padding: .15rem .7rem .1rem; border-radius: 1rem; color: #fff; font-weight: 700; font-size: .9rem;}

/* event map: an SVG over the site frame; every dot is a near-miss, critical ones keep pulsing */
.emap {width: 100%; height: auto; display: block; border-radius: .55rem; border: 2px solid var(--asphalt);}
.emap .ev {transform-box: fill-box; transform-origin: center; animation: drop .55s var(--d) cubic-bezier(.34, 1.56, .64, 1) both;}
.emap .ring {transform-box: fill-box; transform-origin: center; animation: ping 1.9s var(--d) ease-out infinite;}
.emap .ev:hover circle {stroke-width: 6;}

/* controls answer the hand */
.stButton button, .stDownloadButton button {transition: transform .18s var(--ease), box-shadow .18s var(--ease);}
.stButton button:hover, .stDownloadButton button:hover {transform: translateY(-2px); box-shadow: 0 6px 0 -2px rgba(37, 40, 43, .2);}
.stButton button:active, .stDownloadButton button:active {transform: translateY(1px); box-shadow: none;}

@media (max-width: 640px) {.ms-body {font-size: 1.45rem;} .plate-val {font-size: 2rem;}}
@media (prefers-reduced-motion: reduce) {*, *::before, *::after {animation: none !important; transition: none !important;}
  .ms-cap {background-size: 100% 100%;}}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)
SEV_HEX = {k: "#%02X%02X%02X" % v for k, v in SEV_RGB.items()}


def head(n, title, note):
    """Page title as a milestone: the step number in the cap, the page name on the stone."""
    st.markdown(f'<div class="ms-row"><div class="ms"><div class="ms-cap"><span>Step {n} of 6</span></div>'
                f'<div class="ms-body">{html.escape(title)}</div></div>'
                f'<p class="ms-note">{html.escape(note)}</p></div><div class="lane"></div>', unsafe_allow_html=True)


def plate(label, shown, sub="", count=None, suffix="", color=None, fill=None, mark=None, bar=None):
    """One stat plate. `count` animates an integer up to its value; `fill`/`mark` (0-1) draw a gauge."""
    dot = f'<span class="dot" style="color:{color};background:{color}"></span>' if color else ""
    val = (f'<span class="cnt" style="--to:{count}" data-suffix="{suffix}" aria-hidden="true"></span>'
           f'<span style="position:absolute;left:-9999px">{html.escape(shown)}</span>') if count is not None else html.escape(shown)
    g = ""
    if fill is not None:
        g = (f'<div class="gauge"><i style="width:{min(max(fill, 0), 1) * 100:.1f}%;background:{bar or color or "#0A6B4C"}"></i>'
             + (f'<b style="left:{mark * 100:.1f}%"></b>' if mark is not None else "") + "</div>")
    return (f'<div class="plate"><div class="plate-label">{dot}{html.escape(label)}</div>'
            f'<div class="plate-val">{val}</div><div class="plate-sub">{html.escape(sub)}</div>{g}</div>')


def plates(*items):
    st.markdown(f'<div class="plates">{"".join(items)}</div>', unsafe_allow_html=True)


def event_map(img, ev):
    """Site frame with each near-miss as a dot; hover a dot for its PET and road users."""
    h, w = img.shape[:2]
    jpg = base64.b64encode(cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])[1]).decode()
    r, dots = max(w, h) / 55, []
    for i, e in enumerate(ev.sort_values("t_event").itertuples()):
        c, d = SEV_HEX[e.severity], f"{0.9 + 0.09 * i:.2f}s"
        ring = (f'<circle class="ring" cx="{e.img_x:.0f}" cy="{e.img_y:.0f}" r="{r:.0f}" fill="none" stroke="{c}" '
                f'stroke-width="{r / 3:.0f}" style="--d:{d}"/>') if e.severity == "critical" else ""
        tip = html.escape(f"{e.severity}: PET {e.pet_s:.2f} s, {e.group_first} then {e.group_second} at {e.t_event:.1f} s")
        dots.append(f'{ring}<g class="ev" style="--d:{d}"><title>{tip}</title><circle cx="{e.img_x:.0f}" cy="{e.img_y:.0f}" '
                    f'r="{r:.0f}" fill="{c}" stroke="#25282B" stroke-width="{r / 4:.0f}"/></g>')
    st.markdown(f'<svg class="emap" viewBox="0 0 {w} {h}" role="img" aria-label="{len(ev)} near-misses marked on the site">'
                f'<image href="data:image/jpeg;base64,{jpg}" width="{w}" height="{h}"/>{"".join(dots)}</svg>',
                unsafe_allow_html=True)


# ------------------------------------------------------------ 1 sessions
def p_sessions():
    need_site()
    head(1, f"Sessions at {site}", "Describe the site, then add one video per recording session (before/after, day/dusk).")
    s = load_site(site)
    c1, c2, c3 = st.columns(3)
    s["road_ref"] = c1.text_input("Road (e.g. NH-65 km 12)", s.get("road_ref", ""))
    s["lat"] = c2.number_input("Latitude", value=float(s.get("lat", 17.385)), format="%.6f")
    s["lon"] = c3.number_input("Longitude", value=float(s.get("lon", 78.4867)), format="%.6f")
    s["posted_limit_kmh"] = st.number_input("Posted speed limit (km/h)", 10, 120, int(s.get("posted_limit_kmh", 50)))
    if st.button("Save site details"):
        calibrate.save_site(s, site_file(site)); st.success("Saved")

    st.subheader("Add a session")
    name = st.text_input("Session name", "before_day1")
    phase = st.selectbox("Phase", ["before", "after", "baseline"])
    cond = st.selectbox("Condition", ["day", "dusk", "night", "rain"])
    up = st.file_uploader("Video (MP4)", type=["mp4", "mov"])
    if up and st.button("Upload"):
        d = DATA / site / name
        if not re.fullmatch(r"\w+", name, re.ASCII):  # the name becomes a folder name
            st.error("Use letters, digits and _ only in the session name.")
        elif d.exists():  # its cached detections belong to the old video
            st.error(f"Session {name} already exists. Choose a new name.")
        else:
            d.mkdir(parents=True)
            (d / "video.mp4").write_bytes(up.getbuffer())
            (d / "session.json").write_text(json.dumps({"phase": phase, "condition": cond}))
            st.success("Uploaded"); st.rerun()
    if sess_list:
        st.write(pd.DataFrame([{"session": x, **json.loads((DATA / site / x / "session.json").read_text())}
                               if (DATA / site / x / "session.json").exists() else {"session": x}
                               for x in sess_list]))

# ------------------------------------------------------------ 2 calibrate
def p_calibrate():
    need_site()
    head(2, "Calibrate the road", "Click ground points with known positions so pixels become metres; then outline the crossing (conflict zone) and a 15-25 m speed trap.")
    if not sess:
        st.warning("Upload a session first."); st.stop()
    s = load_site(site)
    img = frame_of(site, sess)
    if img is None:
        st.error("Could not read the video."); st.stop()
    from streamlit_image_coordinates import streamlit_image_coordinates

    mode = st.radio("Click mode", ["Calibration point", "Conflict zone vertex", "Speed trap vertex"], horizontal=True)
    click = streamlit_image_coordinates(draw_overlay(img, s), width="stretch", cursor="crosshair", key=f"img_{mode}_{len(s['image_points'])}_{len(s['conflict_zone'])}_{len(s['speed_trap'])}")
    if click:
        scale = img.shape[1] / click["width"]  # image is stretched to the column; map back to video pixels
        pt = [round(click["x"] * scale, 1), round(click["y"] * scale, 1)]
        key = {"Calibration point": "image_points", "Conflict zone vertex": "conflict_zone", "Speed trap vertex": "speed_trap"}[mode]
        if not s[key] or s[key][-1] != pt:
            s[key].append(pt)
            if key == "image_points":
                s["world_points"].append([0.0, 0.0])
            calibrate.save_site(s, site_file(site)); st.rerun()

    st.subheader("Real-world coordinates (metres) of each calibration point")
    st.caption("Pick one point as (0, 0). X along the road, Y across it. Use your tape measurements.")
    tbl = pd.DataFrame({"px": [p[0] for p in s["image_points"]], "py": [p[1] for p in s["image_points"]],
                        "X_m": [p[0] for p in s["world_points"]], "Y_m": [p[1] for p in s["world_points"]]})
    edited = st.data_editor(tbl, disabled=["px", "py"], num_rows="fixed", width="stretch")
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("Save metres"):
        s["world_points"] = edited[["X_m", "Y_m"]].values.tolist(); calibrate.save_site(s, site_file(site)); st.rerun()
    if c2.button("Undo last calibration point") and s["image_points"]:
        s["image_points"].pop(); s["world_points"].pop(); calibrate.save_site(s, site_file(site)); st.rerun()
    if c3.button("Clear conflict zone"):
        s["conflict_zone"] = []; calibrate.save_site(s, site_file(site)); st.rerun()
    if c4.button("Clear speed trap"):
        s["speed_trap"] = []; calibrate.save_site(s, site_file(site)); st.rerun()
    if len(s["image_points"]) >= 4:
        try:
            _, rmse, err = calibrate.fit_homography(s["image_points"], s["world_points"])
            (st.success if rmse < 0.3 else st.warning)(
                f"Calibration error (RMSE): {rmse:.2f} m. Aim for under 0.3 m. Per point: {np.round(err, 2).tolist()}")
        except ValueError as e:
            st.error(str(e))
    else:
        st.info("Click at least 4 calibration points (5-6 is better), spread across the area you will measure.")

# ------------------------------------------------------------ 3 process
def p_process():
    need_site()
    head(3, "Process video", "Detect and track road users, measure speeds and post-encroachment times, and cut a clip per event. Detections are cached, so changing thresholds re-runs in seconds.")
    if not sess:
        st.warning("Upload a session first."); st.stop()
    if not (DATA / site / sess / "video.mp4").exists():
        st.warning("This session's video is not on this machine (the bundled sample ships results only). "
                   "See README section 5 for the download link."); st.stop()
    c1, c2, c3 = st.columns(3)
    fps = c1.slider("Analysis frames per second", 5, 15, 10)
    imgsz = c2.select_slider("Detector image size", [640, 800, 960, 1280], 960)
    redetect = c3.checkbox("Re-run detection (ignore cache)")
    bands = dict(ssm.DEFAULT_BANDS)
    b1, b2, b3 = st.columns(3)
    bands["critical"] = b1.number_input("Critical PET below (s)", 0.2, 3.0, bands["critical"], 0.1)
    bands["serious"] = b2.number_input("Serious PET below (s)", 0.5, 4.0, bands["serious"], 0.1)
    bands["potential"] = b3.number_input("Potential PET up to (s)", 1.0, 5.0, bands["potential"], 0.1)
    s1, s2 = st.columns(2)
    min_rel = s1.number_input("Count a close call only above this closing speed (km/h)", 0.0, 60.0,
                              ssm.DEFAULT_MIN_REL_KMH, 1.0,
                              help="Below it, two road users nudging past each other in a queue are recorded as "
                                   "low-speed interactions, not conflicts. 0 = grade by time gap only (SafeGap v1).")
    stitch = s2.checkbox("Join track fragments (occlusions)", True,
                         help="Reconnects a road user whose track broke for up to 1 s behind another vehicle.")
    if st.button("Run SafeGap", type="primary"):
        bar = st.progress(0.0, "Detecting and tracking...")
        try:
            summary = run_pipeline(DATA / site / sess / "video.mp4", site_file(site), out_dir(site, sess),
                                   target_fps=fps, imgsz=imgsz, reuse_detections=not redetect, bands=bands,
                                   min_rel_kmh=min_rel, stitch=stitch,
                                   progress=lambda p: bar.progress(p, f"Detecting and tracking... {p:.0%}"))
            bar.progress(1.0, "Done")
            st.json(summary)
        except Exception as e:
            st.exception(e)

# ------------------------------------------------------------ 4 review
def p_review():
    need_site()
    head(4, "Review flagged near-misses", "Watch each clip and confirm a real near-miss or reject a false alarm. Decisions feed the site card and the comparison.")
    ev, summary = read_events(site, sess) if sess else (None, None)
    if ev is None:
        st.warning("Process this session first."); st.stop()
    o = out_dir(site, sess)
    sev = st.multiselect("Severity", list(ssm.SEVERITIES) + ["low_speed"], ["critical", "serious"],
                         help="low_speed: a close call below the closing-speed threshold. Recorded, never counted.")
    status = st.multiselect("Status", ["pending", "confirmed", "rejected"], ["pending"])
    view = ssm.review_order(ev[ev["severity"].isin(sev) & ev["decision"].isin(status)])  # most dangerous first
    ev = counted(ev) if "low_speed" not in sev else ev
    done = int((ev.decision != "pending").sum())
    if "toast" in st.session_state:
        st.toast(st.session_state.pop("toast"))
    plates(plate("Reviewed", f"{done} of {len(ev)}", f"{len(view)} shown with these filters", count=done,
                 suffix=f" of {len(ev)}", fill=done / max(len(ev), 1), bar="#0A6B4C"),
           plate("Confirmed", str(int((ev.decision == "confirmed").sum())), "real near-misses",
                 count=int((ev.decision == "confirmed").sum()), color="#0A6B4C"),
           plate("Rejected", str(int((ev.decision == "rejected").sum())), "false alarms",
                 count=int((ev.decision == "rejected").sum()), color="#7A8279"))
    if view.empty:
        st.success("Nothing left to review with these filters."); st.stop()
    row = view.iloc[0]
    left, right = st.columns([3, 2])
    with left:
        if isinstance(row["clip"], str) and (o / row["clip"]).exists():
            st.video(str(o / row["clip"]))
    with right:
        plates(plate("Post-encroachment time", f"{row.pet_s:.2f} s", "gap between the two road users",
                     color=SEV_HEX[row.severity], fill=row.pet_s / 3, mark=1 / 3, bar=SEV_HEX[row.severity]))
        st.markdown(f'<span class="pill" style="background:{SEV_HEX[row.severity]}">{row.severity}</span>',
                    unsafe_allow_html=True)
        st.write(f"**{row.group_first}** then **{row.group_second}** at t = {row.t_event:.1f} s")
        if pd.notna(row.rel_speed_kmh):
            st.write(f"Closing speed **{row.rel_speed_kmh:.0f} km/h** (what an impact would have been)")
        st.write(f"Speeds: {row.speed_first_kmh} / {row.speed_second_kmh} km/h, crossing angle {row.angle_deg} deg")
        if bool(row.overlap_flag):
            st.warning("Boxes overlapped in the same cell: check for a box error.")
        note = st.text_input("Note", key=f"note_{row.event_id}")

        def decide(d):
            rv = read_review(o, ev)
            rv = pd.concat([rv[rv.pair != row.pair], pd.DataFrame([{"pair": row.pair, "decision": d, "note": note}])])
            rv.to_csv(o / "review.csv", index=False)

        if st.button("Confirm: real near-miss", type="primary", width="stretch"):
            decide("confirmed"); st.session_state["toast"] = f"Confirmed event {row.event_id}"; st.rerun()
        if st.button("Reject: false alarm", width="stretch"):
            decide("rejected"); st.session_state["toast"] = f"Rejected event {row.event_id}"; st.rerun()

# ------------------------------------------------------------ 5 site card
def p_site_card():
    need_site()
    head(5, f"Site safety card: {site}", "Near-misses per hour and per 1,000 crossings, vehicle speeds against the posted limit, and where conflicts happen.")
    ev, summary = read_events(site, sess) if sess else (None, None)
    if ev is None:
        st.warning("Process this session first."); st.stop()
    o = out_dir(site, sess)
    only_conf = st.toggle("Count confirmed events only", value=(counted(ev).decision != "pending").any())
    n_slow = int((ev.severity == "low_speed").sum())
    ev = counted(ev)
    use = ev[ev.decision == "confirmed"] if only_conf else ev[ev.decision != "rejected"]
    expo = exposure_of(site, sess, summary)
    hours = max(summary["duration_s"], 1e-9) / 3600
    n_crit, n_ser = int((use.severity == "critical").sum()), int((use.severity == "serious").sum())
    sp = pd.read_csv(o / "speed_summary.csv")
    allrow = sp[sp.group == "all"].iloc[0] if (sp.group == "all").any() else None
    lim = summary["posted_limit_kmh"]
    items = [plate("Critical per hour", f"{n_crit / hours:.0f}", f"{n_crit} event{'s' if n_crit != 1 else ''}",
                   count=round(n_crit / hours), color=SEV_HEX["critical"]),
             plate("Serious per hour", f"{n_ser / hours:.0f}", f"{n_ser} event{'s' if n_ser != 1 else ''}",
                   count=round(n_ser / hours), color=SEV_HEX["serious"])]
    risk = use.apply(lambda r: ssm.at_risk_group(r.group_first, r.group_second), axis=1) if len(use) else pd.Series(dtype=str)
    top = use.severity.isin(["critical", "serious"])
    for grp, label, move in (("pedestrian", "Per 1,000 pedestrian crossings", "crossings"),
                             ("two_wheeler", "Per 1,000 two-wheeler passes", "passes")):
        n_move = expo.get(grp, 0)
        if n_move:
            k = int((top & (risk == grp)).sum()) if len(use) else 0
            items.append(plate(label, f"{1000 * k / n_move:.0f}",
                               f"critical + serious; {k} in {n_move} {move}"
                               + ("; too few to rate" if n_move < MIN_MOVEMENTS else ""),
                               count=round(1000 * k / n_move)))
    plates(*items)  # row 1: near-miss rates; row 2: speeds and volume
    items = []
    if allrow is not None and pd.notna(allrow.p85):
        items.append(plate("85th pct speed, km/h", f"{allrow.p85:.0f} km/h",
                           f"limit {lim}, marked by the tick" if lim else "no posted limit set",
                           count=round(allrow.p85), fill=allrow.p85 / (1.5 * lim) if lim else None,
                           mark=1 / 1.5 if lim else None,
                           bar="#25282B" if not lim or allrow.p85 <= lim else SEV_HEX["critical"]))
        if pd.notna(allrow.share_over_limit):
            items.append(plate("Over the limit", f"{allrow.share_over_limit:.0%}", "of vehicles through the trap",
                               count=round(allrow.share_over_limit * 100), suffix="%", fill=allrow.share_over_limit,
                               bar=SEV_HEX["critical"]))
    items.append(plate("Minutes analysed", f"{summary['duration_s'] / 60:.1f}", f"{summary['tracks']} road users tracked"))
    plates(*items)
    calib = ("Approximate calibration (see site notes)" if "calibration_note" in load_site(site)
             else f"Calibration RMSE {summary['calibration_rmse_m']:.2f} m")
    st.caption(f"{calib}. Counting {'confirmed events only' if only_conf else 'every event not rejected'}; "
               f"a close call counts only above {summary.get('min_relative_speed_kmh', 0):.0f} km/h closing speed"
               + (f" ({n_slow} slower interaction{'s' if n_slow != 1 else ''} recorded, not counted)" if n_slow else "")
               + ". Per-1,000 rates divide by the road users at risk who moved through the zone, "
               "so a busier session does not look more dangerous.")
    if summary["duration_s"] < 15 * 60:
        st.warning(f"Only {summary['duration_s'] / 60:.1f} min of video: per-hour rates are scaled up from "
                   f"{n_crit + n_ser} critical/serious event{'s' if n_crit + n_ser != 1 else ''} and are not reliable. "
                   "Record at least 30-60 min before ranking sites.")

    l, r = st.columns([3, 2])
    with l:
        st.subheader("Where near-misses happen")
        img = frame_of(site, sess)
        if img is not None:
            event_map(draw_overlay(img, load_site(site)), use)
            st.caption("Red pulses are critical, orange serious, amber potential. Hover a dot for its details.")
    with r:
        st.subheader("Vehicle speeds through the trap")
        pv = pd.read_csv(o / "speeds_per_vehicle.csv")
        if len(pv):
            import altair as alt

            hist = alt.Chart(pv).mark_bar().encode(
                alt.X("speed_kmh:Q", bin=alt.Bin(step=5), title="Speed (km/h)"),
                alt.Y("count()", title="Vehicles"), color=alt.Color("group:N", title="Type", legend=alt.Legend(orient="bottom", columns=2)))
            chart = hist
            if lim:
                chart = hist + alt.Chart(pd.DataFrame({"x": [lim]})).mark_rule(
                    strokeDash=[6, 4], color="#25282B", size=2).encode(x="x:Q")
            st.altair_chart(chart, width="stretch")
            st.dataframe(sp.round(2), width="stretch", hide_index=True)
    st.subheader("Events")
    sev_css = {k: f"background-color: rgba{v + (0.35,)}" for k, v in SEV_RGB.items()}
    st.dataframe(use.drop(columns=["clip", "pair"]).round(2).style.map(lambda v: sev_css.get(v, ""), subset=["severity"]),
                 width="stretch")
    st.download_button("Download events CSV", use.to_csv(index=False), f"{site}_{sess}_events.csv")

# ------------------------------------------------------------ 6 compare
def p_compare():
    head(6, "Before / after comparison", "Compare near-miss rates between two processed sessions, e.g. before and after a zebra crossing or speed table.")
    # the selected site's sessions first, so the default pair is before/after at one site
    opts = [f"{s_}/{x}" for s_ in sorted(sites(), key=lambda n: n != site) for x in sessions(s_)
            if (out_dir(s_, x) / "events.csv").exists()]
    if len(opts) < 2:
        st.warning("Process at least two sessions."); st.stop()
    a = st.selectbox("Before", opts, 0); b = st.selectbox("After", opts, 1)
    if a == b:
        st.warning("Pick two different sessions."); st.stop()
    sev = st.multiselect("Severities counted", ["critical", "serious", "potential"], ["critical", "serious"])
    reviewed = any((read_events(*k.split("/"))[0].decision != "pending").any() for k in (a, b))
    only_conf = st.toggle("Confirmed events only", reviewed,
                          help="Off until you review events on the Review page: then only events a person confirmed count.")
    basis = st.radio("Rate per", ["1,000 movements of the road users at risk", "hour of video"], horizontal=True,
                     help="Per 1,000 movements (pedestrian crossings + two-wheeler passes through the zone) "
                          "keeps a change in traffic volume from looking like a change in safety.")
    per_move = basis.startswith("1,000")
    res, vols = {}, {}
    for label, key in (("before", a), ("after", b)):
        s_, x = key.split("/")
        ev, sm = read_events(s_, x)
        ev = counted(ev)
        ev = ev[ev.decision == "confirmed"] if only_conf else ev[ev.decision != "rejected"]
        expo = exposure_of(s_, x, sm)
        vols[label] = sum(expo.get(g, 0) for g in ssm.VULNERABLE_ORDER)
        res[label] = (int(ev.severity.isin(sev).sum()),
                      vols[label] / 1000 if per_move else sm["duration_s"] / 3600)
    if per_move and min(vols.values()) == 0:
        st.warning("A session has no pedestrian or two-wheeler movements through the zone: compare per hour instead.")
        st.stop()
    if res["before"][0] == 0 and res["after"][0] == 0:
        st.info("No events counted in either session with these settings. Review events first, "
                "or turn off 'Confirmed events only'."); st.stop()
    cmp_ = ssm.compare_rates(res["before"][0], res["before"][1], res["after"][0], res["after"][1])
    top = max(cmp_["rate_before"], cmp_["rate_after"], 1e-9)
    unit = "per 1,000 movements" if per_move else "per hour"

    def basis_note(k):
        n = res[k][0]
        return (f"{n} event{'s' if n != 1 else ''} in {vols[k]} movements" if per_move
                else f"{n} event{'s' if n != 1 else ''} in {res[k][1] * 60:.0f} min")

    plates(plate(f"Before, {unit}", f"{cmp_['rate_before']:.1f}", basis_note("before"),
                 count=round(cmp_["rate_before"]), fill=cmp_["rate_before"] / top, bar="#25282B"),
           plate(f"After, {unit}", f"{cmp_['rate_after']:.1f}", basis_note("after"),
                 count=round(cmp_["rate_after"]), fill=cmp_["rate_after"] / top, bar="#0A6B4C"),
           plate("Rate ratio", f"{cmp_['rate_ratio']:.2f}", f"95% interval {cmp_['ci_low']:.2f} to {cmp_['ci_high']:.2f}"))
    st.write("Statistically clear change." if cmp_["significant"] else
             "Not statistically clear: record more hours before drawing a conclusion.")
    st.caption("Poisson rate ratio with a log-normal 95% interval. A method demonstration unless a real change happened between sessions."
               + (" A session with 0 events is counted as 0.5 so the ratio and interval exist."
                  if 0 in (res["before"][0], res["after"][0]) else ""))


SIDEBAR_CSS = """<style>
/* sidebar: a dark console in asphalt, with the lane line as its rule */
[data-testid="stSidebar"] {background: radial-gradient(120% 40% at 0% 0%, rgba(244, 180, 0, .07), transparent 60%),
                           linear-gradient(180deg, #1C2023 0%, #23272A 100%) !important; border-right: 1px solid #33383C;}
[data-testid="stSidebarContent"] {padding-top: 0;}
[data-testid="stSidebarHeader"] {height: 2.6rem; padding-bottom: 0; margin-bottom: 0;}
[data-testid="stSidebarUserContent"] {padding: 0 1.1rem 1.4rem;}
[data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {gap: .55rem;}
.sb-brand {display: flex; align-items: center; gap: .7rem; padding: .1rem 0 .2rem; text-decoration: none !important;}
.sb-brand svg {width: 2.3rem; height: 2.3rem; flex: none; filter: drop-shadow(0 6px 14px rgba(244, 180, 0, .25));}
.sb-brand b {display: block; color: #FFFFFF; font-size: 1.28rem; font-weight: 800; letter-spacing: -.02em; line-height: 1.1;}
.sb-brand small {display: block; color: #8E989F; font-size: .76rem; margin-top: .1rem;}
.sb-lane {height: 3px; margin: .5rem 0 .3rem; border-radius: 2px; opacity: .55;
          background: repeating-linear-gradient(90deg, #F4B400 0 18px, transparent 18px 30px); animation: draw 1.2s .2s var(--ease) both;}
.sb-eye {font: 600 .68rem/1 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; letter-spacing: .12em; text-transform: uppercase;
         color: #7F8A91; margin: .85rem 0 .1rem .15rem; display: flex; align-items: center; gap: .5rem;}
.sb-eye::after {content: ""; flex: 1; height: 1px; background: #33383C;}

/* workspace card */
.st-key-ws {background: #2A2F33; border: 1px solid #383E43; border-radius: 14px; padding: .75rem .7rem .75rem;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, .04), 0 10px 30px -18px rgba(0, 0, 0, .8);}
.st-key-ws [data-testid="stWidgetLabel"] p {font-size: .74rem; font-weight: 700; color: #9AA4AB; letter-spacing: .02em;}
.st-key-ws [data-baseweb="select"] > div {background: #1E2225; border-color: #3B4146; border-radius: 10px; transition: border-color .2s;}
.st-key-ws [data-baseweb="select"] > div:hover {border-color: #F4B400;}
.st-key-ws [data-testid="stPopover"] button {background: transparent; border: 1px dashed #4A5157; color: #C9D1D6; border-radius: 10px;
                                             min-height: 2.2rem; transition: border-color .2s, color .2s, background .2s;}
.st-key-ws [data-testid="stPopover"] button:hover {border-color: #F4B400; color: #FFFFFF; background: rgba(244, 180, 0, .06);}
.sb-status {display: flex !important; flex-flow: row wrap; gap: .35rem; margin-top: .15rem;}
.sb-status .sb-chip {display: inline-flex; flex: none; width: auto; align-items: center; gap: .3rem; font-size: .7rem; font-weight: 700; color: #C9D1D6;
          background: #1E2225; border: 1px solid #383E43; border-radius: 99px; padding: .2rem .5rem .13rem;}
.sb-prog {display: grid; grid-template-columns: 1fr auto; gap: .3rem .5rem; margin-top: .55rem; font-size: .74rem; color: #9AA4AB;}
.sb-prog b {color: #FFFFFF; font-variant-numeric: tabular-nums;}
.sb-prog .bar {grid-column: 1 / -1; height: 5px; border-radius: 99px; background: #1E2225; overflow: hidden;}
.sb-prog .bar i {display: block; height: 100%; min-width: 5px; border-radius: 99px; background: linear-gradient(90deg, #F4B400, #12A374);
                 transform-origin: left; animation: grow 1.2s .3s var(--ease) both;}
.sb-status .sb-chip i {width: .45rem; height: .45rem; border-radius: 50%; background: #6B757C;}
.sb-status .sb-chip.ok i {background: #12A374; box-shadow: 0 0 0 3px rgba(18, 163, 116, .2);}
.sb-status .sb-chip.warn i {background: #F4B400; box-shadow: 0 0 0 3px rgba(244, 180, 0, .18);}
.sb-status .sb-chip.bad i {background: #E5484D; box-shadow: 0 0 0 3px rgba(229, 72, 77, .2);}

/* navigation: page links as lanes; the current one is lit and carries a yellow kerb */
[data-testid="stSidebar"] [data-testid="stPageLink"] a {position: relative; border-radius: 10px; padding: .42rem .6rem .38rem;
    margin: 0; transition: background .2s, transform .2s var(--ease);}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {background: rgba(255, 255, 255, .06); transform: translateX(2px);}
[data-testid="stSidebar"] [data-testid="stPageLink"] a p {color: #C9D1D6; font-size: .95rem; font-weight: 600;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a span[data-testid="stIconMaterial"] {color: #7F8A91; transition: color .2s;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a::after {margin-left: auto; font: 700 .7rem/1 ui-monospace, Menlo, monospace;
    padding: .25rem .45rem .2rem; border-radius: 99px; color: #9AA4AB; background: #2E3337;}
.sb-foot {margin-top: 1.1rem; padding-top: .8rem; border-top: 1px solid #33383C; color: #7F8A91; font-size: .76rem; line-height: 1.55;}
.sb-foot a {color: #C9D1D6 !important; text-decoration: none;}
.sb-foot a:hover {color: #F4B400 !important;}

/* top bar: let the page breathe */
[data-testid="stHeader"] {background: transparent;}
[data-testid="stMainBlockContainer"] {padding-top: 2.6rem;}
</style>"""


# ------------------------------------------------------------ navigation and sidebar
def p_home():
    """The landing page: full-bleed, no sidebar. Old ?step=N deep links still open the step."""
    step = st.query_params.get("step", "")
    if step.isdigit() and 1 <= int(step) <= len(STEP_PAGES):
        st.switch_page(STEP_PAGES[int(step) - 1])
    st.html("""<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"],
[data-testid="stHeader"], [data-testid="stDecoration"] {display: none !important;}
[data-testid="stMain"] {padding: 0 !important;}
[data-testid="stMainBlockContainer"] {padding: 0 !important; max-width: none !important;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {gap: 0;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > * {animation: none !important;}
</style>""")
    st.html(landing.page_css())
    st.html(landing.page_body(), unsafe_allow_javascript=True)


def need_site():
    if site is None:
        st.info("Create a site in the sidebar (New site) to begin.")
        st.stop()


HOME = st.Page(p_home, title="Home", icon=":material/home:", default=True)
STEP_PAGES = [st.Page(p_sessions, title="Sessions", icon=":material/video_library:", url_path="sessions"),
              st.Page(p_calibrate, title="Calibrate", icon=":material/straighten:", url_path="calibrate"),
              st.Page(p_process, title="Process", icon=":material/memory:", url_path="process"),
              st.Page(p_review, title="Review", icon=":material/rate_review:", url_path="review"),
              st.Page(p_site_card, title="Site card", icon=":material/insights:", url_path="site-card"),
              st.Page(p_compare, title="Compare", icon=":material/compare_arrows:", url_path="compare")]
pg = st.navigation([HOME, *STEP_PAGES], position="hidden")
st.markdown(SIDEBAR_CSS, unsafe_allow_html=True)

# site and session come from the sidebar, seeded once from a link (?site=..&session=..) and kept in the URL
qp = st.query_params
all_sites = sites()
seed = (qp.get("site"), qp.get("session"))
if seed[0] in all_sites and st.session_state.get("_seed") != seed:
    st.session_state["_seed"] = seed
    st.session_state["w_site"] = seed[0]
    if seed[1]:
        st.session_state["w_sess"] = seed[1]
if "_new_site" in st.session_state:  # set before the widget exists, so it can be selected
    st.session_state["w_site"] = st.session_state.pop("_new_site")
if all_sites and st.session_state.get("w_site") not in all_sites:
    st.session_state["w_site"] = next((x for x in all_sites if x.startswith("sample")), all_sites[0])

site = sess = None
sess_list = []
with st.sidebar:
    st.markdown(f'<a class="sb-brand" href="./" target="_self">{landing.MARK}<span><b>SafeGap</b>'
                '<small>Near-miss and speed audit</small></span></a><div class="sb-lane"></div>', unsafe_allow_html=True)
    st.html('<div class="sb-eye">Workspace</div>')
    with st.container(key="ws"):
        if all_sites:
            site = st.selectbox("Site", all_sites, key="w_site")
            sess_list = sessions(site)
            if sess_list:
                if st.session_state.get("w_sess") not in sess_list:
                    st.session_state["w_sess"] = sess_list[0]
                sess = st.selectbox("Session", sess_list, key="w_sess")
        with st.popover("New site", icon=":material/add_location_alt:", width="stretch"):
            with st.form("new_site", border=False, clear_on_submit=True):
                new_site = st.text_input("Site name", placeholder="nh65_km12", help="Letters, digits and _ only: it becomes a folder name.")
                if st.form_submit_button("Create site", type="primary", width="stretch") and new_site:
                    if not re.fullmatch(r"\w+", new_site, re.ASCII):
                        st.error("Use letters, digits and _ only.")
                    else:
                        (DATA / new_site).mkdir(parents=True, exist_ok=True)
                        if not site_file(new_site).exists():
                            calibrate.save_site(load_site(new_site), site_file(new_site))
                        st.session_state["_new_site"] = new_site
                        st.rerun()

        # where this session stands: drives the chips here and the badges on the step links
        badge = {}
        if site:
            s_ = load_site(site)
            calibrated = len(s_.get("image_points", [])) >= 4 and len(s_.get("conflict_zone", [])) >= 3
            ev_, _ = read_events(site, sess) if sess else (None, None)
            chips = [("ok" if calibrated else "warn", "Calibrated" if calibrated else "Not calibrated")]
            prog = ""
            badge["sessions"] = str(len(sess_list))
            badge["calibrate"] = "\u2713" if calibrated else "!"
            if ev_ is not None:
                c_ = counted(ev_)
                done_ = int((c_.decision != "pending").sum())
                chips.append(("ok", "Processed"))
                prog = (f'<div class="sb-prog"><span>{len(c_)} near-miss{"es" if len(c_) != 1 else ""}, reviewed</span>'
                        f'<b>{done_}/{len(c_)}</b><div class="bar"><i style="width:{100 * done_ / max(len(c_), 1):.0f}%"></i></div></div>')
                badge["process"] = "\u2713"
                badge["review"] = f"{done_}/{len(c_)}"
            elif sess:
                chips.append(("warn", "Not processed"))
            else:
                chips.append(("warn", "No video yet"))
            st.html('<div class="sb-status">' + "".join(f'<span class="sb-chip {k}"><i></i>{html.escape(t)}</span>'
                                                         for k, t in chips) + "</div>" + prog)

    groups = [("Start", [HOME]), ("Audit", STEP_PAGES[:4]), ("Results", STEP_PAGES[4:])]
    for name, pages in groups:
        st.html(f'<div class="sb-eye">{name}</div>')
        for p in pages:
            with st.container(key=f"nav_{p.url_path.replace('-', '_') or 'home'}"):
                st.page_link(p)
    st.html('<div class="sb-foot">Runs offline on this laptop. People are blurred in every clip.<br>'
            'Method and limits: <b>docs/method.md</b>, <b>docs/validation.md</b></div>')

# the lit lane and the step badges are generated per run
cur = pg.url_path.replace("-", "_") or "home"
rules = [f'.st-key-nav_{cur} a {{background: linear-gradient(90deg, rgba(244, 180, 0, .16), rgba(244, 180, 0, .03)) !important;'
         ' box-shadow: inset 3px 0 0 #F4B400;}',
         f'.st-key-nav_{cur} a p {{color: #FFFFFF !important;}} .st-key-nav_{cur} a span[data-testid="stIconMaterial"] {{color: #F4B400 !important;}}']
for p in STEP_PAGES:
    k = p.url_path.replace("-", "_")
    if k in badge:
        done = badge[k] == "\u2713" or ("/" in badge[k] and len(set(badge[k].split("/"))) == 1)  # e.g. reviewed 3/3
        todo = badge[k] == "!" or "/" in badge[k]
        col = ("color: #12A374; background: rgba(18, 163, 116, .14);" if done else
               "color: #F4B400; background: rgba(244, 180, 0, .12);" if todo else "")
        rules.append(f'[data-testid="stSidebar"] .st-key-nav_{k} a::after {{content: "{badge[k]}"; {col}}}')
st.html("<style>" + "\n".join(rules) + "</style>")

if site and cur != "home":  # keep the URL a shareable deep link to what is on screen
    st.session_state["_seed"] = (site, sess)
    qp["site"] = site
    if sess:
        qp["session"] = sess
    elif "session" in qp:
        del qp["session"]

pg.run()
