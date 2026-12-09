# Open-Meteo Solar Forecast (GMH224 fork) v0.1.37.4 — Release Audit (ICS)

**Release type:** fix of a guard (day check labels), owner-approved 9 Dec 2026.
**Trigger:** learning state `paused`, "station not representative of the house (too many days rejected)", owner
screenshot 9 Dec; learning check +9.7 %; owner: "station is ok".

## 1. Finding (owner export of 7 Dec, 14 Oct – 6 Dec)

| Item | Evidence |
|---|---|
| Rejections | 7 days `not_representative` since 23 Nov, all *below* the band (ratio 0.31–0.58) |
| Not the station | the deficit appears under overcast as well (overcast-hour ratio Nov 0.90 / 0.82 → 1–6 Dec 0.50 / 0.62), where neither station position nor shading matters |
| Not geometry | 3 Dec (night −4.2 °C, sun 09–11 h up to 308 W/m²): East, South and West arrays all at 0.20–0.34 of the model until noon; no obstacle shades three orientations at midday all day. Owner: trees only east (morning) and west (evening) |
| Temperature signature | daytime mean ≤ 2 °C: median ratio 0.59 (9 days), > 5 °C: 0.82 (34 days); same weeks, mild days normal (24 Nov 1.08, 2 Dec 0.77). 29 Nov (frozen all day): 0.87 → 0.35, back to 0.91 in the hour the temperature crossed 0 °C. 2 Dec (frosty night, +5.8 °C by day, full sun): normal from 09 h |
| Conclusion | panels covered by hoar frost or rime (possibly thin snow; the owner is abroad and could not check). A panel-side cause like snow |
| Design flaw | the day check had one label for "production far from the model", which the station guard of 0.1.37.3 read as "station unlike the house" (DEVELOPER rule 21) |

## 2. Change

| # | Rule |
|---|---|
| 1 | new day status `frost`: ratio below the band **and** station minimum temperature of the local night and morning (00:00–12:00) ≤ 0 °C; detail `night_min_c` |
| 2 | the station guard counts `not_representative` only (frost is decided, not rejected) |
| 3 | at startup, stored `not_representative` days are judged again from their stored ratios with the same rule (no group above the band, lowest group ratio below it); event `days_rejudged`; station check and state evaluated again |
| 4 | a day above the band, a mild night, or missing temperatures stay `not_representative` as before |

Files: `learning.py` (`DAY_FROST`, `night_min_temperature`, `_low_or_unrepresentative`, `rejudge_frost_days`),
`learning_hub.py` (`_async_rejudge_frost`, startup step), tests, docs, `manifest.json` 0.1.37.4.

## 3. Replay of the owner's data with the new code

- Re-judging the stored decisions: exactly 26, 28 Nov, 3, 4, 6 Dec become `frost` (nights −1.1, −0.5, −4.2,
  −0.8, −2.2 °C); 23 Nov and 1 Dec (nights +2.1 / +2.7 °C) stay `not_representative`.
- A fresh day check over every day since 14 Oct differs from the stored decisions on exactly these five days.
- Station check at 7 Dec: rejected 9/28 → 4/28; r 0.89 unchanged; representative.

## 4. Safety analysis (ICS)

| Concern | Assessment |
|---|---|
| Can a bad station hide behind `frost`? | Only on days with a frosty night *and* too little production. A station that sees too much light on mild days, or too little (ratio above the band), stays `not_representative`; the correlation over accepted days is unchanged; the learning check against real production stays the independent guard |
| Learning content | frost days were excluded before and still are; nothing new enters the learning |
| Store | one new status value; no schema change; older versions would quarantine a store with `frost` (downgrade not supported, as for every added status) |
| Forecast | unchanged; it still overestimates frost mornings (open point) |

## 5. Verification

828 tests passing (+156 subtests), with the privacy guard (`confidential.md` present); pyflakes clean; mypy 38 (the known set). New tests: 19 in `tests/test_v0_1_37_4_frost.py`. Mutations M396–M409: 14/14 caught. All 179 earlier mutants in `learning.py` and `learning_hub.py`: 177 caught, 2 equivalent as documented (M117, M124). Record: `tests/mutation/mutation_results_0.1.37.4.json`.

## 6. Owner actions

1. Release `v0.1.37.4`, HACS redownload, restart. Event `days_rejudged` lists the re-judged days; the state
   should return to `applied`.
2. The evidence sensor's `days_last_28` shows `frost` as its own count.

## 7. Open points

- Frost derating of the forecast (cold, damp nights) — after a few weeks of `frost` days to calibrate.
- Warm-day level 0.82 and morning losses (trees east) — low-sun work in January.
