# Open-Meteo Solar Forecast (GMH224 fork) — v0.1.33.x Architecture (ICS)

**Feature:** local weather source — PV forecast from Home Assistant entities
(SwissWeather Fusion ≥ 0.3.3) instead of the Open-Meteo API; from 0.1.33.3
also a hybrid of both.
**Date:** 6 October 2026 (0.1.33.2), updated 6 October 2026 (0.1.33.3, 0.1.33.4), 11 October 2026 (0.1.33.5), 13 October 2026 (0.1.34), 17 November 2026 (0.1.37.1), 18 November 2026 (0.1.37.2), 27 November 2026 (0.1.37.3), 9 December 2026 (0.1.37.4), 17 December 2026 (0.1.37.5)
**Companion documents:**
[`omsf_v0.1.33.2_release_audit.md`](omsf_v0.1.33.2_release_audit.md) (what changed, defects, safety analysis),
[`omsf_v0_1_33_2_ICS_quality_bug_testing_report.md`](omsf_v0_1_33_2_ICS_quality_bug_testing_report.md) (tests, mutation record, gaps),
[`DEVELOPER.md`](DEVELOPER.md) (module map, how to run tests).

---

## 0m. Update for 0.1.37.5 — skill-gate window; Home Assistant 2026.12

| ID | Requirement | Measure |
|---|---|---|
| R72 | the skill gate judges a fixed amount of clean evidence, not a calendar window that winter empties | window 28 → up to 56 days (steps of 7) until 14 clean days |
| R73 | old evidence never outvotes recent evidence | last 28 days: improvement ≥ 0 %; at least 7 clean days when the window grew |
| R74 | the integration uses no Home Assistant name for its own data and no API announced for removal | `group_name`; test run on HA 2026.12 without "Detected that …" or deprecation notices from our code |

| ID | Failure | Effect |
|---|---|---|
| F46 | many excluded days (frost, fog) | gate looks further back; still needs 14 clean days and recent confirmation, else paused/collecting as before |

## 0l. Update for 0.1.37.4 — frost days

| ID | Requirement | Measure |
|---|---|---|
| R71 | a day the panels were covered (frost, rime) is excluded from learning and not blamed on the station | status `frost`: production below the band after a night ≤ 0 °C; not counted by the station guard; stored rejections re-judged once |

| ID | Failure | Effect |
|---|---|---|
| F45 | frost on the panels | day `frost`, excluded; learning continues |

## 0k. Update for 0.1.37.3 — station check over accepted days

| ID | Requirement | Measure |
|---|---|---|
| R70 | the station check detects a station systematically unlike the house, not single days the day check already excluded | correlation over accepted days; window 14 → 28 days below 40 blocks; pause when > 1/3 of ≥ 7 decided days are not representative |

| ID | Failure | Effect |
|---|---|---|
| F23 (revised) | station not representative: r < 0.85 on accepted days, or > 1/3 of the decided days rejected | state `paused`, forecast raw; reason names which rule |

## 0j. Update for 0.1.37.2 — nightly timer

| ID | Requirement | Measure |
|---|---|---|
| R68 | every timer job starts on the event loop | `@callback` on all timer functions, checked by a test independent of the Python version |
| R69 | a missing nightly run is detected and repaired without the owner | the hourly run catches up a nightly run older than 26 h; event `nightly_overdue` |

| ID | Failure | Effect |
|---|---|---|
| F44 | nightly timer lost or failing | learning frozen at its last values (still applied, no data lost) for at most 26 h + 1 h, then caught up |

## 0i. Update for 0.1.37.1 — external review of 0.1.37.0

Review: `OMSF_v0_1_37_0_ICS_Quality_Review.md` (independent, source-based; not in the repository); answer and
verification: [`omsf_v0.1.37.1_release_audit.md`](omsf_v0.1.37.1_release_audit.md). No new function; the
requirements below sharpen existing ones.

| ID | Requirement | Measure |
|---|---|---|
| R61 | a day's quality check never passes for lack of data | ratio over the hours with station light and model, ≥ 80 % of daylight; late station hours modelled (ICS-01) |
| R62 | every use of the inverter limit follows the forecast's rule | `house_ghi.effective_ac_limit_w` (per array, shared, none) (ICS-02) |
| R63 | every failed external answer is counted and follows the retry rule | body not JSON → failure, one retry (ICS-03) |
| R64 | stored derived results are validated field by field; malformed ones are recomputed, not trusted | `learning.gate_problem`, event `store_repaired` (ICS-04) |
| R65 | stored times carry their zone | retained forecast and snow hold reject naive times (ICS-05, ICS-06) |
| R66 | a hold survives a restart with its original age | snow depth stored with its time and sensor (ICS-06) |
| R67 | a cache follows content | shading cache by SHA-256 (ICS-07) |

| ID | Failure | Effect |
|---|---|---|
| F41 | station hour missing on a day | ratio judged over the rest (≥ 80 %), else unchecked as before |
| F42 | stored check result malformed | dropped, learning not applied until the next nightly check |
| F43 | stored snow value implausible | ignored; snow from the sensor or 0 after 24 h as before |

## 0h. Update for 0.1.37 — Solcast as a second light forecast

Design record: [`OMSF_v0_1_37_Solcast_Blend_Spec.md`](OMSF_v0_1_37_Solcast_Blend_Spec.md); release audit:
[`omsf_v0.1.37.0_release_audit.md`](omsf_v0.1.37.0_release_audit.md).

The hub gains its first outbound connection of its own (Solcast hobbyist API) and a learned combination stage
between the weather learning and the same-day correction.

| ID | Requirement | Measure |
|---|---|---|
| R57 | the external API is used within its terms and budget | slots, per-UTC-day budget counted before sending, reserve for one retry, no retry on authorisation errors |
| R58 | the API key is a secret | only in the hub options (password field); redacted in diagnostics; never stored elsewhere or exported |
| R59 | a second forecast never acts unproven | learned weight from 0, out-of-sample check, owner switch, nightly re-check |
| R60 | Solcast faults do not reach the forecast | missing/old/invalid answers → ours alone; any failure → forecast unchanged |

| ID | Failure | Effect |
|---|---|---|
| F37 | Solcast unreachable or busy | one retry; afterwards the hour uses ours; event after 3 failures |
| F38 | key or site wrong | no retry; state shows the error; forecast unchanged |
| F39 | answer malformed | rejected as a whole, not stored |
| F40 | combination learned on few days | weight pulled to 0; check needs 14 days |

## 0g. Update for 0.1.36 — measured light at the house

Design record: [`OMSF_v0_1_36_House_GHI_Spec.md`](OMSF_v0_1_36_House_GHI_Spec.md); interface:
[`docs/house_ghi_interface.md`](docs/house_ghi_interface.md); release audit:
[`omsf_v0.1.36.0_release_audit.md`](omsf_v0.1.36.0_release_audit.md).

The hub becomes a *data source* for another integration: it publishes the light at the house (GHI, 15 min) with
an OPC-UA-style quality. New module `house_ghi.py` (pure); the hub assesses each window after its counters
reported; new store section `house_ghi` (2 years).

| ID | Requirement | Measure |
|---|---|---|
| R52 | the value never depends on a forecast or on learning | separate response curves on synthetic light with measured temperature; no stage-1/stage-2/same-day input; tested (M289) |
| R53 | a doubtful value is never published as good | quality rules, first match; bad → `unavailable`; validation rejects a bad window with a value |
| R54 | consumers can rely on the method | `VERSION` recorded with date; export per window with its version |
| R55 | history independent of the recorder | own store, 760 days, nightly export; survives a full reset |
| R56 | a new same-day signal is served before decisions | member refresh (≤ 60 s) in the 5-minute run |

| ID | Failure | Effect |
|---|---|---|
| F33 | counter missing or late | window waits ≤ 30 min, then bad `counter`; sensor unavailable |
| F34 | station temperature missing | 10 °C assumed, quality uncertain `temperature` |
| F35 | member model fails | step fails, logged; no window stored for the run; retried next run |
| F36 | member refresh hangs | bounded to 60 s; decisions recorded with the reports at hand |

## 0f. Update for 0.1.35.1 — station check and same-day signal

Release audit: [`omsf_v0.1.35.1_release_audit.md`](omsf_v0.1.35.1_release_audit.md). Three fixes from the owner's
first 14 days of data, no new behaviour:

| ID | Change | Safety effect |
|---|---|---|
| R49 | station check (F23) on production vs the members' model on station light, 3-hour sums, limit unchanged | learning no longer paused by passing clouds; a station that is systematically unlike the house still pauses it |
| R50 | same-day signal from one band (0.3 kWh clear-sky minimum kept) | a signal exists at sunrise + 1 h, the battery decision time |
| R51 | newest band without counter reading → window one band earlier | no intermittent loss of the signal at :00/:30; an older missing band still refuses it |

## 0e. Update for 0.1.35 — same-day correction

Design record: [`OMSF_v0_1_35_Same_Day_Spec.md`](OMSF_v0_1_35_Same_Day_Spec.md); companion documents
[`omsf_v0.1.35.0_release_audit.md`](omsf_v0.1.35.0_release_audit.md),
[`omsf_v0_1_35_0_ICS_quality_bug_testing_report.md`](omsf_v0_1_35_0_ICS_quality_bug_testing_report.md).

**Why.** The owner's battery automation sizes the charge limit at sunrise + 1 h (2027: also at checkpoints until
the planned start). Errors that do not repeat (a closed deck the models expected to clear) are invisible to the
weather learning but visible in the inverters' production from the first hour.

**What.** New pure module `same_day.py`; the hub gains a 5-minute run (response curves of the members' own model on
clear-sky-shaped light, counter bands, the measured clear-sky-index error ê, decision records), a nightly step
(persistence table β/σ per lead bucket and situation, own check), a switch and three sensors. Members apply the
correction on top of the forecast they would otherwise serve and publish `watts_cautious` once enough days exist.
Stage 1's skill check now judges the decision forecast (sunrise + 1 h) instead of 06:00 (algorithm 3, store
schema 3).

```
energy counters ──► hub (5 min): bands ─┐
members' model on clear-sky light ──────┼─► ê (one number, all groups) ─► member refresh (10 min):
members' served light (k_fc) ───────────┘        k̂ = k_fc + β(Δ)·ê ─► light shift ─► estimate (shadow / served)
nightly: usable days ─► β, σ (no look-ahead) ─► check (7 days, ≥ 5 %, 5 of 7) ─► served only if passed AND switch on
```

**New requirements (traceability).**

| ID | Requirement | Verified by |
|---|---|---|
| R42 | SDC served only with its check passed and its switch on; never on past hours or other days | `test_served_only_with_check_passed_and_switch_on`, `test_plan_touches_only_todays_remaining_hours`; M229, M230, M253, M254, M262 |
| R43 | ê from the house's production through the members' own model (response-curve inversion), one value for all groups, valid only with ≥ 0.3 kWh clear-sky energy in the window | `test_signal_by_hand`, `test_signal_refused_*`, `test_grey_morning_*`; M221–M224, M228 |
| R44 | Persistence learned by least squares, shrunk toward a 3-h prior, bounded, no look-ahead; matches the error model | `test_learn_table_by_hand`, `test_learned_persistence_matches_the_error_model`; M233–M237 |
| R45 | Cautious bands at the 20th percentile, never above the served bands, only after 10 usable days, coverage shown | `test_corrected_and_cautious_index_by_hand`, `test_cautious_*`; M220, M247, M263 |
| R46 | Untrusted counters: unit, sign, step bound, freshness | `test_band_energy_rules`, `test_counter_readings_*`, `test_a_band_waits_*`; M225–M227, M257, M258, M260 |
| R47 | Decision forecast at sunrise + 1 h for stage 1; SDC judged at sunrise + 1 h, 10:00, 12:00 | `test_sunrise_by_hand`, `test_decision_*`, `test_eval_decisions`, `test_gate_by_hand`; M158, M238–M244, M248 |
| R48 | Fail-safe: stale or failed signal never used; waiting for members is not a failure | `test_a_failing_run_*`, `test_nothing_happens_before_sunrise_*`; M255, M256, M261 |

**New failure modes.**

| ID | Condition | Behaviour |
|---|---|---|
| F28 | Energy counter missing, stale, negative or jumping | band unknown, signal invalid ("no counter reading"), no correction |
| F29 | A member has not refreshed today (after restart) | run waits ("waiting for member refresh"), no correction |
| F30 | Model run for the response curves fails | run fails visibly (event, `last_same_day`), signal cleared, no correction |
| F31 | Same-day section malformed | the whole store is quarantined as in F25 |
| F32 | Store of schema 2 (0.1.34.x) | migrated: 06:00 records dropped (not comparable), everything measured kept, same-day section empty, switch off; event `migrated` |

**New limitations.** L-D1 the correction rests on the PV model's response to light; a large model error (snow on
the modules, a new shadow) appears as weather and is corrected only for today. L-D2 Haurwitz clear sky is generic;
very clear days saturate at k = 1.05 on both sides. L-D3 decision times missed while Home Assistant was down are not
recorded later. L-D4 one ê for all groups: a shadow on one array only is averaged with the others.

## 0d. Update for 0.1.34 — learning hub

Design record (algorithms, parameters, rationale):
[`OMSF_v0_1_34_Learning_Spec.md`](OMSF_v0_1_34_Learning_Spec.md); companion
documents [`omsf_v0.1.34_release_audit.md`](omsf_v0.1.34_release_audit.md),
[`omsf_v0_1_34_ICS_quality_bug_testing_report.md`](omsf_v0_1_34_ICS_quality_bug_testing_report.md);
user reference: README, section *Learning from experience*.

**0.1.34.2:** total cloud as a sixth predictor; stage 2 by sky type × estimated
cell temperature (9 cells), heavily shaded hours (> 10 % geometry loss) left out
via an unshaded model re-run; two-year memory (retention 760 d, half-life 90 d,
floor 0.1, season floor 0.7); store schema 2 with migration (F27). Audit
`omsf_v0.1.34.2_release_audit.md`, tests `omsf_v0_1_34_2_ICS_quality_bug_testing_report.md`.

**Why.** Cloudy-day errors are mainly weather-forecast errors (fog/stratus;
6–11 Oct 2026: −21 % … +106 % per day, clear days ±1 %). They are
systematic for recognisable situations, so they can be learned — provided
the truth is measured independently of the PV model: SwissWeather Fusion
0.3.4 exposes the nearest MeteoSwiss station's pyranometer (global and diffuse).

**Where it sits.** A second config-entry type owns the `LearningHub`. The
hub never touches the library; it changes the *input* of the local
synthesis, the same seam the shading uses for the response:

```
Fusion series ─► LocalWeatherReader.async_snapshot ─┬─► library (raw estimate)
                                                    └─► hub.async_correct_snapshot ─► library (corrected estimate)
                     coordinator serves the corrected one only in hub state "applied"
Station sensor ──► hub (10-min samples → hours)      Recorder statistics ──► hub (production per group)
weather.get_forecasts ──► hub hourly run (xx:25): predictors, corrections, archive
hub nightly run (03:30): production, model-from-station, day decisions, stage 2, gate, export
```

**Ownership and concurrency (owner request, 13 Oct 2026).** Each entry owns
its runtime object in `ConfigEntry.runtime_data` (coordinator or hub);
`runtime.py` types them and resolves cross-entry references only for loaded
entries. The coordinator is constructed with its `config_entry`. Sensors
have `PARALLEL_UPDATES = 0` (pushed by coordinator/hub), switches `1`. The
hub holds one lock for its runs and for owner actions; computations run in
the executor on `LearningData.view()` (copies of every container the event
loop may change meanwhile); `to_json()` runs in the loop, serialisation and
export in the executor; recorder access only via the recorder's executor.

**New requirements.**

| ID | Requirement | Verified by |
|---|---|---|
| R34 | Without hub/group and in every non-`applied` state the served forecast is unchanged | `test_member_forecast_is_unchanged_while_not_applied`, `test_entry_without_hub_or_group_behaves_as_before`; M170, M174 |
| R35 | Corrections act only with gate passed **and** owner switch on; automatic fallback on a failed gate | state matrix, `test_applied_corrections_change_the_served_forecast`; M155–M157, M160, M162 |
| R36 | Learner faults never fail or block a forecast (30 s bound) | `test_failing_correction_*`, `test_slow_correction_*`, `test_corrupt_store_*`; M171–M173, M178 |
| R37 | No look-ahead; stored corrections reproducible from the export | `test_evidence_only_*`, `test_replay_*`; M124, M125, M132, M168 |
| R38 | Learned corrections bounded (Δkt ≤ 0.35, kd ∈ [0.05, 1], stage 2 ∈ [0.85, 1.15]) and shrunk to neutral | `test_shift_bounds`, `test_shrinkage_formula_by_hand`, `test_stage2_*`; M134, M139, M146, M148 |
| R39 | Only quality-controlled days are evidence (station completeness, snow, production faults, representativeness) | `test_day_*`, `test_representativeness`; M149–M153 |
| R40 | Full transparency: per-hour explanation, raw vs corrected, events, export, replay | hub tests, `test_example_dashboard_matches_the_entities`, replay tests |
| R41 | Lifecycle ownership and deliberate concurrency as above | `test_platform_concurrency_and_runtime_ownership`, `test_owner_actions_wait_for_a_running_job`, `test_heavy_work_runs_outside_the_event_loop`, `test_view_isolates_*` |

**New failure modes.**

| ID | Condition | Behaviour |
|---|---|---|
| F20 | Station sensor missing/stale/without global radiation | no new evidence; hours incomplete → days excluded; state sensor attribute `station` |
| F21 | Weather forecast without cloud layers (Fusion < 0.3.4) | hourly step fails visibly (event, `last_run`); no archive, no corrections |
| F22 | Recorder unavailable / energy counter without statistics | nightly step `production` fails visibly; days wait, then `production_missing` |
| F23 | Station not representative (14-day correlation < 0.85; 0.1.35.1: production vs model, 3-hour sums) | state `paused`, forecast raw |
| F24 | Member entry removed or switched to Open-Meteo / sources differ | state `paused` (configuration), forecast raw |
| F25 | Learning store unreadable or malformed | copy kept as `.corrupt-<time>`, neutral start, event |
| F26 | Store above 16 MB (8 MB before 0.1.34.2) | oldest 30-day blocks dropped, event |
| F27 | Learning store of schema 1 (before 0.1.34.2) | migrated at start: measurements, production, models, day decisions, settings and events kept; forecast archive, 06:00 records and stage 2 dropped; gate restarts; event `migrated` |

**New limitations.** L-L1 hours beyond 54 h lead are never corrected (in
hybrid mode Fusion days 3–5 stay raw); L-L2 a single station several kilometres away is
the truth — local fog boundaries are caught only by the day-ratio and
correlation checks; L-L3 stage 2 cannot separate arrays sharing an inverter
(one factor per group); L-L4 spring/summer situations need new evidence
(automatic shrinkage to neutral, no transfer from autumn); L-L5 no same-day
correction yet (spec §12).

---

## 0c. Update for 0.1.33.5 — partial shading

Companion documents: [`omsf_v0.1.33.5_release_audit.md`](omsf_v0.1.33.5_release_audit.md),
[`omsf_v0_1_33_5_ICS_quality_bug_testing_report.md`](omsf_v0_1_33_5_ICS_quality_bug_testing_report.md);
user reference: README, section *Shading*.

**Why.** Nine months of the owner's production (Feb–Oct 2026, hourly, per
string) showed the configured orientations to be right but the South array
losing 30–65 % of its output on clear mornings until ≈10:30, from the tall
north–south wing east of it and the chimney. The library can only express
shade as a horizon line (all-or-nothing for the whole array); the measured
loss is partial and depends on string wiring. A 3-D model of the house
(fitted to the data, see the release audit §2) reproduced the losses at the
noise level of hourly data. The owner asked for a general mechanism:
geometry or table, per array, flexible.

**Where it sits.** Between the response and the library's power
calculation — the same seam the local source already uses:

```
Open-Meteo API ──► OpenMeteoSolarForecast._request ─┐
                                                    ├─► ShadingMixin._apply_shading ─► library power model
Local engine  ──► LocalOpenMeteoSolarForecast._request ┘        (per array, in call order)
```

The library requests one response per array, sequentially, inside
`estimate()`; the mixin resets a counter at the start of `estimate()` and
maps each response to its array. Without any valid table the coordinator
keeps the unmodified `OpenMeteoSolarForecast` class (R26).

**Algorithm (§5.10).**
1. *Table*: factor k(month, sun azimuth, sun elevation) ∈ [0, 1] on a regular
   grid, bilinear; a full circle wraps; outside a partial table k = 1, below
   its lowest elevation the lowest row.
2. *Geometry → table*: 2° grid of sun directions in front of the panel plane;
   sample points per module: bypass sections × 2 halves × 4 points (reduced
   if a work budget of 6·10⁸ would be exceeded, else refused); ray tests
   against convex solids (box, gable building; half-space clipping), planar
   polygons (even-odd), cylinders/cones (quadratic with height limits);
   transparency multiplies (per month if it varies). Electrical model
   *bypass*: section capability = diffuse + beam × light of its darkest cell
   (half-cut: mean of the halves' darkest cells); per string the operating
   current maximising current × sections able to carry it; k derived at a
   reference of 800 W/m² × cos(AOI) direct and 120 W/m² diffuse. *Area*:
   k = mean light.
3. *Application*: for each 15-minute value, DNI = horizontal direct ÷ cos Z
   (averages: mean over three sub-moments in the quarter; capped at
   1361 W/m²; sun < 1° → untouched), blocked = DNI × cos(AOI) × (1 − k),
   GTI′ = max(GTI − blocked, 0). Diffuse and direct columns are not changed
   (they describe the sky; the library's horizon logic reads them). k ≥ 1 −
   10⁻⁹ is treated as exactly 1 and leaves the value object untouched.

**New requirements.**

| ID | Requirement | Verified by |
|---|---|---|
| R26 | No shading file → unmodified library class, identical values | `test_open_meteo_mode_without_shading_keeps_the_library_class`, `test_factor_one_leaves_the_payload_unchanged`; M82, M108 |
| R27 | Only direct light is reduced, by exactly the blocked share | `test_factor_zero_removes_exactly_the_direct_light_on_the_plane`, `test_half_factor_*`, `test_diffuse_and_direct_columns_are_never_changed`; M74, M75, M78 |
| R28 | Geometry shadows are geometrically correct | analytic tests per obstacle type; M101, M102, M104 |
| R29 | Electrical model per bypass-diode section and string | hand-worked tests; M88–M90, M107 |
| R30 | Shading files are bounded and strictly validated (safe YAML, unknown keys, ranges, planarity, overlap, work budget) | `test_invalid_*`, `test_yaml_with_python_tags_is_refused`, `test_work_budget_*`; M95–M100 |
| R31 | A faulty file never stops the forecast; it is visible (repair issue, attribute, diagnostics) and refused in the dialogs | `test_invalid_file_never_stops_the_forecast`, `test_missing_file_*`, flow tests; M84, M86, M103 |
| R32 | Same shading in Open-Meteo, local and hybrid mode | `test_open_meteo_mode_shading_*`, `test_local_mode_applies_the_same_shading`, `test_hybrid_mode_shades_both_parts`; M81, M83 |
| R33 | The owner's South geometry reproduces the data-fitted model | `test_south_geometry_reproduces_the_fitted_analysis_model` |

**New failure modes.**

| ID | Condition | Behaviour |
|---|---|---|
| F17 | Shading file missing, unreadable, invalid, too large, too complex, or array tracking | array unshaded; repair issue `invalid_shading_file`; `forecast_source.shading[i].state = error`; logged once per load |
| F18 | Geometry orientation differs from the entry by > 3° | used as described; warning in diagnostics |
| F19 | File changed on disk | read again on the next reload (cache keyed by size and mtime) |

**New limitations.** L-S1 the bypass conversion uses a fixed direct/diffuse
reference (small error when direct light is small); L-S2 shade on diffuse
light (hidden sky) and on circumsolar light is not modelled, nor are
reflections; L-S3 each string is assumed to have its own MPP tracker;
L-S4 tracking arrays are not supported; L-S5 shadow edges are resolved to
the 2° grid and three sub-moments per quarter hour (≈ ±5 min); L-S6 the
South geometry is fitted to hourly data Feb–Oct, Nov–Jan is extrapolated by
the model.

---

## 0b. Update for 0.1.33.4 — external audit remediation

An external ICS/OT audit of 0.1.33.3 raised 20 findings. Each was verified
independently (14 by executable reproduction); 15 were confirmed, 2 were
documented design, 1 disputed, 2 declined, and one defect the audit missed
was found (V-1). Triage: `omsf_v0.1.33.3_external_audit_triage.md`. Changes to
this architecture:

- **Invariant R6 relaxed** (owner decision): safety fixes may change
  Open-Meteo mode. Affected: the location service, the retention limit, the
  horizon-file check, retained-store validation, the recorder exclusion.
  Forecast values in Open-Meteo mode are unchanged.
- **Input bounds (R18):** irradiance and temperature lists ≤ 500 entries,
  timestamps within [now − 48 h, now + 10 d]; an oversized list is rejected
  as a whole. §4.1 is extended accordingly.
- **Bounded retention (R19, F15):** a retained forecast is served for at most
  6 h after the last successful refresh, in every mode. Then the forecast
  sensors are unavailable; `forecast_source` stays available and reads
  `stale`. This replaces the unbounded behaviour of F1–F4/F11.
- **Hybrid (R20):** a day neither source covers completely keeps its partial
  local data for intraday values (as in local mode); an Open-Meteo day needs
  all 24 hours; an empty forecast is a failure. §5.9 updated.
- **Error text (R21):** sanitised (no URL query strings, no key-like
  parameters, ≤ 200 characters) before any attribute or diagnostics.
- **Service (R22):** registered once per integration with a schema;
  `config_entry_id` required when more than one entry is loaded.
- **Snow (R23):** last valid depth held 24 h (§5.8, L-5).
- **Data quality (R24):** `forecast_source.data_quality`.
- **Persistence (R25):** retained store and history store validated; history
  read retried up to 3 times.

| ID | Requirement | Verified by |
|---|---|---|
| R18 | Bounded external input | `test_omsf007_*`, `test_omsf008_*`; M53, M54 |
| R19 | Retained forecast ≤ 6 h, then unavailable + `stale` | `test_omsf003_*` (both modes); M66, M67 |
| R20 | Hybrid: partial local data kept; 24-hour completeness; no empty success | `test_v1_*`, `test_omsf004_*`, `test_a_day_with_23_hours_is_not_complete`; M51, M52, M55 |
| R21 | No secrets in attributes/diagnostics | `test_omsf018_*`; M56, M57 |
| R22 | Service targets an explicit, loaded entry; validated input | `test_omsf001_*`, `test_omsf002_*`; M63–M65 |
| R23 | Snow hold 24 h | `test_omsf005_*`; M61 |
| R24 | Degraded inputs visible | `test_omsf006_*`; M62 |
| R25 | Malformed persistence never blocks setup | `test_omsf012_*`, `test_omsf013_*`; M58, M71, M72 |

---

## 0a. Update for 0.1.33.3 — hybrid mode and release process

**Why.** The first live run (6 Oct 2026, owner's installation, three entries
East/South/West) showed SwissWeather Fusion delivering only ~45 hours of
radiation: ICON-CH2 (120 h) was not yet contributing, so only ICON-CH1 (33 h)
and ICON-D2 (~48 h) remained. In local mode that leaves one fully covered day;
days 2–7 are correctly *unknown* (§5.7), which the owner's dashboard card
draws as 0.0 kWh. Even with CH2 working, days 6–7 are beyond any MeteoSwiss
model.

**What.** A third weather source, **hybrid**: every local day that the local
data covers completely comes from the local computation; every other day
comes from Open-Meteo. The two are joined **by whole days at local midnight**
(owner decision), where PV output is zero — no visible step, no day mixing two
sources. Details §5.9; failure modes F12–F14 in §6; requirements R13–R17.

**Release process.** `hacs.json` no longer sets `zip_release`; HACS installs
straight from the tagged `custom_components/` folder like the owner's other
repositories. The inherited `release.yml` workflow (which built the zip and
never ran on the fork) is removed (R17).

Unchanged: Open-Meteo mode and local mode behave exactly as in 0.1.33.2. The
only visible addition in local mode is a `source` attribute (`local`) on the
day sensors.

---

## 0. How to read this

§1 is the summary. §2 lists the requirements and where each is met and
tested. §3–§5 are the design: data flow, the input contract, and the
algorithms with their physical justification. §6 is the failure-mode table —
the section an operator needs. §7 covers ICS concerns (network egress,
trust boundary, resources). §8–§11 are configuration, limitations, risks and
open questions.

Anything not verified is marked **(unverified)**; §13 of the test report
lists what could not be tested without a live installation.

---

## 1. Executive summary

The integration can now compute the PV forecast from **local** weather data:
location-level hourly GHI/DNI/DHI from SwissWeather Fusion's
`sensor.…_solar_irradiance_ghi_hour_average` (attribute `hourly_forecast`)
and the hourly temperature forecast of a `weather.*` entity. The upstream
library `open_meteo_solar_forecast==0.1.32` is **not forked**: a subclass
replaces only its single network method and answers it with a synthesised
Open-Meteo response. All PV physics (cell temperature, horizon / partial
shading, snow, damping, inverter clamping, multi-array) therefore run
unchanged and the two sources stay directly comparable.

What the solar layer adds on top of Fusion's location-level data:

1. **Temporal downscaling** hour → 15 min with exact conservation of hourly
   GHI and DHI energy.
2. **Transposition** onto each array's plane (Hay–Davies), including
   trackers. Validated against pvlib to 1 × 10⁻⁶ relative.
3. **History** of elapsed hours (Fusion publishes only from the current hour
   on), so "energy today" and the Energy dashboard stay correct.

Operational stance: **fail-safe and offline by default.** In local mode the
integration makes no internet request. If local data is missing, invalid or
stale, the last good forecast is retained and the new diagnostic sensor
`sensor.<name>_forecast_source` reads `retained`. Falling back to Open-Meteo
is an explicit opt-in.

Open-Meteo mode (the default, and every existing installation after upgrade)
is functionally unchanged: same library arguments, same 30-minute interval,
same retained-forecast fingerprint, no migration.

---

## 2. Requirements and traceability

| ID | Requirement | Source | Implementation | Verified by (tests) |
|---|---|---|---|---|
| R1 | A local HA weather source can be configured in addition to the Open-Meteo models | owner | `config_flow.py` step `local`; option `weather_source` | `test_config_flow_local_auto_discovers_the_fusion_sensors`, `test_options_flow_local_step_is_prefilled_with_the_stored_entities` |
| R2 | When configured for `weather.swissweather_fusion_…`, the forecast uses HA data, not an Open-Meteo model | owner | `coordinator._async_fetch_estimate`, `local_provider.LocalOpenMeteoSolarForecast` | `test_local_mode_produces_a_forecast_without_contacting_open_meteo` |
| R3 | Local refresh every 10 minutes (Fusion updates every 5 min) | owner | `LOCAL_UPDATE_MINUTES = 10` | `test_local_mode_produces_…` (interval assert); mutation M24 |
| R4 | Version 0.1.33.2 | owner | `manifest.json` | review |
| R5 | ICS/OT treatment: full documentation, audit, test suite | owner | this document, audit, test report, `tests/` | test report |
| R6 | Open-Meteo mode must behave exactly as 0.1.33.1 | derived (safety invariant) | branch only on `weather_source == "local"` | `test_open_meteo_mode_is_unchanged_…`, `…_passes_the_same_library_arguments_as_before`, `test_an_existing_entry_keeps_its_retained_forecast_fingerprint`, `test_open_meteo_mode_never_masks_day_sensors`; mutation M25 |
| R7 | No internet egress in local mode | derived (ICS) | adapter overrides the library's only network method | network guard in every local test (`_request` raises) |
| R8 | Fail-safe on bad local data; fallback only on explicit opt-in | derived (ICS) | `LocalDataError` → retained; `local_fallback_open_meteo` default false | `test_stale_local_data_…`, `test_fallback_to_open_meteo_only_when_explicitly_enabled`, `test_fallback_is_off_when_the_option_is_absent`; mutations M22, M23, M26 |
| R9 | Consume Fusion v0.3.3's series without shifting it again | Fusion v0.3.3 contract | §4; label handling in `build_open_meteo_payload` | `test_an_average_is_labelled_at_the_end_of_its_quarter`, `test_instant_values_at_hour_starts_reproduce_the_published_instants`; mutations M01, M09 |
| R10 | Panel geometry (tilt, azimuth, GTI) owned by the solar layer, per array | Fusion v0.3.3 design | `transpose_hay_davies` per array from the library's request parameters | `test_hay_davies_transposition_matches_pvlib`, `test_multi_array_east_west_uses_one_snapshot_and_two_geometries` |
| R11 | Sensors must not report a made-up value for days without local data | derived (D-05) | `local_complete_dates` + sensor masking | `test_days_beyond_the_local_horizon_are_unknown_not_zero`; mutations M31, M32 |
| R12 | Operator can see which source produced the forecast | derived (ICS) | `sensor.<name>_forecast_source`, diagnostics `source` block | `test_stale_local_data_later_serves_the_retained_forecast_and_says_so`, `test_diagnostics_report_the_source_and_redact_coordinates` |
| R13 | 0.1.33.3: days beyond the local horizon are filled from Open-Meteo (hybrid) | owner | `hybrid.merge_hybrid`, coordinator hybrid branch | `test_short_local_horizon_is_completed_by_open_meteo_day_by_day`, `test_long_local_horizon_uses_open_meteo_only_beyond_it`; M45 |
| R14 | Join by whole local days at midnight; a day never mixes sources | owner | `merge_hybrid` | `test_no_day_ever_mixes_two_sources`, `test_the_seam_is_at_midnight_with_no_day_split`; M38, M40 |
| R15 | Open-Meteo part refreshed every 30 min, not every local cycle; its failure never removes the local days | derived | `_async_hybrid_open_meteo` | `test_open_meteo_is_refreshed_every_30_minutes_not_every_cycle`, `test_open_meteo_down_keeps_the_local_days_and_marks_the_rest_unknown`, `test_a_failed_open_meteo_refresh_uses_the_cache_for_three_hours`; M41–M44 |
| R16 | Each day shows its source | derived (ICS) | `source` attribute on day sensors, `day_sources` in diagnostics, `hybrid` state | `test_short_local_horizon_…`, `test_diagnostics_show_the_day_sources_and_open_meteo_state`, `test_open_meteo_mode_day_sensors_have_no_source_attribute`; M49 |
| R17 | Releases install via HACS without a manually attached zip | owner (0.1.33.2 backlog item 7) | `hacs.json`, `release.yml` removed | `test_hacs_installs_from_the_tag_without_a_release_zip`; M50 |

---

## 3. Data flow

```
 SwissWeather Fusion (>= 0.3.3)                 this integration (local mode, every 10 min)
 ───────────────────────────────                ────────────────────────────────────────────────
 sensor.*_solar_irradiance_ghi_hour_average ─┐
   attr hourly_forecast (UTC hours,          │   LocalWeatherReader.async_snapshot()
   ghi/dni/dhi avg, *_instant, sources)      ├──►  1 parse + validate (local_source.parse_*)
 weather.swissweather_fusion_*               │     2 freshness check (series_freshness_problem)
   service weather.get_forecasts (hourly) ───┤     3 merge with history store (elapsed hours)
 sensor.*_snow_depth (optional, metres) ─────┘     4 freeze → LocalSnapshot
                                                          │
                                                          ▼
                                     LocalOpenMeteoSolarForecast.estimate()   (upstream library)
                                       per array: _request(params: lat, lon, tilt, azimuth)
                                          └─► build_open_meteo_payload()  [executor thread]
                                                downscale 1 h → 15 min, transpose to plane,
                                                daily sunrise/sunset, Open-Meteo field names
                                       library PV physics → Estimate (watts, wh_period, wh_days)
                                                          │
                                                          ▼
                     coordinator: complete_local_dates → sensors (unknown for uncovered days)
                     retained-forecast store, forecast_source sensor, diagnostics
```

Failure at any step before the library → `LocalDataError` → §6.

---

## 4. Input contract (SwissWeather Fusion v0.3.3)

Read **live** from the state machine. Fusion excludes the series from the
recorder (`_unrecorded_attributes`), so history cannot be used — which is why
§5.6 keeps its own.

### 4.1 Irradiance series — `hourly_forecast`

| Field | Meaning (per Fusion v0.3.3 audit §1) | Validation here |
|---|---|---|
| `period_start` | hour start, UTC ISO-8601 | must parse, must be timezone-aware, must be on a full hour |
| `period_end` | `period_start` + 1 h | if present, must equal start + 1 h |
| `ghi`, `dni`, `dhi` | averages over `[period_start, period_end)`, W/m² | finite numbers, not bool; 0 ≤ v ≤ 1500; `dhi ≤ ghi + 5`; all three or none |
| `ghi_instant`, `dni_instant`, `dhi_instant` | values at `period_start` | same rules, independently |
| `sources` | models contributing (3 near-term → 1 beyond ~48 h) | carried into diagnostics; not used in the computation |

An invalid triple is dropped and the reason recorded (bounded to 50
entries); an invalid timestamp drops the whole entry. A duplicate hour is
reported and the later entry wins. Fusion's end-of-hour Open-Meteo labelling
is **already converted** — this integration does not shift again (R9).

### 4.2 Temperature — `weather.get_forecasts` (type `hourly`)

`datetime` + `temperature` per hour, in the entity's `temperature_unit`
(°C, °F or K converted to °C); plausibility −60…60 °C. If the service call
fails, the entity's current `temperature` is used for all quarters and the
failure is reported. If neither exists, the refresh fails (§6).

### 4.3 Snow depth (optional)

State in m (cm, mm, in, ft converted), 0…20 m. Only consumed when the
array option *maximum snow cover depth* is > 0 (library behaviour).

### 4.4 SRF global irradiance (optional, comparison only)

Shown in diagnostics next to the ICON current-hour GHI. Never used in the
computation: SRF's averaging basis and labelling are undocumented (Fusion
v0.3.3 audit §2).

### 4.5 Auto-discovery

When the irradiance / snow sensor fields are left empty, they are found in
the entity registry by Fusion's config entry and unique-ID suffix
(`_weather` → `_solar_ghi`, `_snow_depth`, `_srf_irradiance`). The resolved
entity IDs are **stored explicitly**, so runtime never depends on discovery.

---

## 5. Algorithms

All in `local_source.py` — pure Python, no Home Assistant import, no clock
read (`now` is always passed in). Both properties are enforced by tests.

### 5.1 Solar position

NOAA / Meeus formulation (geometric, no refraction). Verified against NREL
SPA (pvlib, `nrel_numpy`) over a full year in 7-hour steps: max zenith error
**0.012°**, max azimuth error **0.015°** (test threshold 0.02° / 0.03°).
Extraterrestrial normal irradiance E0 = 1361 · (1 + 0.033 cos(2π·doy/365)).

### 5.2 Sunrise / sunset (for the library's damping)

Bisection on elevation = −0.833° around the day's elevation maximum. Agrees
with SPA within **1 s** (test threshold 60 s). Polar night/day keep
`sunset > sunrise`, because the library divides by `sunset − sunrise`.

### 5.3 Downscaling hour averages → 15-minute averages

Per hour, clearness index and diffuse fraction:

    kt = GHI_avg / mean(E0 · max(cos Z, 0))        kd = DHI_avg / GHI_avg

The mean runs over the **same 20 sample instants** (3-minute midpoints) that
the four quarters use. Each quarter is then

    GHI_q = kt · mean_q(E0 · cos Z),   DHI_q = kd · GHI_q,   beam_h,q = GHI_q − DHI_q

so the mean of the four quarters reproduces the hourly GHI and DHI
**exactly** (to the 0.01 W/m² output rounding). Shaping by E0·cos Z gives
the physically correct ramp at sunrise/sunset instead of
linear-interpolation artefacts.

*Why GHI and DHI are the anchors, not DNI:* the horizontal energy balance is
the quantity that is conserved; the hour-average DNI multiplied by a mean
cos Z is not equal to the mean of DNI·cos Z. The published DNI is used as a
consistency diagnostic (`dni_consistency_mad_w_m2`).

`kt` is clamped to 1.0 (impossible for hour averages; occurs only in the
sunrise/sunset hour when the model's horizon geometry differs). Each clamp
is counted (`kt_clamped_hours`).

**Quantified downscaling error** (end to end, through the library, against a
1-minute pvlib computation with a clear and a 50 %-cloud day): daily energy
within **0.2 %** (30° south), **0.5 %** (30° east), **1.6 %** (45° west).
The residual comes from holding `kt` constant within the hour, which
redistributes beam between morning- and afternoon-facing planes. Test
thresholds: 1 %, 1.5 %, 2.5 %, 1 % (10° south-east).

### 5.4 Instantaneous values

The library uses instants for `power_production_now` and the `watts`
attribute. Anchors at each hour start: the **published instant** triple
when the sun is ≥ 5° high (otherwise `kt` is numerically unstable), else
the hour average. `kt` and `kd` are interpolated linearly between anchors
and multiplied by E0 · cos Z at the label time. At hour starts this
reproduces the published instants within 0.2 %.

### 5.5 Transposition (plane of array)

Hay–Davies (1980) with isotropic ground reflection, albedo 0.2:

    GTI = DNI·cosθ + DHI·[A·cosθ/cosZ + (1−A)(1+cosβ)/2] + GHI·ρ·(1−cosβ)/2,   A = min(DNI/E0, 1)

with DNI = beam_h / cos Z. Identical to pvlib's `haydavies` to 10⁻⁶
relative for physically consistent inputs. Two deliberate deviations, both
tested:

* A is clamped to 1 (pvlib does not clamp); A > 1 would weight circumsolar
  diffuse above the whole diffuse component.
* Below 1° sun elevation the beam is treated as diffuse, which conserves GHI
  exactly (defect D-02 in the audit).

*Why Hay–Davies:* isotropic transposition underestimates tilted irradiance
on clear days; Perez needs empirical coefficient tables for a marginal gain
at this data resolution. Hay–Davies is the standard middle ground and has an
independent reference implementation to test against.

**Trackers** (the library passes `nan` for a tracked axis): azimuth tracker
faces the sun's azimuth at fixed tilt; tilt tracker sets
β = atan(tan Z · cos(γs − γp)) in [0°, 90°]; dual-axis points at the sun.
Tested: every tracker receives at least the irradiance of the fixed plane
it generalises.

**Azimuth convention:** the library sends Open-Meteo convention
(0 = south, −90 = east). Converted to compass with +180°. Mutation M07
(convention swapped) is caught.

### 5.6 History of elapsed hours

Fusion publishes from the current UTC hour onward. Without a history, the
morning would vanish from "energy today" every hour. `merge_history`:

* elapsed hours keep the last value seen (the latest forecast for that hour);
* current and future hours come **only** from the fresh read — a future hour
  the source stopped publishing is never resurrected;
* pruned before the start of yesterday (local time).

Stored in `.storage/open_meteo_solar_forecast.<entry_id>.local_history`
(≈ 170 hours × ~200 B ≈ 35 kB), saved with a 30 s delay, deleted when the
entry is removed. A corrupt store is discarded with a warning; it never
blocks setup.

### 5.7 Day coverage (D-05)

The library reports 0 Wh for a day it has no data for. With a ~5-day local
horizon the d5–d7 sensors would read 0 (or an undercount for a partly
covered day). In local mode a day-based sensor (`energy_production_today`,
`…_tomorrow`, `…_d2`–`…_d7`, `power_highest_peak_time_today/tomorrow`) is
**unknown** unless every daylight hour of that local date has a valid
average. "Today" after a fresh install, before history covers the morning,
is therefore unknown until the next day — honest rather than low.
`energy_production_today_remaining` (future only) is not masked. Coverage is
persisted with the retained forecast.

### 5.8 Snow

The current snow depth is applied to the whole horizon (persistence). The
library derates linearly to zero at the configured maximum snow cover depth.
Unavailable snow depth is treated as **no snow** and flagged in diagnostics
(fail-open towards an optimistic forecast; see L-5).

### 5.9 Hybrid mode (0.1.33.3)

Module `hybrid.py` (pure, no Home Assistant import — enforced by test).

**Day selection.** For each local calendar day (Home Assistant's UTC offset at
refresh time):

1. **Local** if the day is in `complete_local_dates` (§5.7): every daylight
   hour has a valid local average.
2. Otherwise **Open-Meteo**, if the Open-Meteo estimate has at least 23 hourly
   values in that local day (23 admits a DST day; the library omits hours with
   missing model data, so a model that ends mid-day yields an incomplete day).
3. Otherwise the day is absent → day sensors *unknown* (as in local mode).

Consequences worth stating: *today* comes from Open-Meteo until the local
history covers the whole day (first day after installation); a day the local
data covers only partly is taken entirely from Open-Meteo, not spliced.

**Join.** Watts, hourly and 15-minute energy are taken per day from the
selected source and re-expressed in the local estimate's timezone; daily
totals are recomputed from the selected hours exactly as the library computes
them (Σ hourly average power). This stays correct if Open-Meteo's
`timezone=auto` offset differs from Home Assistant's. The join is at local
midnight, where PV output is zero, so the power curve has no step.

**Open-Meteo part.** Uses the entry's own Open-Meteo settings (base URL,
**model**, API key) through the unchanged library path. Fetched at most every
30 minutes and cached between the 10-minute local refreshes, so the request
load equals Open-Meteo mode. A failed fetch never fails the refresh: a cached
estimate up to 3 hours old is used (`stale_cache`); after that the Open-Meteo
days become unknown (`unavailable`) and the forecast continues with the local
days. Warnings are logged on transitions only.

**Local part failing.** Exactly as local mode: retained forecast, or — only
with *Fall back to Open-Meteo* enabled — a full Open-Meteo forecast
(`open_meteo_fallback`, no day masking).

**Provenance.** `day_sources` (per day `local`/`open_meteo`) is exposed as a
`source` attribute on the day sensors, in diagnostics, and persisted with the
retained forecast (the 0.1.33.2 `local_complete_dates` key is still read on
upgrade). `forecast_source` reads `hybrid` when at least one Open-Meteo day is
in the forecast, `local` when none is (e.g. Open-Meteo unavailable); its
attribute `hybrid_open_meteo` gives `fresh` / `cached` / `stale_cache` /
`unavailable`, the fetch time, the error and the Open-Meteo days.

**Model choice matters again in hybrid mode.** The MeteoSwiss models end at
5 days (ICON-CH2 120 h). An entry set to `meteoswiss_icon_ch2` (or a seamless
MeteoSwiss model, if it does not extend beyond CH2 — *not verified*) cannot
fill days 6–7; those stay unknown. `best_match` blends global models and
reaches the full horizon.

---

## 6. Failure modes and behaviour

| # | Condition | Detection | Behaviour (fallback off — default) | With fallback on | Visible in |
|---|---|---|---|---|---|
| F1 | Irradiance entity missing or `unavailable` without series | state lookup | refresh fails → retained forecast; at startup without a retained forecast: setup retry | Open-Meteo used | `forecast_source` = `retained` / `open_meteo_fallback`; `last_error` |
| F2 | Fusion stalled (series not advancing) | first hour older than current hour − 1 h | as F1 | as F1 | `last_error` contains "stale" |
| F3 | Current hour has no valid average | freshness check | as F1 | as F1 | `last_error` |
| F4 | Fewer than 6 future hours | freshness check | as F1 | as F1 | `last_error` |
| F5 | Individual invalid entries / triples | parse | dropped; computation continues; uncovered days unknown | — | diagnostics `rejected` |
| F6 | `weather.get_forecasts` fails | exception | current temperature used for all quarters | — | diagnostics `temperature.error`, `temperature_fallback` count |
| F7 | No temperature at all | no forecast and no current value | as F1 | as F1 | `last_error` |
| F8 | Snow sensor unavailable | parse | treated as 0 (no derating) | — | diagnostics `snow_depth.problem` |
| F9 | Unexpected exception in synthesis/library | generic catch in local path | as F1 (contained, never escapes to HA) | as F1 | `last_error` names the exception type |
| F10 | History store corrupt | load | discarded, warning logged, continues | — | log |
| F11 | Retained forecast older than its horizon | — (pre-existing behaviour) | values decay to 0 | — | `forecast_source` = `retained`, `last_successful_update` |
| F12 | Hybrid: Open-Meteo request fails, cache ≤ 3 h | exception in Open-Meteo part | local days + cached Open-Meteo days | same | `hybrid_open_meteo.open_meteo` = `stale_cache`, `error` |
| F13 | Hybrid: Open-Meteo request fails, no usable cache | as F12 | local days only; other days unknown; refresh succeeds | same | `forecast_source` = `local`, `hybrid_open_meteo` = `unavailable` |
| F14 | Hybrid: Open-Meteo model shorter than the horizon | incomplete days (< 24 h, 0.1.33.4) | those days unknown | same | day sensors `unknown`; `open_meteo_days` lists what was used |
| F15 | Any mode: no successful refresh for > 6 h (0.1.33.4) | age of `last_successful_update` | forecast sensors unavailable; retained data no longer served | same | `forecast_source` = `stale`, `last_error` |
| F16 | Local input oversized or out of window (0.1.33.4) | parser bounds | oversized list → as F1; single out-of-window entries dropped | same | diagnostics `rejected` |

Logging is transition-based: a warning when a failure starts (or fallback
begins), an info line on recovery — not one line per 10-minute cycle.

---

## 7. ICS considerations

**Network egress.** Local mode performs no internet request. The library's
only network method (`_request`) is overridden; the adapter instance gets no
API key, URL or HTTP session. Tests replace the library's `_request` with a
guard that fails the test if reached, and the test plugin disables sockets.
Fallback to Open-Meteo, if enabled, contacts the configured base URL exactly
as Open-Meteo mode does.

**Trust boundary.** Entity attributes are untrusted input (any integration
could publish them). Everything is type-checked, range-checked and
timestamp-validated before use; rejection reporting is bounded; nothing is
evaluated or used as a path. The validation is unit-tested rule by rule,
and each rule has a mutation in the record.

**Determinism.** The engine is pure; given the same snapshot it produces the
same payload. All arrays of one refresh use one frozen snapshot.

**Resources.** ≈ 0.16 s CPU per array per refresh (measured, 168-hour
snapshot), run in the executor, not on the event loop; ≈ 35 kB storage.

**Dependencies.** No new runtime dependency. pvlib is test-only.

**Privacy.** Diagnostics continue to redact API key and coordinates; the new
`source` block contains entity IDs and data-quality counters only. A test
asserts that the latitude does not appear anywhere in the export.

**Upgrade path.** No migration. Existing entries have no `weather_source`
option and default to Open-Meteo. The retained-forecast fingerprint of an
unchanged entry is identical (tested), so the first refresh after upgrade
behaves exactly as before.

---

## 8. Configuration reference

General step (setup and options): **Weather data source** —
`open_meteo` (default) or `local`.

Local step (only when `local`):

| Option key | Required | Default | Meaning |
|---|---|---|---|
| `local_weather_entity` | yes | — | `weather.*` with hourly forecast (temperature) |
| `local_irradiance_entity` | no | auto-discovered | sensor with `hourly_forecast` series |
| `local_snow_depth_entity` | no | auto-discovered | snow depth sensor |
| `local_fallback_open_meteo` | yes | `false` | use Open-Meteo when local data is unusable |

Switching back to Open-Meteo removes the local keys from the options.
**Hybrid** (0.1.33.3) uses the same local step; in hybrid mode the general
step's Open-Meteo settings (base URL, model, API key) are also live, for the
Open-Meteo days.

---

## 9. Limitations

| ID | Limitation | Consequence | Mitigation / path |
|---|---|---|---|
| L-1 | Source resolution is hourly | 15-minute structure is synthetic (smooth within the hour) | quantified: ≤ 1.6 % daily energy (§5.3) |
| L-2 | Radiation not bias-corrected | systematic model error passes through | inverter-based learning (Fusion backlog W6) |
| L-3 | Horizon ≈ 5 days | d5 partly, d6–d7 not covered | those sensors read unknown (§5.7) |
| L-4 | Fixed albedo 0.2 | snow-covered ground (0.6–0.8) underestimates ground-reflected light for steep arrays | small for typical roof tilts; backlog |
| L-5 | Snow depth is a persistence forecast | melting / new snow not anticipated | Fusion's own guidance: use as a Dec–Feb "covered" flag; from 0.1.33.4 the last valid value is held 24 h if the sensor drops out |
| L-6 | Fixed UTC offset per refresh (as Open-Meteo `timezone=auto`) | across a DST change, day boundaries beyond it are off by 1 h until the next refresh after the change. Timestamps themselves are correct instants; the misassigned hour is 00:00–01:00, with the sun far below the horizon, so daily PV totals are unaffected (verified for 25–31 Oct 2026; audit OMSF-010 disputed) | identical to Open-Meteo mode |
| L-7 | Temperature is location-level air temperature | cell-temperature model as in the library (Ross, "not so well cooled") | unchanged library behaviour |
| L-8 | Today is unknown on the first day without history | no "today" value until history covers the morning | intentional (§5.7); in hybrid mode today comes from Open-Meteo instead |
| L-9 | Hybrid: Open-Meteo days limited by the entry's model | days 6–7 unknown with MeteoSwiss-only models | choose `best_match` for the hybrid entries (§5.9) |
| L-10 | Hybrid: a partly local day is taken entirely from Open-Meteo | the local data for that day's covered hours is not used | owner decision: whole-day join, no daylight seam |

---

## 10. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Fusion changes the series format | Medium | High | strict validation → `LocalDataError` → retained + visible; contract in §4; tests on the exact v0.3.3 shape |
| Silent wrong values from a label shift | Low | High | label tests (M01, M09), end-to-end energy validation, Fusion contract states no re-shift |
| Local mode silently reaches the internet | Low | Medium (ICS) | adapter design; network guard in every local test |
| Open-Meteo mode regresses | Low | High | parity tests on library arguments, interval and fingerprint; mutation M25 |
| Library upgrade changes `_request` signature or response fields | Medium (on upgrade) | High | requirement pinned `==0.1.32`; payload-shape test lists exactly the fields the library reads; re-run suite on any upgrade |
| Users read "unknown" today as a fault | Medium | Low | documented (README, §5.7); dashboard cards may draw unknown as 0 (observed live) — hybrid mode removes most unknown days |
| Hybrid hides a local-source failure behind Open-Meteo days | Low | Medium | local failure is handled before the hybrid join (retained / explicit fallback); per-day `source` attribute shows what each day is |
| Hybrid reintroduces internet access | Certain (by design) | Low–Medium (ICS) | opt-in mode; same request load as Open-Meteo mode; local and Open-Meteo modes unchanged |

---

## 11. Open questions for the maintainer

1. **Fallback default.** Off (fail-safe, offline) was chosen. Confirm, or
   prefer availability over offline operation.
2. **Day masking.** Unknown instead of 0 for uncovered days is a behaviour
   difference between the two sources. Confirm, or prefer partial values
   with a flag attribute.
3. **Bias correction against inverter data** (Fusion backlog W6): build it
   here (the solar layer owns geometry and production) or as a separate
   component consuming both?
4. **SRF as a second opinion** beyond diagnostics — e.g. a disagreement
   threshold that marks the forecast as low-confidence?
