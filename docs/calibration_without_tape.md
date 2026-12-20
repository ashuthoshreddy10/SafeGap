# Calibrating footage you did not film

With no tape, build ground coordinates from road features whose size you can justify,
then report the result as approximate.

## Sources of known distances, best first
1. **Something in the video's own documentation** (camera height, a site plan, a stated lane width).
2. **Road markings.** Measure them on satellite imagery: Google Earth Pro's ruler, if you can
   identify the location. Otherwise use standard dimensions from IRC:35 (road markings) and state
   which value you assumed. Check the code yourself before quoting numbers.
3. **Lane width.** Count lanes and take kerb-to-kerb width from satellite imagery, or assume a
   lane width you state explicitly.
4. **Vehicles as rulers.** Pick a common model (e.g. a city bus or an auto-rickshaw), look up its
   length from the manufacturer's spec sheet, and use the front and rear contact points of a
   stationary one. Least accurate; use only to fill gaps.

## Procedure
1. Pick 5-6 ground points spread across the area you will measure (kerb corners, marking ends).
2. Put one at (0, 0). Lay X along the road, Y across it.
3. Write each point's X, Y from the dimensions above; keep a table of which source each value came from.
4. Enter them on the Calibrate page; aim for RMSE under 0.3 m. Drop the worst point if one is far off.
5. **Uncertainty check:** scale all world points by 0.9 and 1.1, re-run, and report how speeds change.
   Speeds scale linearly with the metre scale; PET (seconds) barely changes. Say this in the README.

## What to write in the results
"Calibration is approximate (no field measurement). A +/-10% scale error moves speeds by +/-10%
and leaves PET essentially unchanged."
