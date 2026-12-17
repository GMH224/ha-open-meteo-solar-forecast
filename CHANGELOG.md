# Changelog — GMH224 fork

## 0.1.37.5 — 2026-12-17 — learning check window; Home Assistant 2026.12 baseline

Release audit: `omsf_v0.1.37.5_release_audit.md`.

### Fixed
- **Learning paused for lack of clean days ("13/14 days with a complete
  decision forecast").** The skill check judged a fixed 28-day window and
  needed 14 clean (`ok`) days. In winter, frost and fog days are rightly
  excluded, so on 17 Dec the window held 13 clean days (9 frost,
  6 not representative) and the learning paused although those 13 days showed
  +13 %. Now the window grows by a week at a time, up to 56 days, until it
  holds 14 clean days. All other rules are unchanged (14 days, ≥ 5 % better
  light, energy not worse, out of sample).
- **Safeguard:** the clean days of the last 28 days must on their own show the
  corrected light no worse than the raw (improvement ≥ 0 %), and a grown
  window needs at least 7 of them. Older days fill the evidence but never
  outvote the recent ones.
- **`Entity.group` (Home Assistant 2026.12):** the learning sensors stored their
  group name in `group`, which Home Assistant 2026.12 reserves for its new
  group entities ("This will stop working in Home Assistant 2027.2"). Renamed
  to `group_name`; no visible change.

### Changed
- The check's result shows `window_days`, `recent_days` and
  `recent_improvement`; the settings export the window limits. The replay tool
  recomputes the check over the stored window.
- At the first startup after the update, a check stored under the old rule is
  evaluated again with the new window (event `gate_reevaluated`), so the
  learning does not wait for the next nightly run.
- **Test baseline: Home Assistant 2026.12.2 on Python 3.14** (was 2026.2.3 on
  3.13), with Home Assistant's own test package `pytest-homeassistant`; the
  previous test package was discontinued. Two test adaptations: schema
  serialisation through `probatio` (as the 2026.12 frontend receives it), and
  the event loop set without the deprecated policy API. No deprecation
  notice remains from the integration's code.
- **Full mutation run** (428 mutants) on the new baseline: 424 caught + 4
  equivalent. It found four gaps in the verification method, all closed: the
  runner counted a killed run as caught (V-1), the M54 tests built their input
  from the mutated constant (V-2), M09 and M428 had no failing test (V-3, V-4).

## 0.1.37.4 — 2026-12-09 — frost days

Release audit: `omsf_v0.1.37.4_release_audit.md`.

### Fixed
- **Learning paused for frost on the panels ("too many days rejected").**
  From late November, cold days with frost or rime on the panels produced
  0.2–0.6 of what the station's light explains. The day check rejected them
  as `not_representative`, and the station guard of 0.1.37.3 counted them
  against the station and paused the learning, although the station was fine
  and the learning check showed +9.7 %.

### Added
- **Day status `frost`.** A day whose production is *below* the band after a
  night (local 00:00–12:00) at or below 0 °C at the station is `frost`: the
  panels were covered. It stays out of the learning like `snow`, and the
  station guard does not count it.
- At startup, days rejected before this rule are judged again from their
  stored ratios (event `days_rejudged`), so the pause lifts at once.
- Replay of the owner's data (14 Oct–6 Dec): exactly the five frost days
  change (26, 28 Nov, 3, 4, 6 Dec; nights −0.5 to −4.2 °C); every other day's
  decision is unchanged.

## 0.1.37.3 — 2026-11-27 — station check over accepted days

Release audit: `omsf_v0.1.37.3_release_audit.md`.

### Changed
- **Station check (representativeness).** The learning paused on 23 Nov
  ("station not representative of the house") although its out-of-sample
  improvement was +9.4 %: two broken-cloud days that the day check had already
  excluded pulled the 14-day correlation from 0.89 to 0.79, and in winter only
  1–2 three-hour blocks a day remain. Now:
  - the correlation uses only the days the day check accepted;
  - with fewer than 40 blocks the window grows from 14 to 21 or 28 days;
  - a station that is systematically unlike the house pauses the learning
    when more than a third of at least 7 decided days in the window were
    rejected as not representative (new reason "too many days rejected").
  Replay of the owner's data 28 Oct–23 Nov: before 1 paused day and r falling
  from 0.96 to 0.79; now never paused, r 0.90–0.97, at most 14 % of the days
  rejected.
- A stored result of the earlier rule is evaluated again at startup, so the
  update takes effect at once. Events `station_unrepresentative` (with the
  reason) and `station_representative` (recovery).
- The station correlation sensor shows the window, the decided and rejected
  days and the limit `max_rejected_share`.

## 0.1.37.2 — 2026-11-18 — fix: nightly learning run did not start

Release audit: `omsf_v0.1.37.2_release_audit.md`.

### Fixed
- **Nightly learning run (since 0.1.36.0).** The nightly timer function had
  lost its `@callback` marker when the house-light timer was added, so Home
  Assistant ran it on a worker thread. Under Python 3.14 (Home Assistant
  2026.11) starting the run from there fails ("loop is not the running
  loop"), so no nightly run happened at 03:30: day decisions, the learning
  check, cell temperature, the same-day table, the Solcast weights and the
  nightly export stood still. The learning that was applied stayed applied
  with its last values; no measurement was lost, and the missed days are
  decided at the next run.

### Added
- **Self-healing.** If the last nightly run is older than 26 h, the hourly run
  catches it up (at most once an hour) and records the event
  `nightly_overdue` once per episode.
- Tests that every timer function carries the marker and starts its job on the
  event loop (independent of the Python version), and mutations M371–M380.

## 0.1.37.1 — 2026-11-17 — maintenance: external review of 0.1.37.0

Answers the independent review `OMSF_v0_1_37_0_ICS_Quality_Review.md`
(seven findings, all verified in the source). Release audit:
`omsf_v0.1.37.1_release_audit.md`. No new feature, no store schema change,
no change for a complete day or a valid store.

### Fixed
- **ICS-01 — learning, day check.** A day where the station missed a daylight
  hour was accepted after three days *without* the production/model ratio
  check. The ratio is now judged over the hours with both station light and
  model (at least 80 % of the daylight hours). Station hours that arrive later
  are modelled in the next nightly run; hours already modelled stay as they are.
- **ICS-02 — house light, clipping flag.** The clipping check read only the
  shared inverter capacity. It now uses the same limits as the forecast: per
  array when set (added up; an array without its own inverter means no limit
  for the entry), else shared.
- **ICS-03 — Solcast.** An HTTP 200 answer that is not JSON now counts as a
  failed call with one retry (before: a general step failure, no failure count).
- **ICS-04 — stored check results.** Every field the integration reads back
  from the stage-1, same-day and Solcast check results is validated on load. A
  malformed result is dropped (event `store_repaired`, re-evaluated in the next
  nightly run; until then the learning it guards is not applied) instead of
  breaking a sensor. Measurements stay.
- **ICS-05 — retained forecast.** A stored time without a time zone discards
  the retained forecast and fetches a fresh one (before: setup failed again on
  every retry until the store was deleted).
- **ICS-06 — snow hold.** The last valid snow depth and its time are stored;
  after a restart the 24 h hold continues from the original reading (only for
  the same sensor, with a time zone, not in the future, in range).
- **ICS-07 — shading cache.** The cache compares the file content (SHA-256),
  not size and modification time. A file that changes but keeps both is read
  again; an unchanged file is still not parsed again.

## 0.1.37.0 — 2026-11-16 — Solcast as a second light forecast

Design record: `OMSF_v0_1_37_Solcast_Blend_Spec.md`. Release audit:
`omsf_v0.1.37.0_release_audit.md`.

### Added (learning hub)
- **Solcast combination.** Optional hub page *Solcast*: API key, site ID of a
  flat hobbyist site (tilt 0°, 1 kW DC/AC, 100 %), daily limit. The hub calls
  Solcast itself at fixed local times and 40 min after sunrise, within the
  daily budget (one call kept for a retry; counted before sending; per UTC
  day), stores every answer and learns:
  - a factor from the flat site's power to light (against the station);
  - one weight per lead time (0–3, 3–6, 6–18, 18–30, 30–54 h) for combining
    Solcast's light with the light used today, starting at and pulled
    towards 0.
- **Served only** with its own out-of-sample check passed (≥ 14 days, light
  ≥ 5 % better, better on 5 of the last 7 days, day energy not worse) and the
  switch *Solcast combination* on; otherwise shadow. Switches itself off when
  the check fails.
- Sensors *Solcast combination* (state) and *Solcast improvement*; export
  files `solcast_*.csv`; diagnostics block `solcast` (key and site redacted).

### Notes
- Remove the HACS Solcast integration (or its polling automation) when this
  release goes live: both would share the same daily request budget.

## 0.1.36.0 — 2026-11-16 — measured light at the house

Design record: `OMSF_v0_1_36_House_GHI_Spec.md`; interface:
`docs/house_ghi_interface.md`. Release audit: `omsf_v0.1.36.0_release_audit.md`.

### Added (learning hub)
- **Sensor *House light (measured)*** (`sensor.solar_forecast_learning_house_ghi`):
  global horizontal irradiance (W/m²) of the last complete 15-minute window,
  from the inverters' energy through the members' PV model; quality
  good/uncertain/bad with a reason, `unavailable` when bad. Attributes:
  window start/end (UTC), clear-sky index and GHI, hour value and quality,
  last 8 windows, version, today's counts by reason.
- Independent of every forecast and of the learning (synthetic clear-sky
  light, measured station temperature, no learned factor).
- Every window stored two years; export `house_ghi.csv`, `house_ghi_days.csv`,
  `settings.json` → `house_ghi` (version history, rule parameters).
- Diagnostics block `house_ghi`.

### Changed
- **Same-day correction:** a newly measured valid signal makes the hub refresh
  the arrays at once (bounded to 60 s) before decisions are recorded. Found in
  the review of 16 Nov: on 5–8 Nov the signal at sunrise + 1 h existed but was
  not yet in the served forecast.
- A full learning reset keeps the house-light history (a measurement).

## 0.1.35.1 — 2026-10-21 — station check and same-day signal fixes

Found in the owner's export of 21 Oct (14 days of data). Release audit:
`omsf_v0.1.35.1_release_audit.md`.

### Fixed
- **Station check paused learning without reason.** It correlated hourly
  production with the station's light; passing clouds 8 km apart differ hour
  by hour (owner data: r 0.83 hourly, 0.91 in 3-hour sums, 0.93 daily; time
  alignment confirmed). It now correlates production with the members' model
  on the station's light in **3-hour sums** over 14 days; the limit stays
  0.85. The sensor *Station correlation* shows `blocks` and `basis`. The
  value is re-evaluated in the next nightly run.
- **Same-day correction had no signal at sunrise + 1 h.** Only one band lies
  between the inverters' 30-minute wait and that time; one band is now enough
  (the 0.3 kWh clear-sky minimum still applies).
- **Same-day signal intermittently invalid at :00 and :30.** The run comes
  40 s after a band ends, often before the counter has reported. A newest
  band without readings now moves the window back one band (the four latest
  confirmed bands) instead of failing.

## 0.1.35.0 — 2026-10-19 — same-day correction

Design record: `OMSF_v0_1_35_Same_Day_Spec.md` (confirmed by the owner on
19 Oct 2026). Release audit: `omsf_v0.1.35.0_release_audit.md`.

### Added (learning hub)
- **Same-day correction:** every 5 minutes after sunrise the hub measures
  how much darker or brighter the sky at the house is than forecast, from the
  last hour of the inverters' energy counters through the members' own PV
  model (response curves on clear-sky-shaped light). Today's remaining hours
  are pulled towards it; how strongly and for how long is learned from the
  owner's days (least squares, shrunk toward a 3-hour half-life, separately
  for "forecast expects clearing" and other days).
- Acts only with its **own nightly check** passed (≥ 7 usable days, ≥ 5 %
  smaller remaining-day energy error at sunrise + 1 h, 10:00 and 12:00, better
  on 5 of the last 7 days) **and** the new switch *Same-day correction* on.
  Shadow until then.
- **`watts_cautious`** on today's energy sensor after 10 usable days: the
  bands at about the 20th percentile, never above `watts`; sensor *Cautious
  coverage* shows how often reality fell below them.
- Sensors *Same-day correction*, *Same-day improvement*, *Cautious coverage*;
  example dashboard card; diagnostics; export `same_day_decisions.csv`,
  `same_day_bands.csv`; replay tool recomputes the persistence table.
- `next_hours` shows total cloud and estimated cell temperature.

### Changed
- The weather learning's skill check judges the **decision forecast** (first
  run from sunrise + 1 h on) instead of 06:00 (algorithm 3). Export file
  `forecast_0600.csv` is now `forecast_decision.csv` (the old file is removed).

### Upgrade note
- Store schema 3: the 06:00 records are dropped (not comparable); everything
  measured, the switches and the event log are kept. The weather learning's
  14-day count restarts. The same-day correction starts collecting at once;
  its switch is off.

## 0.1.34.2 clean-up — public repository (2026-10-15, no version change)

- Private installation data removed from the public files: test locations
  near the owner's home replaced by a neutral public location (Zurich city
  centre), the reference station and town names and its distance replaced by
  generic wording, the inverter brand removed from examples and audits.
  No code behaviour changed.
- New guard `tests/test_public_release.py`: no e-mail addresses; with the
  private `confidential.md` available, none of its listed strings may appear
  in any file. `confidential.md` is git-ignored and `export-ignore`.

## 0.1.34.2 — 2026-10-14 — total cloud, cell temperature, two-year memory

Design confirmed by the owner on 14 Oct 2026 (spec §4, §6, §8, §17 rows
16–20). Release audit: `omsf_v0.1.34.2_release_audit.md`.

### Changed (learning hub)
- **Total cloud** is a sixth predictor of the weather correction (scale
  30 %): some models behind Fusion give only total cloud.
- **Calibration per inverter by sky type × cell temperature** (9 cells
  instead of 3). Cell temperature is estimated as air temperature plus
  0.0342 K·m²/W × sunlight (the panels heat up in the sun; UV is not the
  driver and the thermal lag stays inside the hour).
- **Shaded hours left out of the calibration:** the nightly model re-run also
  computes the model without the shading geometry; hours in which the
  geometry removes more than 10 % are not used.
- **Two-year memory:** retention 760 days (was 400), evidence up to 740 days;
  weight half-life 90 days (was 8 weeks), never below 10 %; the same season
  a year earlier (±45 days) keeps at least 70 % (was ±30 days, 50 %). The
  calibration uses all stored hours with the same weights (was the last
  8 weeks). Store limit 16 MB (was 8 MB).
- `Calibration <group>` sensor state: the overcast/cool cell; the efficiency
  suggestion comes from the clear/warm cell.
- Export: production file gains `<group>_model_unshaded_kwh`.

### Fixed
- The store-size trim was capped at 400 days; now tied to the retention.

### Upgrade note
- The learning store is migrated once (schema 1 → 2, event `migrated`).
  Station hours, production, models, day decisions, the switches and the
  event log are kept. The forecast archive (rows without total cloud), the
  06:00 records and the old calibration are dropped, so the 28-day skill
  check and the evidence count restart from the upgrade day.

## 0.1.34.1 — 2026-10-13 — every station record (Fusion 0.3.5)

Release audit: `omsf_v0.1.34.1_release_audit.md`.

### Fixed
- **No station hour was ever complete on the live system** (13 Oct: 10 of
  19 ten-minute records reached the sensor state; MeteoSwiss publishes with
  a varying delay, so polling the latest value skips records). The hub now
  reads Fusion's new `recent_values` attribute (>= 0.3.5: every record of
  the last 6 hours) on every update, in the hourly run and in the startup
  backfill from the recorder history. The strict 5-of-6 rule is unchanged.
  A record is replaced only by one at least as complete.
- The state sensor's `since` was empty after a fresh start.
- The startup backfill's outcome was overwritten by the hourly report; it is
  now kept (`last_run` attribute `startup`, diagnostics `last_startup`).

### Unchanged
- With Fusion < 0.3.5 (no `recent_values`) everything behaves as in 0.1.34.

## 0.1.34 — 2026-10-13 — learning hub (self-learning weather correction)

Design record: `OMSF_v0_1_34_Learning_Spec.md` (confirmed by the owner on
12 Oct 2026). Release audit: `omsf_v0.1.34_release_audit.md`.

### Added
- **Learning hub** (new entry type, at most one): learns from the MeteoSwiss
  reference station (SwissWeather Fusion >= 0.3.4) and the inverters'
  energy counters how the local weather forecast errs, and corrects it.
  Stage 1: analog ensemble on six predictors (forecast clearness, sun
  elevation, low cloud, mid/high cloud, temperature - dew point, lead time),
  shrunk to neutral on thin evidence. Stage 2: per-inverter calibration by
  sky type from the model re-run on measured light.
- **Owner control and safety:** starts neutral; acts only when the nightly
  skill check (28 days, 06:00 forecast, >= 5 % better, energy not worse)
  passes **and** the switch *Apply learning* is on; falls back by itself;
  every fault leaves the forecast raw; corrections bounded.
- **Transparency:** 7 hub sensors + 4 per group, 2 switches, per-hour
  explanation (similar past hours), raw and corrected totals on every
  member's `forecast_source`, hub diagnostics with the event log, nightly
  CSV/JSON export to `/config/open_meteo_solar_forecast/export/`,
  services `reset_learning` (with confirmation) and `export_learning`.
- `tools/learning_replay.py`: independent re-implementation that reproduces
  every stored correction and the skill check from the export.
- `examples/dashboard/learning.yaml`: dashboard with core cards only.

### Changed
- **Home Assistant platform (owner request, 13 Oct 2026):** runtime objects
  owned by `ConfigEntry.runtime_data` (no `hass.data`), typed entry aliases
  and data models (`runtime.py`), coordinator bound to its entry,
  `PARALLEL_UPDATES` on both platforms, learning computations in the
  executor on consistent copies, owner actions serialised with the runs.
  mypy: new modules clean under strict settings; the 38 findings in older
  modules are unchanged from 0.1.33.5 (backlog).
- **South geometry example refitted for 40° roofs** (owner, 12 Oct 2026);
  the 45° version is kept as `examples/shading/south_geometry_45deg.yaml`.
- The setup dialog offers a menu (PV array / learning hub) once a PV entry
  exists and no hub does.
- Recorder: the hub's per-hour explanation list is not recorded.
- SRF comment updated (Fusion 0.3.4 documents the hour averaging).

### Unchanged
- PV entries that are not in an inverter group, and every Open-Meteo-mode
  entry, behave exactly as in 0.1.33.5. While the hub is not in state
  `applied`, member forecasts are also unchanged (shadow mode).

## 0.1.33.5 — 2026-10-11 — partial shading (geometry and table)

### Added
- **Shading file per array** (optional, setup and options dialog): either a
  **geometry file** (`.yaml`: module field incl. bypass diodes, cell type and
  strings, plus boxes, gable-roof buildings, planar polygons, cylinders and
  cones with optional monthly transparency) that is ray-traced into a table,
  or a **shading table** (`azimuth elevation factor`, optionally per month).
- Applied every 15 minutes to the **direct** light on the panel plane only,
  identically for Open-Meteo, local and hybrid data. Electrical models:
  bypass-diode/string (default) or area.
- Faulty file: the array runs unshaded, a repair issue explains why, the
  dialog refuses the file with the same message; `forecast_source` attribute
  `shading`; diagnostics block `shading` (incl. removed share per refresh).
- `examples/shading/`: reference example with every obstacle type, the
  fitted geometry of the owner's South array and its table.
  `tools/shading_table.py`: geometry → table / file check without HA.
- Tests: 126 new (geometry against hand-calculable shadow edges, electrical
  model hand-worked, table format, application against pvlib, HA
  integration in all three modes, flows, issues, upgrade path, examples);
  mutations M74–M108.

### Unchanged
- Arrays without a shading file: the unmodified library class is used
  (Open-Meteo parity); the horizon file and its partial-shading switch work
  as before.

## 0.1.33.4 — 2026-10-06 — external audit remediation

Remediates the external ICS/OT audit of 0.1.33.3 (20 findings; triage in
`omsf_v0.1.33.3_external_audit_triage.md`, account in
`omsf_v0.1.33.4_release_audit.md`). With the owner's consent, the
"Open-Meteo mode unchanged" rule is relaxed for these safety fixes.

### Fixed
- **Hybrid, Open-Meteo down → "power now" 0 W in daylight (V-1, found during
  verification) / empty forecast reported as success (OMSF-004).** Partial
  local days keep their data for intraday values; an empty forecast is a
  failure, never a success.
- **Unbounded local input (OMSF-007/008):** irradiance and temperature lists
  limited to 500 entries and to [now − 48 h, now + 10 days].
- **Hybrid completeness (OMSF-011):** an Open-Meteo day needs all 24 hours.
- **Secrets in error text (OMSF-018):** URL query strings and key-like
  parameters removed, length ≤ 200, before any attribute or diagnostics.
- **Service `update_array_location` (OMSF-001/002):** registered once;
  validated coordinates; with more than one entry, `config_entry_id` is
  required (previously the last-loaded entry was changed silently).
- **Retained forecast age (OMSF-003):** served for at most 6 hours, in every
  mode; then the forecast sensors are unavailable and `forecast_source` reads
  `stale`.
- **Horizon file (OMSF-009):** size/row limits, finite values, elevation
  range, controlled message for every I/O problem. Endpoint tolerance
  unchanged for compatibility.
- **Malformed retained store (OMSF-012):** shape and value validation; a
  malformed store is discarded instead of blocking setup.
- **History store (OMSF-013):** failed read retried up to 3 times.
- **Recorder (OMSF-019):** `wh_period_15m` excluded like the other series.
- **Defensive parsing (OMSF-015/016).**
- **Test harness (T-1):** the fake weather service returned the wrong keys,
  so integration tests since 0.1.33.2 ran on the temperature fallback.

### Changed
- Snow depth: last valid value held for 24 h before "unavailable" is treated
  as no snow (OMSF-005).
- `forecast_source` attribute `data_quality` (temperature: forecast /
  current-value fallback; snow depth: sensor / held / assumed 0) (OMSF-006).

### Declined (documented)
- OMSF-017 (custom base URL is a supported feature), OMSF-020 (several
  entries are intended). OMSF-010 (DST) disputed: effect confined to night
  hours.

## 0.1.33.3 — 2026-10-06

### Added
- **Hybrid weather source** (`hybrid`): every local day the local data covers
  completely comes from the local computation, every other day from
  Open-Meteo, joined at local midnight. Open-Meteo is queried every 30 minutes
  (cached between the 10-minute local refreshes); if it fails, a cached
  estimate is used for up to 3 hours, then those days become unknown while the
  local days continue.
- `source` attribute (`local` / `open_meteo`) on the day sensors in local and
  hybrid mode; `forecast_source` state `hybrid`, attribute `hybrid_open_meteo`;
  diagnostics `day_sources`.
- Tests for hybrid mode (28 new), 13 new mutations.

### Changed
- **Release process:** `hacs.json` no longer uses `zip_release` / `filename`;
  HACS installs directly from the tag, no zip upload needed. The inherited
  `release.yml` workflow is removed.
- Translations (EN/DE) for the hybrid option and state.

### Unchanged
- Open-Meteo mode and local mode behave as in 0.1.33.2 (local mode adds only
  the `source` attribute).

Full account: `omsf_v0.1.33.3_release_audit.md`.

## 0.1.33.2 — 2026-10-06

### Added
- **Local weather source.** New setup/options choice *Weather data source*:
  `Open-Meteo API` (default, unchanged) or `Local (Home Assistant entities)`.
  Local mode computes the forecast from SwissWeather Fusion ≥ 0.3.3
  (hourly GHI/DNI/DHI series + hourly temperature) without any internet
  access, refreshing every 10 minutes.
- Auto-discovery of Fusion's irradiance and snow-depth sensors from the
  selected weather entity.
- Optional, explicit fallback to Open-Meteo when local data is unusable
  (default off: the last good forecast is kept).
- Diagnostic sensor `sensor.<name>_forecast_source`
  (`open_meteo` / `local` / `open_meteo_fallback` / `retained`) with
  `last_error` and `last_successful_update`.
- Diagnostics: `source` block with data-quality counters per refresh.
- German translations for all new strings.
- Test suite on a real Home Assistant (175 tests, 144 subtests), pvlib
  validation, mutation record (37/37 caught); ICS documentation set.

### Changed
- In local mode, day-based energy sensors report *unknown* for days the local
  data does not fully cover (instead of 0 Wh or an undercount).
- `hacs.json` minimum Home Assistant raised from 2022.11 to 2024.12.0 to match
  what the code already required (P-03).
- `manifest.json`: version 0.1.33.2, documentation/issue tracker point to the
  fork, `after_dependencies: weather`.

### Fixed (test infrastructure)
- `tests/test_config_flow.py` could not be imported on Home Assistant 2026.2
  (`to_field_list` missing) (P-01).
- The pre-existing unittest-based tests left no event loop, breaking any
  Home Assistant test run after them in the same session (P-02).

### Unchanged
- Open-Meteo mode: library arguments, 30-minute interval, retained-forecast
  fingerprint. No migration.

Full account: `omsf_v0.1.33.2_release_audit.md`.

## 0.1.33.1
Baseline fork of rany2/ha-open-meteo-solar-forecast 0.1.33.
