# Privacy and data handling

SafeGap films public roads, so its footage contains people. This page describes what the software stores and protects, and what a deploying agency still has to decide. It is a design note, not legal advice: an agency should check its own obligations, including under India's Digital Personal Data Protection Act, 2023, with its legal team.

## What SafeGap stores

| File | Contains people? | Notes |
| --- | --- | --- |
| `video.mp4` (session input) | Yes: faces, number plates | The raw recording. The most sensitive file. |
| `out/detections.csv`, `trajectories.csv` | No images | Boxes and positions with anonymous track numbers. No identity, face or plate. |
| `out/clips/event_*.mp4` | Blurred | Pedestrians blurred whole; two-wheeler boxes blurred over their top 55%, where the rider's head is. |
| `out/frame.jpg` | Yes, unblurred | One still frame, for the site map. |
| `out/events.csv`, `summary.json`, `review.csv` | No | Counts, times, speeds, review decisions. |

## Built-in protections
- Everything runs offline on the agency's own laptop. No footage is sent to any server.
- Event clips, the files people watch and share, blur pedestrians and riders.
- SafeGap measures movement, not identity: it never reads number plates or recognises faces.

## Gaps an agency must close
1. **Number plates and car occupants are not blurred** in clips; there is no reliable open Indian plate detector bundled. Do not publish clips outside the team without checking them.
2. **The raw video and `frame.jpg` are unblurred.** Recommended practice: keep raw video only until processing and review are finished (for example, 30 days), then delete it, and keep only the `out/` folder. The results, site card and before/after comparison need nothing else.
3. **Purpose and notice:** film for road-safety assessment only, and say so in a visible sign at the filming point where practical.
4. **Access:** keep session folders on an encrypted drive, available only to the audit team.

## Licences that matter for deployment
- YOLO11 (person detector) is AGPL-3.0. Running SafeGap internally is fine; offering it to others as a network service triggers AGPL's source-sharing terms. Keeping the whole project open source satisfies them, or a commercial Ultralytics licence avoids them.
- UVH-26 weights are Apache-2.0.
