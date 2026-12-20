"""Landing page (the app's Home): what SafeGap is, shown with its own output.

Layout follows real product pages found on 21st.dev (structure only, our own brand and copy):
hero after Matomo (dark panel, centred claim, two actions, a credibility strip, the product rising out of the
panel's edge), the pipeline diagram after Coolify, stat columns after Auth0, a feature bento after Balsamiq,
the closing call to action after Gather.

Everything shown is real: the hero loop is the bundled Cuttack sample with SafeGap's own tracks
(scripts/make_landing_media.py), the screenshots are the app, the numbers come from docs/validation.md.
Rendered with st.html(unsafe_allow_javascript=True); the script only adds scroll reveals, count-ups and a
hover spotlight, and all motion stops under prefers-reduced-motion.
"""
from __future__ import annotations

import json
import re

from . import home

SAMPLE = "site-card?site=sample_cuttack&session=part2_second_half"
REVIEW = "review?site=sample_cuttack&session=part2_second_half"
START = "sessions"
MEDIA = "app/static/landing"

MARK = ('<svg class="lp-mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#F4B400"/>'
        '<rect x="7" y="7" width="4" height="18" rx="1.5" fill="#15191C"/><rect x="14" y="7" width="4" height="6" rx="1.5" fill="#15191C"/>'
        '<rect x="14" y="19" width="4" height="6" rx="1.5" fill="#15191C"/><rect x="21" y="7" width="4" height="18" rx="1.5" fill="#15191C"/></svg>')

ARROW = ('<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M4 10h11m-4-4 4 4-4 4" fill="none" '
         'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')

CSS = r"""<style>
.lp {--ink:#15191C; --ink2:#1D2226; --line:rgba(255,255,255,.09); --txt:#E9EDEF; --mut:#9AA4AC; --amber:#F4B400;
     --green:#12A374; --green-d:#0A6B4C; --red:#E5484D; --paper:#EEF0EC; --card:#FFFFFF; --body:#25282B; --soft:#59605A;
     --ease:cubic-bezier(.16,1,.3,1); font-family:Overpass,system-ui,sans-serif; color:var(--body); background:var(--paper);
     -webkit-font-smoothing:antialiased; overflow:hidden;}
.lp *, .lp *::before, .lp *::after {box-sizing:border-box;}
.lp a {text-decoration:none;}
:where(.lp) :is(h1, h2, h3, h4, p, ul, li) {margin:0; padding:0;}
:where(.lp) li {list-style:none;}
.lp ul {padding-left:0 !important; margin-left:0 !important;}
.lp .u {margin-left:.14em; font-size:.62em; letter-spacing:-.01em;}
.lp .sep {display:inline-block; margin:0 .5em; opacity:.55;}
.lp .wrap {width:min(1180px, calc(100% - 48px)); margin:0 auto;}
.lp .mono {font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; letter-spacing:.08em; text-transform:uppercase; font-size:.74rem;}
.lp-mark {width:30px; height:30px; flex:none; display:block;}

/* ---------- hero panel */
.lp-hero {position:relative; isolation:isolate; background:var(--ink); color:var(--txt); border-radius:0 0 44px 44px;
          display:flow-root; margin-bottom:clamp(170px, 24vw, 330px);}
.lp-hero::before {content:""; position:absolute; inset:0; z-index:-2; border-radius:inherit;
  background:radial-gradient(60% 55% at 50% 0%, rgba(18,163,116,.20), transparent 70%),
             radial-gradient(40% 40% at 85% 60%, rgba(244,180,0,.07), transparent 70%);}
/* grid with beams running along it (after cult-ui GridBeam) */
.lp-grid {position:absolute; inset:0; z-index:-1; border-radius:inherit; overflow:hidden; pointer-events:none;
  background-image:linear-gradient(var(--line) 1px, transparent 1px), linear-gradient(90deg, var(--line) 1px, transparent 1px);
  background-size:64px 64px; background-position:center -1px;
  -webkit-mask-image:radial-gradient(75% 70% at 50% 30%, #000 30%, transparent 80%); mask-image:radial-gradient(75% 70% at 50% 30%, #000 30%, transparent 80%);}
.lp-beam {position:absolute; height:1px; width:180px; background:linear-gradient(90deg, transparent, var(--amber), transparent);
          opacity:.0; animation:lp-beam 7s linear infinite;}
.lp-beam.v {width:1px; height:180px; background:linear-gradient(180deg, transparent, var(--green), transparent); animation-name:lp-beamv;}
@keyframes lp-beam {0% {transform:translateX(-200px); opacity:0;} 10% {opacity:.9;} 70% {opacity:.9;} 100% {transform:translateX(110vw); opacity:0;}}
@keyframes lp-beamv {0% {transform:translateY(-200px); opacity:0;} 10% {opacity:.8;} 70% {opacity:.8;} 100% {transform:translateY(900px); opacity:0;}}
/* the big faint mark behind the claim (after Matomo's watermark): a zebra crossing in perspective */
.lp-zebra {position:absolute; left:50%; top:118px; width:min(1100px, 96%); transform:translateX(-50%); z-index:-1; opacity:.05; pointer-events:none;
           -webkit-mask-image:linear-gradient(180deg, transparent, #000 35%, #000 70%, transparent); mask-image:linear-gradient(180deg, transparent, #000 35%, #000 70%, transparent);}

.lp-nav {display:flex; align-items:center; justify-content:space-between; gap:16px; padding:22px 0;}
.lp-brand {display:flex; align-items:center; gap:10px; color:var(--txt); font-weight:800; font-size:1.18rem; letter-spacing:-.01em;}
.lp-links {display:flex; align-items:center; gap:6px;}
.lp-links a {color:var(--mut); font-size:.95rem; padding:8px 12px; border-radius:8px; transition:color .2s, background .2s;}
.lp-links a:hover {color:var(--txt); background:rgba(255,255,255,.06);}
.lp-links a.lp-open {color:var(--ink); background:var(--txt); font-weight:700; margin-left:8px; display:inline-flex; gap:6px; align-items:center;}
.lp-links a.lp-open:hover {background:#fff; transform:translateY(-1px);}

.lp-copy {text-align:center; padding:96px 0 0; max-width:960px; margin:0 auto;}
.lp-h1 {font-size:clamp(2.6rem, 6.6vw, 5.4rem); line-height:.98; font-weight:850; letter-spacing:-.045em; color:#fff; text-wrap:balance;}
.lp-h1 .w {display:inline-block; overflow:hidden; vertical-align:bottom; padding-bottom:.08em;}
.lp-h1 .w > span {display:inline-block; animation:lp-lift 1.05s var(--ease) both;}
.lp-h1 .hl {color:transparent; background:linear-gradient(100deg, #FFD54A, var(--amber) 45%, #FF9F1C); -webkit-background-clip:text; background-clip:text;}
.lp-h1 .strike {position:relative; color:#8A949B;}
.lp-h1 .strike::after {content:""; position:absolute; left:-2%; right:-2%; top:54%; height:.09em; background:var(--red); border-radius:4px;
                       transform-origin:left; animation:lp-grow .7s 1.25s var(--ease) both;}
.lp-lede {max-width:62ch; margin:26px auto 0; color:#B7C0C6; font-size:clamp(1.02rem, 1.4vw, 1.18rem); line-height:1.6; text-wrap:pretty; animation:lp-fade .9s .55s both;}
.lp-ctas {display:flex; justify-content:center; flex-wrap:wrap; gap:14px; margin-top:36px; animation:lp-fade .9s .7s both;}
.lp-btn {display:inline-flex; align-items:center; gap:10px; padding:16px 26px 15px; border-radius:12px; font-weight:750; font-size:1.02rem;
         border:1px solid transparent; transition:transform .25s var(--ease), box-shadow .25s var(--ease), background .2s, border-color .2s;}
.lp-btn svg {transition:transform .25s var(--ease);}
.lp-btn:hover {transform:translateY(-3px);} .lp-btn:hover svg {transform:translateX(3px);}
.lp-btn:active {transform:translateY(0);}
.lp-btn:focus-visible, .lp-links a:focus-visible {outline:3px solid var(--amber); outline-offset:3px;}
.lp-btn.primary {background:var(--green); color:#fff; box-shadow:0 10px 30px -10px rgba(18,163,116,.7), inset 0 1px 0 rgba(255,255,255,.2);}
.lp-btn.primary:hover {background:#14B381; box-shadow:0 16px 40px -12px rgba(18,163,116,.85), inset 0 1px 0 rgba(255,255,255,.2);}
.lp-btn.ghost {color:var(--txt); border-color:rgba(255,255,255,.22); background:rgba(255,255,255,.03);}
.lp-btn.ghost:hover {border-color:rgba(255,255,255,.5); background:rgba(255,255,255,.07);}
.lp-note {margin-top:20px; color:var(--mut); font-size:.88rem; animation:lp-fade .9s .8s both;}
.lp-note span {display:inline-flex; align-items:center; gap:6px; margin:0 10px;}
.lp-note i {width:6px; height:6px; border-radius:50%; background:var(--green); display:inline-block;}

.lp-built {margin-top:64px; text-align:center; animation:lp-fade 1s .95s both;}
.lp-built p {color:var(--mut); font-size:.86rem;}
.lp-built p b {color:#D5DBDF; font-weight:700;}
.lp-logos {display:flex; flex-wrap:wrap; justify-content:center; gap:10px 44px; margin-top:18px; color:#7E8990; font-weight:800; font-size:1.02rem; letter-spacing:-.01em;}
.lp-logos span {transition:color .2s;}
.lp-logos span:hover {color:#D5DBDF;}
.lp-logos small {font-weight:600; font-size:.72rem; margin-left:5px; color:#5E686F; letter-spacing:.02em;}

/* the product rises out of the panel's bottom edge */
.lp-stage {position:relative; margin:56px auto calc(-1 * clamp(170px, 24vw, 330px)); width:min(1120px, calc(100% - 48px)); animation:lp-rise 1.2s .9s var(--ease) both;}
.lp-glow {position:absolute; inset:8% 6% -4%; background:radial-gradient(50% 50% at 50% 50%, rgba(18,163,116,.55), transparent 70%); filter:blur(40px); z-index:-1;}
.lp-frame {border-radius:18px; padding:10px; background:linear-gradient(180deg, rgba(255,255,255,.16), rgba(255,255,255,.04));
           border:1px solid rgba(255,255,255,.14); box-shadow:0 50px 100px -40px rgba(0,0,0,.75);}
.lp-bar {display:flex; align-items:center; gap:7px; padding:4px 6px 10px;}
.lp-bar i {width:10px; height:10px; border-radius:50%; background:#3A4147;}
.lp-bar span {margin-left:10px; color:#AEB8BE; font-size:.78rem;}
.lp-bar em {margin-left:auto; font-style:normal; display:inline-flex; align-items:center; gap:6px; color:#FF8A8E; font-size:.74rem; font-weight:700; letter-spacing:.08em;}
.lp-bar em::before {content:""; width:7px; height:7px; border-radius:50%; background:var(--red); animation:lp-blink 1.4s infinite;}
.lp-video {display:block; width:100%; height:auto; border-radius:10px; background:#0B0D0F; aspect-ratio:960/386;}
.lp-float {position:absolute; background:rgba(21,25,28,.86); backdrop-filter:blur(10px); -webkit-backdrop-filter:blur(10px); color:var(--txt);
           border:1px solid rgba(255,255,255,.14); border-radius:14px; padding:12px 14px; font-size:.82rem; line-height:1.35;
           box-shadow:0 20px 40px -20px rgba(0,0,0,.7); animation:lp-bob 6s ease-in-out infinite;}
.lp-float b {display:block; font-size:1.25rem; color:#fff; letter-spacing:-.02em; margin-top:2px;}
.lp-float .mono {color:var(--mut); font-size:.66rem;}
.lp-float.a {left:-34px; bottom:18%; animation-delay:-1s;}
.lp-float.b {right:-30px; top:22%; animation-delay:-3.5s;}
.lp-float .dot {display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; vertical-align:1px;}

/* ---------- light sections */
.lp-sec {padding:clamp(72px, 9vw, 120px) 0 0;}
.lp-eyebrow {display:inline-flex; align-items:center; gap:8px; color:var(--green-d); font-weight:800;}
.lp-eyebrow::before {content:""; width:22px; height:3px; border-radius:2px; background:repeating-linear-gradient(90deg, var(--green-d) 0 8px, transparent 8px 12px);}
.lp-h2 {font-size:clamp(2rem, 3.8vw, 3.1rem); line-height:1.04; letter-spacing:-.035em; font-weight:850; color:var(--body); margin-top:14px; text-wrap:balance;}
.lp-sub {color:var(--soft); font-size:1.08rem; line-height:1.6; max-width:60ch; margin-top:16px; text-wrap:pretty;}
.lp-center {text-align:center;} .lp-center .lp-sub {margin-left:auto; margin-right:auto;}

/* stats: columns with a mono eyebrow, after Auth0 */
.lp-stats {display:grid; grid-template-columns:repeat(4, 1fr); margin-top:44px; border-top:1px solid #D3D8D0; border-bottom:1px solid #D3D8D0;}
.lp-stat {padding:28px 26px 30px; border-left:1px solid #D3D8D0;}
.lp-stat:first-child {border-left:0; padding-left:0;}
.lp-stat .mono {color:#6B736C;}
.lp-stat .num {font-size:clamp(2.4rem, 4.4vw, 3.6rem); font-weight:850; letter-spacing:-.04em; line-height:1; margin:14px 0 10px; font-variant-numeric:tabular-nums;}
.lp-stat p {color:var(--soft); font-size:.98rem; line-height:1.45;}
.lp-stat.red .num {color:var(--red);} .lp-stat.amber .num {color:#C98F00;} .lp-stat.green .num {color:var(--green-d);}
.lp-src {color:#7A817A; font-size:.8rem; margin-top:12px;}

/* the moment, measured */
.lp-split {display:grid; grid-template-columns:5fr 7fr; gap:56px; align-items:center;}
.lp-bands {list-style:none; margin:26px 0 0; padding:0; display:grid; gap:12px;}
.lp-bands li {display:flex; gap:14px; align-items:center; background:var(--card); border:1px solid #DDE1DA; border-radius:14px; padding:13px 16px;}
.lp-bands li b {font-weight:800;} .lp-bands li span {color:var(--soft); font-size:.94rem;}
.lp-bands li i {width:12px; height:12px; border-radius:50%; flex:none;}
.lp-bands li.floor {background:var(--ink); border-color:var(--ink); color:var(--txt);} .lp-bands li.floor span {color:#B5BEC4;}
.lp-scene .scene-wrap {border-radius:22px; border:1px solid #CFD5CC; box-shadow:0 40px 80px -45px rgba(21,25,28,.55);}

/* how it works: input -> engine -> outputs, after Coolify */
.lp-dark {background:var(--ink); color:var(--txt); border-radius:36px; padding:clamp(48px, 6vw, 80px) clamp(22px, 4vw, 56px); position:relative; overflow:hidden; isolation:isolate;}
.lp-dark .lp-h2 {color:#fff;} .lp-dark .lp-sub {color:#AEB8BE;} .lp-dark .lp-eyebrow {color:var(--amber);}
.lp-dark .lp-eyebrow::before {background:repeating-linear-gradient(90deg, var(--amber) 0 8px, transparent 8px 12px);}
.lp-flow {position:relative; margin-top:48px; display:grid; grid-template-columns:1fr 1.1fr 1fr; align-items:center; gap:0;}
.lp-flow svg.wires {position:absolute; inset:0; width:100%; height:100%; z-index:0; overflow:visible;}
.lp-node {position:relative; z-index:1; background:#1C2125; border:1px solid rgba(255,255,255,.1); border-radius:16px; padding:16px 18px;}
.lp-node .mono {color:var(--mut); font-size:.66rem;}
.lp-node h3 {font-size:1.02rem; font-weight:750; margin-top:6px; color:#fff;}
.lp-node p {color:#9DA7AE; font-size:.86rem; margin-top:4px; line-height:1.45;}
.lp-ins, .lp-outs {display:grid; gap:14px;}
.lp-ins {padding-right:12%;} .lp-outs {padding-left:12%;}
.lp-core {position:relative; z-index:1; justify-self:center; width:min(300px, 100%); text-align:center; padding:28px 22px; border-radius:22px;
          background:linear-gradient(180deg, #1F2A26, #17201D); border:1px solid rgba(18,163,116,.55);
          box-shadow:0 0 0 6px rgba(18,163,116,.08), 0 0 80px -10px rgba(18,163,116,.55);}
.lp-core::before {content:""; position:absolute; inset:-1px; border-radius:inherit; padding:1px; pointer-events:none;
  background:conic-gradient(from var(--a, 0deg), transparent 0 70%, var(--amber) 80%, transparent 90%);
  -webkit-mask:linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); -webkit-mask-composite:xor; mask-composite:exclude;
  animation:lp-spin 4s linear infinite;}
@property --a {syntax:'\3c angle>'; inherits:false; initial-value:0deg;}  /* \3c is '<': st.html drops a style that looks like markup */
@keyframes lp-spin {to {--a:360deg;}}
.lp-core .lp-mark {width:44px; height:44px; margin:0 auto 12px;}
.lp-core h3 {font-size:1.25rem; font-weight:850; color:#fff;}
.lp-core .chips {display:flex; flex-wrap:wrap; justify-content:center; gap:6px; margin-top:12px;}
.lp-core .chips span {font-size:.72rem; color:#CDE9DE; background:rgba(18,163,116,.14); border:1px solid rgba(18,163,116,.3); border-radius:99px; padding:3px 9px 2px;}
.lp-out-ico {display:inline-grid; place-items:center; width:26px; height:26px; border-radius:8px; margin-right:8px; vertical-align:-7px; font-size:.8rem; font-weight:800;}

.lp-steps {display:grid; grid-template-columns:repeat(6, 1fr); gap:10px; margin-top:44px; counter-reset:s;}
.lp-step {padding:16px 14px; border-radius:14px; background:rgba(255,255,255,.03); border:1px solid rgba(255,255,255,.07); transition:background .25s, border-color .25s, transform .25s var(--ease);}
.lp-step:hover {background:rgba(255,255,255,.06); border-color:rgba(244,180,0,.4); transform:translateY(-3px);}
.lp-step::before {counter-increment:s; content:"0" counter(s); font-family:ui-monospace,Menlo,monospace; color:var(--amber); font-size:.78rem;}
.lp-step h3 {font-size:.98rem; font-weight:750; color:#fff; margin-top:8px;}
.lp-step p {color:#98A2A9; font-size:.82rem; margin-top:4px; line-height:1.45;}

/* bento, after Balsamiq; spotlight follows the pointer */
.lp-bento {display:grid; grid-template-columns:repeat(6, 1fr); gap:18px; margin-top:44px;}
.lp-card {display:flex; flex-direction:column; position:relative; overflow:hidden; background:var(--card); border:1px solid #DCE0D9; border-radius:24px; padding:26px 26px 0;
          transition:transform .35s var(--ease), box-shadow .35s var(--ease); isolation:isolate;}
.lp-card::after {content:""; position:absolute; inset:0; z-index:-1; opacity:0; transition:opacity .3s;
                 background:radial-gradient(380px circle at var(--mx, 50%) var(--my, 0%), rgba(18,163,116,.10), transparent 60%);}
.lp-card:hover {transform:translateY(-4px); box-shadow:0 30px 60px -36px rgba(21,25,28,.45);}
.lp-card:hover::after {opacity:1;}
.lp-card h3 {font-size:1.25rem; font-weight:800; letter-spacing:-.02em;}
.lp-card p {color:var(--soft); font-size:.95rem; line-height:1.55; margin-top:8px; max-width:52ch;}
.lp-card .tag {align-self:flex-start; display:inline-block; font-size:.7rem; color:var(--green-d); background:#E3F1EA; border-radius:99px; padding:4px 10px 3px; margin-bottom:14px;}
.c4 {grid-column:span 4;} .c2 {grid-column:span 2;} .c3 {grid-column:span 3;}
.lp-shot {display:block; width:100%; margin-top:22px; border-radius:14px 14px 0 0; border:1px solid #DCE0D9; border-bottom:0;
          box-shadow:0 -10px 40px -24px rgba(21,25,28,.35); transition:transform .6s var(--ease);}
.lp-card:hover .lp-shot {transform:translateY(-6px) scale(1.01);}
.lp-clip {position:relative; margin:22px 0 0; border-radius:16px; overflow:hidden; background:#0B0D0F; aspect-ratio:4/3;}
.lp-queue {margin:14px 0 26px; display:grid; gap:6px;}
.lp-queue div {display:grid; grid-template-columns:auto 1fr auto; gap:10px; align-items:center; font-size:.82rem; color:var(--soft); padding:8px 10px 7px; border-radius:10px; border:1px solid #E4E7E1;}
.lp-queue div.on {border-color:#E5484D; background:#FDF1F1; color:var(--body);}
.lp-queue i {width:8px; height:8px; border-radius:50%;}
.lp-queue b {font-variant-numeric:tabular-nums; color:var(--body);}
.lp-clip img {display:block; width:100%; height:100%; object-fit:cover; transition:transform .8s var(--ease);}
.lp-card:hover .lp-clip img {transform:scale(1.04);}
.lp-clip .hit {position:absolute; width:46px; height:46px; margin:-23px 0 0 -23px; border-radius:50%; border:3px solid #E5484D;
               box-shadow:0 0 0 6px rgba(229,72,77,.25); animation:lp-ping 1.8s ease-out infinite;}
@keyframes lp-ping {0% {transform:scale(.7); opacity:1;} 100% {transform:scale(1.6); opacity:0;}}
.lp-clip figcaption {position:absolute; left:10px; top:10px; display:flex; align-items:center; gap:8px; padding:7px 11px 6px;
                     background:rgba(21,25,28,.86); backdrop-filter:blur(8px); -webkit-backdrop-filter:blur(8px); border-radius:10px; color:#fff; font-size:.8rem;}
.lp-clip figcaption .sev {background:#E5484D; border-radius:99px; padding:2px 8px 1px; font-weight:800; font-size:.68rem; letter-spacing:.04em; text-transform:uppercase;}
.lp-clip figcaption small {color:#AEB8BE;}
.lp-clip .acts {position:absolute; left:10px; right:10px; bottom:10px; display:grid; grid-template-columns:1fr 1fr; gap:8px;}
.lp-clip .acts span {text-align:center; padding:8px 0 7px; border-radius:9px; font-weight:750; font-size:.82rem;}
.lp-clip .acts .yes {background:#12A374; color:#fff;} .lp-clip .acts .no {background:rgba(255,255,255,.92); color:#25282B;}
.lp-viz {flex:1; margin:22px -26px 0; padding:22px 26px 26px; background:linear-gradient(180deg, #F6F7F4, #EEF0EC); border-top:1px solid #E4E7E1;}
.gauge2 {position:relative; height:12px; border-radius:99px; background:linear-gradient(90deg, #DCE0D9 0 30%, #F9D7D8 30% 100%);}
.gauge2 .fill {position:absolute; inset:0 auto 0 0; width:44%; border-radius:99px; background:linear-gradient(90deg, #F4B400, var(--red)); transform-origin:left; transform:scaleX(0); transition:transform 1.4s var(--ease) .2s;}
.gauge2 .floor {position:absolute; left:30%; top:-7px; bottom:-7px; width:2px; background:var(--body);}
.lp-in .gauge2 .fill {transform:scaleX(1);}
.gscale {display:flex; justify-content:space-between; color:#7A817A; font-size:.74rem; margin-top:10px;}
.gscale b {color:var(--body);}
.bars {display:grid; gap:10px;}
.bars .row {display:grid; grid-template-columns:72px 1fr 42px; gap:10px; align-items:center; font-size:.8rem; color:var(--soft);}
.bars .track {height:10px; background:#E3E6E1; border-radius:99px; overflow:hidden;}
.bars .track i {display:block; height:100%; border-radius:99px; transform-origin:left; transform:scaleX(0); transition:transform 1.3s var(--ease);}
.lp-in .bars .track i {transform:scaleX(1);}
.bars .row b {color:var(--body); text-align:right; font-variant-numeric:tabular-nums;}
.ci {position:relative; height:54px;}
.ci .axis {position:absolute; left:0; right:0; top:26px; height:1px; background:#C9CEC6;}
.ci .one {position:absolute; left:62%; top:6px; bottom:6px; width:2px; background:#9AA19A;}
.ci .one::after {content:"no change"; position:absolute; top:-4px; left:6px; font-size:.68rem; color:#7A817A; white-space:nowrap;}
.ci .span {position:absolute; left:14%; width:38%; top:22px; height:9px; border-radius:99px; background:rgba(18,163,116,.25);}
.ci .pt {position:absolute; left:30%; top:18px; width:17px; height:17px; border-radius:50%; background:var(--green-d); border:3px solid #fff; box-shadow:0 2px 6px rgba(0,0,0,.25);}

/* evidence */
.lp-ev {display:grid; grid-template-columns:repeat(3, 1fr); gap:18px; margin-top:44px;}
.lp-ring {background:var(--card); border:1px solid #DCE0D9; border-radius:24px; padding:26px; display:flex; gap:20px; align-items:center;}
.lp-ring svg {width:96px; height:96px; flex:none; transform:rotate(-90deg);}
.lp-ring circle {fill:none; stroke-width:9;}
.lp-ring .bg {stroke:#E6E9E3;}
.lp-ring .fg {stroke-linecap:round; stroke-dasharray:264; stroke-dashoffset:264; transition:stroke-dashoffset 1.6s var(--ease) .2s;}
.lp-ring.lp-in .fg {stroke-dashoffset:var(--off);}
.lp-ring .num {font-size:2.3rem; font-weight:850; letter-spacing:-.04em; line-height:1; font-variant-numeric:tabular-nums;}
.lp-ring p {color:var(--soft); font-size:.92rem; margin-top:6px; line-height:1.45;}
.lp-fails {display:flex; flex-wrap:wrap; gap:10px; margin-top:22px;}
.lp-fails span {display:inline-flex; align-items:center; gap:8px; background:var(--card); border:1px dashed #C6CBC3; border-radius:99px; padding:8px 14px 7px; font-size:.88rem; color:var(--soft);}
.lp-fails span i {width:8px; height:8px; border-radius:50%;}

/* deploy */
.lp-deploy {display:grid; grid-template-columns:repeat(3, 1fr); gap:18px; margin-top:44px;}
.lp-dcard {background:var(--card); border:1px solid #DCE0D9; border-radius:24px; padding:26px;}
.lp-dcard .big {font-size:2.1rem; font-weight:850; letter-spacing:-.035em; margin:12px 0 6px;}
.lp-dcard .mono {color:#6B736C;}
.lp-dcard p {color:var(--soft); font-size:.94rem; line-height:1.55;}

/* closing call to action + footer, after Gather */
.lp-end {margin-top:clamp(72px, 9vw, 120px); background:var(--ink); color:var(--txt); border-radius:44px 44px 0 0; position:relative; overflow:hidden; isolation:isolate;}
.lp-end .lp-grid {-webkit-mask-image:radial-gradient(60% 80% at 50% 0%, #000 20%, transparent 75%); mask-image:radial-gradient(60% 80% at 50% 0%, #000 20%, transparent 75%);}
.lp-end-cta {text-align:center; padding:clamp(70px, 9vw, 110px) 0 70px;}
.lp-end-cta .lp-h2 {color:#fff; font-size:clamp(2.2rem, 4.6vw, 3.8rem);}
.lp-end-cta .lp-sub {color:#AEB8BE; margin:18px auto 0;}
.lp-foot {display:grid; grid-template-columns:1.4fr 1fr 1fr 1.2fr; gap:28px; padding:44px 0 36px; border-top:1px solid var(--line);}
.lp-foot h4 {font-size:.74rem; color:var(--mut); margin:0 0 12px; padding:0; font-family:ui-monospace,Menlo,monospace; text-transform:uppercase; letter-spacing:.08em; font-weight:600;}
.lp-foot a, .lp-foot li {display:block; color:#C7CFD4; font-size:.9rem; padding:4px 0; list-style:none;}
.lp-foot a:hover {color:#fff;}
.lp-foot a.lp-brand {display:flex; color:#fff; padding:0;}
.lp-foot ul {margin:0; padding:0;}
.lp-foot .about {color:#9AA4AC; font-size:.9rem; line-height:1.55; margin-top:12px; max-width:34ch;}
.lp-legal {display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px; padding:18px 0 30px; border-top:1px solid var(--line); color:#6F7A81; font-size:.8rem;}

/* reveal on scroll */
.lp [data-r] {opacity:0; transform:translateY(26px); transition:opacity .9s var(--ease), transform .9s var(--ease); transition-delay:var(--d, 0s);}
.lp [data-r].lp-in {opacity:1; transform:none;}

@keyframes lp-lift {from {transform:translateY(110%);}}
@keyframes lp-fade {from {opacity:0; transform:translateY(10px);}}
@keyframes lp-rise {from {opacity:0; transform:translateY(60px) scale(.97);}}
@keyframes lp-grow {from {transform:scaleX(0);}}
@keyframes lp-bob {0%, 100% {transform:translateY(0);} 50% {transform:translateY(-10px);}}
@keyframes lp-blink {50% {opacity:.25;}}

@media (max-width: 1000px) {
  .lp-links a:not(.lp-open) {display:none;}
  .lp-stats {grid-template-columns:repeat(2, 1fr);} .lp-stat:nth-child(3) {border-left:0; padding-left:0;}
  .lp-split {grid-template-columns:1fr;} .lp-flow {grid-template-columns:1fr; gap:22px;} .lp-flow svg.wires {display:none;}
  .lp-ins, .lp-outs {padding:0;} .lp-steps {grid-template-columns:repeat(3, 1fr);}
  .c4, .c2, .c3 {grid-column:span 6;} .lp-ev, .lp-deploy {grid-template-columns:1fr;} .lp-foot {grid-template-columns:1fr 1fr;}
  .lp-float {display:none;}
}
@media (max-width: 560px) {.lp-copy {padding-top:48px;} .lp-built {margin-top:44px;}
  .lp-steps {grid-template-columns:repeat(2, 1fr);} .lp-stats {grid-template-columns:1fr;} .lp-stat {border-left:0; padding-left:0;}}
@media (prefers-reduced-motion: reduce) {
  .lp *, .lp *::before, .lp *::after {animation:none !important; transition:none !important;}
  .lp [data-r] {opacity:1; transform:none;} .lp .gauge2 .fill, .lp .bars .track i {transform:none;} .lp .lp-ring .fg {stroke-dashoffset:var(--off);}
}
</style>"""

JS = r"""<script>
(() => {
  const root = document.querySelector('.lp'); if (!root || root.dataset.wired) return; root.dataset.wired = '1';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const svg = __SVG__;
  root.querySelectorAll('i[data-svg]').forEach(el => { el.outerHTML = svg[+el.dataset.svg] || ''; });
  if (still) root.querySelectorAll('svg').forEach(s => s.pauseAnimations && s.pauseAnimations());  // SMIL ignores CSS
  const count = el => {
    const to = parseFloat(el.dataset.to), dec = +(el.dataset.dec || 0);
    if (still) { el.textContent = to.toFixed(dec); return; }
    const t0 = performance.now(), dur = 1600;
    const tick = now => { const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 4);
      el.textContent = (to * e).toFixed(dec); if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  };
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('lp-in');
    e.target.querySelectorAll('[data-to]').forEach(count);
    io.unobserve(e.target);
  }), {threshold: .18});
  root.querySelectorAll('[data-r]').forEach(el => io.observe(el));
  root.querySelectorAll('.lp-card').forEach(c => c.addEventListener('pointermove', ev => {
    const r = c.getBoundingClientRect();
    c.style.setProperty('--mx', (ev.clientX - r.left) + 'px'); c.style.setProperty('--my', (ev.clientY - r.top) + 'px');
  }));
  root.querySelectorAll('a[data-jump]').forEach(a => a.addEventListener('click', ev => {
    const t = root.querySelector(a.getAttribute('href')); if (!t) return;
    ev.preventDefault(); t.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
  }));
  const v = root.querySelector('.lp-video');
  if (v && still) { v.removeAttribute('autoplay'); v.pause(); }
})();
</script>"""


def _zebra():
    # a crossing seen from a footbridge: stripes converging to a vanishing point, very faint
    bars = []
    for i in range(9):
        x0, x1 = 60 + i * 120, 360 + i * 48
        bars.append(f'<path d="M{x0} 560 L{x0 + 80} 560 L{x1 + 30} 40 L{x1} 40 Z" fill="#fff"/>')
    return f'<svg class="lp-zebra" viewBox="0 0 1200 600" aria-hidden="true">{"".join(bars)}</svg>'


def _beams():
    spots = [("h", "top:192px", "0s"), ("h", "top:448px", "2.4s"), ("h", "top:640px", "4.6s"),
             ("v", "left:18%", "1.2s"), ("v", "left:81%", "3.6s")]
    return "".join(f'<i class="lp-beam {"v" if k == "v" else ""}" style="{pos};animation-delay:{d}"></i>' for k, pos, d in spots)


def _w(text, delay, cls=""):
    return f'<span class="w"><span class="{cls}" style="animation-delay:{delay:.2f}s">{text}</span></span>'


def _hero():
    words = [("Count", ""), ("near-misses,", "hl"), ("not", "strike"), ("deaths.", "strike")]
    h1 = " ".join(_w(t, .18 + i * .09, c) for i, (t, c) in enumerate(words))
    return (
        '<header class="lp-hero"><div class="lp-grid">' + _beams() + '</div>' + _zebra() +
        '<div class="wrap"><nav class="lp-nav" aria-label="Landing">'
        f'<a class="lp-brand" href="./" target="_self">{MARK}SafeGap</a>'
        '<div class="lp-links"><a href="#how" data-jump>How it works</a><a href="#product" data-jump>Product</a>'
        '<a href="#evidence" data-jump>Evidence</a><a href="#deploy" data-jump>Deploy</a>'
        f'<a class="lp-open" href="{START}" target="_self">Open the app {ARROW}</a></div></nav>'
        '<div class="lp-copy">'
        f'<h1 class="lp-h1">{h1}</h1>'
        '<p class="lp-lede">A crossing becomes an official blackspot only after people die there. SafeGap measures the danger first: '
        'one hour of roadside phone video becomes a safety card, with every near-miss timed, graded by closing speed and '
        'clipped for an engineer to confirm.</p>'
        f'<div class="lp-ctas"><a class="lp-btn primary" href="{SAMPLE}" target="_self">Open the sample site card {ARROW}</a>'
        f'<a class="lp-btn ghost" href="{START}" target="_self">Start a new audit</a></div>'
        '<p class="lp-note"><span><i></i>Runs offline on one laptop</span><span><i></i>Open source</span>'
        '<span><i></i>No GPU needed for the demo</span></p>'
        '</div>'
        '<div class="lp-built"><p>Built on <b>open research</b> and <b>public data</b></p><div class="lp-logos">'
        '<span>MoRTH<small>crash data</small></span><span>VisDrone<small>2019-MOT</small></span><span>UVH-26<small>IISc</small></span>'
        '<span>YOLO11</span><span>ByteTrack</span><span>OpenCV</span></div></div></div>'
        '<div class="lp-stage"><div class="lp-glow"></div><div class="lp-frame">'
        '<div class="lp-bar"><i></i><i></i><i></i><span>Link Road, Cuttack<span class="sep">·</span>real footage, SafeGap’s own tracks<span class="sep">·</span>people blurred</span>'
        '<em>NEAR-MISS DETECTED</em></div>'
        f'<video class="lp-video" src="{MEDIA}/hero_loop.mp4" poster="{MEDIA}/hero_poster.jpg" autoplay muted loop playsinline '
        'preload="auto" aria-label="Ten seconds of traffic at a Cuttack junction with SafeGap tracking every road user; '
        'a two-wheeler passes 0.32 seconds before a pedestrian reaches the same spot, a critical near-miss."></video></div>'
        '<div class="lp-float a"><span class="mono">Closing speed</span><b><span class="dot" style="background:#E5484D"></span>22 km/h</b>'
        'above the 15 km/h floor: counted</div>'
        '<div class="lp-float b"><span class="mono">Same session</span><b>5 slow</b>queue nudges logged,<br>never counted</div>'
        '</div></header>'
    )


def _unit(s):
    """A unit beside a counted number: % stays full size, words are set smaller."""
    return s if s == "%" else f'<span class="u">{s}</span>'


def _stats():
    cols = [("red", "Two-wheeler riders", 46.2, 1, "%", "of India's road deaths in 2024"),
            ("amber", "Pedestrians", 20.6, 1, "%", "of India's road deaths in 2024"),
            ("", "Today's evidence", 3, 0, "yrs", "of deaths before a crossing counts as a blackspot"),
            ("green", "With SafeGap", 1, 0, "hour", "of phone video to measure the danger")]
    body = "".join(f'<div class="lp-stat {c}"><div class="mono">{h}</div><div class="num"><span data-to="{v}" data-dec="{d}">'
                   f'{v:.{d}f}</span>{_unit(s)}</div><p>{p}</p></div>' for c, h, v, d, s, p in cols)
    return ('<section class="lp-sec"><div class="wrap" data-r>'
            '<span class="lp-eyebrow mono">The problem</span>'
            '<h2 class="lp-h2">Two of every three people killed on India’s roads<br>were riding or walking.</h2>'
            f'<div class="lp-stats">{body}</div>'
            '<p class="lp-src">Source: MoRTH, Road Accidents in India 2024. A stretch becomes a blackspot after 5 fatal or grievous '
            'crashes, or 10 deaths, within 3 years; a fix is judged after 3 more.</p></div></section>')


def _moment():
    return ('<section class="lp-sec"><div class="wrap lp-split">'
            '<div data-r><span class="lp-eyebrow mono">One near-miss</span>'
            '<h2 class="lp-h2">A gap in time, at a speed that injures.</h2>'
            '<p class="lp-sub">Post-encroachment time is the gap between one road user leaving a spot and the next one reaching it. '
            'SafeGap measures it on a 0.5 m grid, in metres, for every pedestrian and two-wheeler in the zone.</p>'
            '<ul class="lp-bands">'
            '<li class="floor"><i style="background:#F4B400"></i><div><b>Closing at 15 km/h or more</b><br><span>slower nudging in queues is logged, never counted</span></div></li>'
            '<li><i style="background:#DC2626"></i><div><b>Critical</b> <span>gap under 1 s</span></div></li>'
            '<li><i style="background:#F97316"></i><div><b>Serious</b> <span>gap under 2 s</span></div></li>'
            '<li><i style="background:#EAB308"></i><div><b>Potential</b> <span>gap up to 3 s</span></div></li></ul></div>'
            f'<div class="lp-scene" data-r style="--d:.12s">{home._scene()}</div></div></section>')


def _how():
    ins = [("Input", "One hour of roadside video", "A phone on a tripod, from an overbridge, rooftop or pole."),
           ("Input", "4-6 tape-measured points", "Pixels become metres; outline the crossing and a speed trap.")]
    outs = [("#DC2626", "!", "Near-miss clips", "Blurred, most dangerous first, for an engineer to confirm."),
            ("#12A374", "▦", "Site safety card", "Near-misses per 1,000 crossings and per hour, speeds against the limit."),
            ("#F4B400", "⇄", "Before / after verdict", "Rate ratio with a 95% interval, weeks after a fix.")]
    node_in = "".join(f'<div class="lp-node"><div class="mono">{m}</div><h3>{h}</h3><p>{p}</p></div>' for m, h, p in ins)
    node_out = "".join(f'<div class="lp-node"><h3><span class="lp-out-ico" style="background:{c}22;color:{c}">{i}</span>{h}</h3>'
                       f'<p>{p}</p></div>' for c, i, h, p in outs)
    # wires: two in, three out, each with a travelling pulse (SMIL animateMotion, no JS)
    # laid out for the desktop flow box (about 1068 x 380 px); below 1000 px the wires are hidden and the nodes stack
    paths = ["M 300 122 C 350 122, 340 190, 386 190", "M 300 258 C 350 258, 340 190, 386 190",
             "M 682 190 C 728 190, 718 60, 768 60", "M 682 190 L 768 190", "M 682 190 C 728 190, 718 320, 768 320"]
    wires = "".join(
        f'<path id="lpw{i}" d="{d}" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="1.5" stroke-dasharray="4 5"/>'
        f'<circle r="4" fill="{"#F4B400" if i < 2 else "#12A374"}"><animateMotion dur="{1.8 + i * .25:.2f}s" repeatCount="indefinite" '
        f'begin="{i * .35:.2f}s"><mpath href="#lpw{i}"/></animateMotion></circle>' for i, d in enumerate(paths))
    steps = [("Film", "An hour, elevated and angled."), ("Calibrate", "Ground points in metres."),
             ("Track", "Every vehicle and person."), ("Measure", "Speeds; gaps at closing speed."),
             ("Review", "Confirm or reject each clip."), ("Report", "Per 1,000 crossings; before/after.")]
    step_html = "".join(f'<div class="lp-step"><h3>{t}</h3><p>{d}</p></div>' for t, d in steps)
    return ('<section class="lp-sec" id="how"><div class="wrap"><div class="lp-dark" data-r><div class="lp-grid"></div>'
            '<div class="lp-center"><span class="lp-eyebrow mono">How it works</span>'
            '<h2 class="lp-h2">Film it. SafeGap does the rest.</h2>'
            '<p class="lp-sub">Detection, tracking and measurement run offline on one laptop, overnight if needed. '
            'A person stays in the loop for every count.</p></div>'
            f'<div class="lp-flow"><svg class="wires" viewBox="0 0 1068 380" preserveAspectRatio="none" aria-hidden="true">{wires}</svg>'
            f'<div class="lp-ins">{node_in}</div>'
            f'<div class="lp-core">{MARK}<h3>SafeGap engine</h3><div class="chips"><span>UVH-26 + YOLO11</span><span>ByteTrack</span>'
            '<span>homography</span><span>PET grid</span><span>closing speed</span></div></div>'
            f'<div class="lp-outs">{node_out}</div></div>'
            f'<div class="lp-steps">{step_html}</div></div></div></section>')


def _queue():
    """The sample's review queue as the app orders it (ssm.review_order): severity, then the fastest closing speed."""
    rows = [("#DC2626", "pedestrian, then two-wheeler", "0.00 s", "24 km/h", ""),
            ("#DC2626", "two-wheeler, then pedestrian", "0.32 s", "22 km/h", "on"),
            ("#F97316", "car, then two-wheeler", "1.08 s", "17 km/h", "")]
    return '<div class="lp-queue">' + "".join(f'<div class="{o}"><i style="background:{c}"></i><span>{w}</span><b>{g}<span class="sep">·</span>{v}</b></div>'
                                              for c, w, g, v, o in rows) + "</div>"


def _bento():
    return ('<section class="lp-sec" id="product"><div class="wrap"><div class="lp-center" data-r>'
            '<span class="lp-eyebrow mono">The product</span>'
            '<h2 class="lp-h2">Everything an engineer needs to act.</h2>'
            '<p class="lp-sub">Six steps in one app, from a video file to a ranked list of crossings and proof that a fix worked.</p></div>'
            '<div class="lp-bento">'
            '<article class="lp-card c4" data-r><span class="tag mono">Site safety card</span>'
            '<h3>Rank crossings by risk, not by headlines.</h3>'
            '<p>Near-misses per 1,000 pedestrian crossings and per hour, 85th-percentile speed against the posted limit, '
            'and a map of where conflicts happen.</p>'
            f'<img class="lp-shot" src="{MEDIA}/site_card.webp" alt="SafeGap site safety card for the Cuttack sample: rates, speeds and the event map" loading="lazy"></article>'
            '<article class="lp-card c2" data-r style="--d:.08s"><span class="tag mono">Human review</span>'
            '<h3>Every count has a clip.</h3><p>Four seconds around each event, people blurred, most dangerous first. Confirm or reject.</p>'
            '<figure class="lp-clip"><img src="' + MEDIA + '/review_clip.jpg" alt="The moment of a critical near-miss in its review clip, people blurred" loading="lazy">'
            '<i class="hit" style="left:50%;top:77%"></i><figcaption><span class="sev">Critical</span><b>PET 0.32 s</b><small>closing 22 km/h</small></figcaption>'
            '<div class="acts"><span class="yes">Confirm</span><span class="no">Reject</span></div></figure>' + _queue() + '</article>'
            '<article class="lp-card c2" data-r><span class="tag mono">Speed-aware</span>'
            '<h3>Graded by speed, not just time.</h3><p>A close call counts only if the two were closing fast enough to injure.</p>'
            '<div class="lp-viz"><div class="gauge2"><div class="fill"></div><div class="floor"></div></div>'
            '<div class="gscale"><span>0</span><span><b>15 km/h floor</b></span><span><b style="color:#E5484D">22 km/h</b> counted</span><span>50</span></div></div></article>'
            '<article class="lp-card c2" data-r style="--d:.08s"><span class="tag mono">Exposure</span>'
            '<h3>Fair to busy roads.</h3><p>Rates per 1,000 crossings, so a crowded day does not look more dangerous than it is.</p>'
            '<div class="lp-viz"><div class="bars">'
            '<div class="row">Per hour<span class="track"><i style="width:40%;background:#9AA19A"></i></span><b>quiet</b></div>'
            '<div class="row"><span></span><span class="track"><i style="width:80%;background:#9AA19A;transition-delay:.15s"></i></span><b>busy</b></div>'
            '<div class="row">Per 1,000<span class="track"><i style="width:40%;background:#0A6B4C;transition-delay:.3s"></i></span><b>quiet</b></div>'
            '<div class="row"><span></span><span class="track"><i style="width:40%;background:#0A6B4C;transition-delay:.45s"></i></span><b>busy</b></div>'
            '</div><div class="gscale"><span>Illustration: twice the traffic, same risk per crossing</span></div></div></article>'
            '<article class="lp-card c2" data-r style="--d:.16s"><span class="tag mono">Before / after</span>'
            '<h3>Proof in weeks, not years.</h3><p>Film again after a fix; SafeGap reports the change with a 95% interval.</p>'
            '<div class="lp-viz"><div class="ci"><div class="axis"></div><div class="one"></div><div class="span"></div><div class="pt"></div></div>'
            '<div class="gscale"><span>fewer near-misses</span><span>Illustration</span><span>more</span></div></div></article>'
            '</div></div></section>')


def _evidence():
    rings = [("#0A6B4C", 1.2, 1, "km/h", 16 / 17, "speed error for the same vehicle at a busy junction (16 of 17 vehicles)"),
             ("#0A6B4C", 88, 0, "%", .88, "of the near-misses SafeGap reports match a hand-labelled close call (22 of 25)"),
             ("#E5484D", 44, 0, "%", .44, "of labelled near-misses found at 15+ km/h: counts are a lower bound")]
    body = "".join(
        f'<div class="lp-ring" data-r style="--d:{i * .08:.2f}s"><svg viewBox="0 0 100 100" aria-hidden="true"><circle class="bg" cx="50" cy="50" r="42"/>'
        f'<circle class="fg" cx="50" cy="50" r="42" stroke="{c}" style="--off:{264 * (1 - k):.0f}"/></svg>'
        f'<div><div class="num"><span data-to="{v}" data-dec="{d}">{v:.{d}f}</span>{_unit(s)}</div><p>{p}</p></div></div>'
        for i, (c, v, d, s, k, p) in enumerate(rings))
    fails = [("#E5484D", "Night and rain: not tested yet"), ("#E5484D", "Rural highways: not tested yet"),
             ("#F97316", "Dusk: 39% of road users detected"), ("#F97316", "Straight-down drone views fail"),
             ("#EAB308", "Rear-end conflicts not measured")]
    chips = "".join(f'<span><i style="background:{c}"></i>{t}</span>' for c, t in fails)
    return ('<section class="lp-sec" id="evidence"><div class="wrap"><div data-r>'
            '<span class="lp-eyebrow mono">Evidence</span>'
            '<h2 class="lp-h2">Honest numbers, checked against<br>hand-labelled tracks.</h2>'
            '<p class="lp-sub">Three held-out VisDrone2019-MOT clips; no threshold was tuned on them. Where it fails is part of the result.</p></div>'
            f'<div class="lp-ev">{body}</div><div class="lp-fails" data-r>{chips}</div></div></section>')


def _deploy():
    cards = [("Who runs it", "1 engineer", "The technical member of a District Road Safety Committee: PWD, NHAI or the traffic police. No CV expertise."),
             ("Kit cost", "₹3,500", "Tripod, power bank and a 30 m tape, with an existing phone and office laptop. Software and models are open source."),
             ("Proposed pilot", "5 crossings", "One district, peak and dusk footage, site cards in a week, then re-film the fixed site after 4-8 weeks.")]
    body = "".join(f'<div class="lp-dcard" data-r style="--d:{i * .08:.2f}s"><div class="mono">{h}</div><div class="big">{b}</div><p>{p}</p></div>'
                   for i, (h, b, p) in enumerate(cards))
    return ('<section class="lp-sec" id="deploy"><div class="wrap"><div data-r><span class="lp-eyebrow mono">Deploy</span>'
            '<h2 class="lp-h2">Built for a district, not a lab.</h2></div>'
            f'<div class="lp-deploy">{body}</div></div></section>')


def _end():
    return ('<footer class="lp-end"><div class="lp-grid"></div><div class="wrap">'
            '<div class="lp-end-cta" data-r><h2 class="lp-h2">Measure the danger<br>before the deaths.</h2>'
            '<p class="lp-sub">Open the bundled Cuttack sample: results are already computed, no model download needed.</p>'
            f'<div class="lp-ctas" style="animation:none"><a class="lp-btn primary" href="{SAMPLE}" target="_self">Open the sample site card {ARROW}</a>'
            f'<a class="lp-btn ghost" href="{REVIEW}" target="_self">Review its near-misses</a></div></div>'
            '<div class="lp-foot">'
            f'<div><a class="lp-brand" href="./" target="_self">{MARK}SafeGap</a><p class="about">Near-miss and speed audit of a crossing '
            'from one roadside video. Theme: protecting two-wheeler riders and pedestrians.</p></div>'
            '<div><h4>App</h4><a href="sessions" target="_self">Sessions</a><a href="calibrate" target="_self">Calibrate</a>'
            '<a href="process" target="_self">Process</a><a href="review" target="_self">Review</a>'
            '<a href="site-card" target="_self">Site card</a><a href="compare" target="_self">Compare</a></div>'
            '<div><h4>Docs (in the repo)</h4><ul><li>README.md</li><li>docs/method.md</li><li>docs/validation.md</li><li>docs/privacy.md</li></ul></div>'
            '<div><h4>Credits</h4><ul><li>Sample video: Psubhashish, Wikimedia Commons, CC BY-SA 3.0</li>'
            '<li>Validation: VisDrone2019-MOT (Zhu et al., TPAMI 2021)</li><li>Models: UVH-26 (IISc), YOLO11 (Ultralytics)</li></ul></div></div>'
            '<div class="lp-legal"><span>SafeGap<span class="sep">·</span>Road Safety Innovation Challenge and Hackathon 2027</span>'
            '<span>People are blurred in every clip<span class="sep">·</span>raw video stays on the laptop</span></div></div></footer>')


def _inner(css):
    return css.strip().removeprefix("<style>").removesuffix("</style>")


def page_css():
    """One style tag and nothing else: st.html then applies it to the whole page (it keeps only the first tag)."""
    return "<style>" + _inner(home.CSS) + _inner(CSS) + "</style>"


def page_body():
    """The page, with every SVG moved into the script: st.html's sanitiser drops inline SVG, the script puts it back.

    "<" is written as \\u003c inside the script, because the sanitiser also drops a script whose text looks like markup.
    """
    body = ('<div class="lp">' + _hero() + _stats() + _moment() + _how() + _bento() + _evidence()
            + _deploy() + _end() + '</div>')
    svgs = []

    def park(m):
        svgs.append(m.group(0))
        return f'<i data-svg="{len(svgs) - 1}"></i>'

    body = re.sub(r"<svg\b.*?</svg>", park, body, flags=re.S)
    return body + JS.replace("__SVG__", json.dumps(svgs).replace("<", "\\u003c"))
