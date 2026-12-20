"""The timed crossing: a live top-down scene where a near-miss happens and its post-encroachment time is read out.

Pure HTML/CSS/SVG (no JS). One 8-second loop: a pedestrian clears a spot on the zebra (t1), a two-wheeler reaches the
same spot 0.70 s later (t2), and the gap is read out. Used by the landing page (landing.py). Respects
prefers-reduced-motion (shows the frozen moment instead). Keyframes rise/fade come from app.py's stylesheet.
"""

CSS = """<style>
/* the scene */
.scene-wrap {position: relative; border-radius: .9rem; overflow: hidden; border: 2px solid #25282B;
             box-shadow: 0 18px 40px -22px rgba(37, 40, 43, .55); animation: rise 1s .25s var(--ease) both;}
.scene {display: block; width: 100%; height: auto;}
.scene text {font-family: Overpass, sans-serif;}
.loop {animation-duration: 8s; animation-iteration-count: infinite; animation-timing-function: linear;}
.ped {animation-name: ped;}
.bike {animation-name: bike;}
.bus {animation-name: bus;}
.car {animation-name: car;}
.cell {animation-name: cell;}
.t1 {animation-name: t1;}
.t2 {animation-name: t2;}
.readout {animation-name: readout;}
.gapbar {transform-box: fill-box; transform-origin: left; animation-name: gapbar;}
.flash {transform-box: fill-box; transform-origin: center; animation-name: flash;}
.trail {animation-name: trail;}
@keyframes ped {0% {transform: translate(600px, 110px); opacity: 0;} 3% {opacity: 1;}
  60% {transform: translate(600px, 480px); opacity: 1;} 66%, 100% {transform: translate(600px, 480px); opacity: 0;}}
@keyframes bike {0%, 18% {transform: translate(-120px, 225px);} 30.6% {transform: translate(600px, 225px);}
  43%, 100% {transform: translate(1320px, 225px);}}
@keyframes bus {0%, 60% {transform: translate(-220px, 222px);} 94%, 100% {transform: translate(1420px, 222px);}}
@keyframes car {0%, 55% {transform: translate(1300px, 352px);} 100% {transform: translate(-150px, 352px);}}
@keyframes cell {0%, 15% {fill: rgba(244, 180, 0, 0); stroke: rgba(244, 180, 0, .55);}
  15.4%, 21.9% {fill: rgba(244, 180, 0, .55); stroke: #F4B400;}
  22.2%, 30.4% {fill: rgba(215, 38, 30, .18); stroke: #D7261E;}
  30.6% {fill: rgba(215, 38, 30, .85); stroke: #D7261E;}
  42%, 100% {fill: rgba(244, 180, 0, 0); stroke: rgba(244, 180, 0, .55);}}
@keyframes t1 {0%, 21.5% {opacity: 0; transform: translateY(6px);} 22.5%, 88% {opacity: 1; transform: none;} 92%, 100% {opacity: 0;}}
@keyframes t2 {0%, 30.2% {opacity: 0; transform: translateY(6px);} 31.2%, 88% {opacity: 1; transform: none;} 92%, 100% {opacity: 0;}}
@keyframes readout {0%, 19% {opacity: 0; transform: translateY(-10px);} 21.5%, 88% {opacity: 1; transform: none;} 93%, 100% {opacity: 0;}}
@keyframes gapbar {0%, 21.9% {transform: scaleX(0);} 30.6%, 100% {transform: scaleX(1);}}
@keyframes flash {0%, 30.4% {transform: scale(.4); opacity: 0;} 30.6% {transform: scale(1); opacity: .9;} 40%, 100% {transform: scale(3.2); opacity: 0;}}
@keyframes trail {0%, 18% {stroke-dashoffset: 720; opacity: 0;} 19% {opacity: .9;} 30.6% {stroke-dashoffset: 0; opacity: .9;}
  60%, 100% {stroke-dashoffset: 0; opacity: 0;}}
.val {animation-name: val;}
@keyframes val {0%, 30.4% {opacity: 0;} 31%, 88% {opacity: 1;} 93%, 100% {opacity: 0;}}
.wait {animation-name: wait;}
@keyframes wait {0%, 21.5% {opacity: 0;} 22%, 30.3% {opacity: 1;} 30.6%, 100% {opacity: 0;}}

@keyframes lift {from {transform: translateY(105%);}}
</style>"""


def _scene():
    zebra = "".join(f'<rect x="560" y="{y}" width="80" height="18" rx="2" fill="#F1F2EF"/>' for y in range(168, 410, 34))
    return (
        '<div class="scene-wrap"><svg class="scene" viewBox="0 0 1200 520" role="img" '
        'aria-label="Top-down crossing: a pedestrian clears a spot on the zebra and a two-wheeler reaches the same spot '
        '0.70 seconds later. That gap is the post-encroachment time, critical because it is under one second.">'
        # ground, kerbs, road
        '<rect width="1200" height="520" fill="#DADDD6"/>'
        '<rect y="0" width="1200" height="150" fill="#E7E9E4"/><rect y="420" width="1200" height="100" fill="#E7E9E4"/>'
        '<rect y="144" width="1200" height="8" fill="#B9BEB6"/><rect y="418" width="1200" height="8" fill="#B9BEB6"/>'
        '<rect y="152" width="1200" height="266" fill="#2F3337"/>'
        '<line x1="0" x2="1200" y1="163" y2="163" stroke="#F1F2EF" stroke-width="3" opacity=".7"/>'
        '<line x1="0" x2="1200" y1="407" y2="407" stroke="#F1F2EF" stroke-width="3" opacity=".7"/>'
        '<line x1="0" x2="1200" y1="285" y2="285" stroke="#F4B400" stroke-width="4" stroke-dasharray="44 30"/>'
        + zebra +
        # the measured spot and the two-wheeler's path
        '<line class="trail loop" x1="-120" x2="600" y1="225" y2="225" stroke="#D7261E" stroke-width="3" '
        'stroke-dasharray="720" stroke-dashoffset="0" stroke-linecap="round"/>'
        '<rect class="cell loop" x="580" y="205" width="40" height="40" rx="4" stroke-width="3" stroke-dasharray="6 4" fill="none" stroke="#F4B400"/>'
        '<circle class="flash loop" cx="600" cy="225" r="22" fill="none" stroke="#D7261E" stroke-width="5"/>'
        # ambient traffic
        '<g class="bus loop" transform="translate(-220 222)"><rect x="-85" y="-24" width="170" height="48" rx="7" fill="#0A6B4C"/>'
        '<rect x="58" y="-19" width="20" height="38" rx="3" fill="#BFD9CF"/><rect x="-70" y="-16" width="110" height="32" rx="3" fill="#0E8460"/></g>'
        '<g class="car loop" transform="translate(1300 352)"><rect x="-46" y="-21" width="92" height="42" rx="10" fill="#3B82C4"/>'
        '<rect x="-36" y="-16" width="18" height="32" rx="4" fill="#CFE0F1"/><rect x="14" y="-16" width="14" height="32" rx="3" fill="#2E6AA3"/></g>'
        # the two road users of the near-miss
        '<g class="bike loop" transform="translate(470 225)"><rect x="-30" y="-8" width="60" height="16" rx="8" fill="#F1F2EF"/>'
        '<rect x="22" y="-11" width="5" height="22" rx="2" fill="#9AA19A"/><circle cx="-2" cy="0" r="10" fill="#D7261E" stroke="#25282B" stroke-width="2.5"/></g>'
        '<g class="ped loop" transform="translate(600 300)"><ellipse rx="17" ry="10" fill="#F4B400" stroke="#25282B" stroke-width="2.5"/>'
        '<circle r="7" fill="#25282B"/></g>'
        # tags at the spot
        '<g class="t1 loop"><rect x="410" y="176" width="150" height="30" rx="15" fill="#F4B400"/>'
        '<text x="485" y="197" text-anchor="middle" font-size="16" font-weight="800" fill="#25282B">t1: spot cleared</text></g>'
        '<g class="t2 loop"><rect x="640" y="240" width="168" height="30" rx="15" fill="#D7261E"/>'
        '<text x="724" y="261" text-anchor="middle" font-size="16" font-weight="800" fill="#FFFFFF">t2: two-wheeler in</text></g>'
        # readout card on the far footpath
        '<g class="readout loop"><rect x="770" y="16" width="410" height="118" rx="12" fill="#FFFFFF" stroke="#25282B" stroke-width="2.5"/>'
        '<text x="792" y="48" font-size="17" font-weight="700" fill="#535A52">Post-encroachment time</text>'
        '<text class="wait loop" x="792" y="96" font-size="40" font-weight="800" fill="#9AA19A">timing the gap</text>'
        '<g class="val loop"><text x="792" y="98" font-size="46" font-weight="800" fill="#25282B">0.70 s</text>'
        '<rect x="955" y="70" width="104" height="30" rx="15" fill="#D7261E"/>'
        '<text x="1007" y="91" text-anchor="middle" font-size="16" font-weight="800" fill="#FFFFFF">critical</text></g>'
        '<rect x="792" y="114" width="366" height="6" rx="3" fill="#E3E6E1"/>'
        '<rect class="gapbar loop" x="792" y="114" width="85" height="6" rx="3" fill="#D7261E"/>'
        '<line x1="914" x2="914" y1="109" y2="125" stroke="#25282B" stroke-width="2"/></g>'
        '<text x="24" y="500" font-size="15" font-weight="700" fill="#6B716A">Illustration of one event. Counted when closing at 15 km/h or more: under 1 s critical, under 2 s serious, up to 3 s potential.</text>'
        '</svg></div>'
    )


CSS = CSS.replace("</style>", "@media (prefers-reduced-motion: reduce) {.scene .wait {display: none;}}\n</style>")
