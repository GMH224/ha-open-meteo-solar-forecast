# Developer notes — GMH224 fork of ha-open-meteo-solar-forecast

Applies from v0.1.33.2 (updated for 0.1.34 to 0.1.35.1). Architecture and rationale:
[`OMSF_v0_1_33_2_Architecture_ICS.md`](OMSF_v0_1_33_2_Architecture_ICS.md).

## Module map

| Module | Role | Home Assistant imports |
|---|---|---|
| `__init__.py` | entry setup / unload / removal (also deletes the local history store); services; 0.1.34: two entry types (PV array, learning hub), each owning its runtime object in `runtime_data` | yes |
| `runtime.py` | typed entry aliases (`ArrayConfigEntry`, `HubConfigEntry`), TypedDict models, loaded-entry lookups (0.1.34) | yes (types only) |
| `learning.py` | **pure** learning engine: parsing, predictors, archive, analog ensemble, application, stage 2, quality control, gate, state, store (de)serialisation, export text (0.1.34) | **no** (enforced by test) |
| `house_ghi.py` | **pure** measured light at the house: window clear-sky GHI and elevation, quality rules, effective inverter limit (0.1.37.1), snow verdict, hour value, day counts, sensor attributes, store section, export (0.1.36) | **no** (enforced by test) |
| `solcast.py` | **pure** Solcast combination: call slots and budget, answer parsing, light from the flat site, pairs, factor and weight learning, out-of-sample check, store section, export (0.1.37) | **no** (enforced by test) |
| `same_day.py` | **pure** same-day correction engine: clear-sky index, response curves and inversion, counter bands, signal, persistence table (β, σ), cautious index, decision times, check, store section (0.1.35) | **no** (enforced by test) |
| `learning_hub.py` | HA glue for learning: store, station and counter listeners, hourly/nightly/5-minute runs, recorder statistics, coordinator interface, export files (0.1.34; same-day 0.1.35) | yes |
| `learning_entities.py`, `switch.py` | hub sensors and switches (0.1.34) | yes |
| `config_flow.py` | setup + options wizard; `local` step, validation, auto-discovery | yes |
| `coordinator.py` | refresh cycle; source selection; retained forecast; fallback policy; day coverage | yes |
| `local_provider.py` | **HA glue for the local source**: live entity reads, history store, `LocalOpenMeteoSolarForecast` adapter, Fusion companion discovery | yes |
| `local_source.py` | **pure engine**: validation, solar geometry, downscaling, transposition, payload synthesis, coverage | **no** (enforced by test) |
| `hybrid.py` | **pure**: day-level join of local and Open-Meteo estimates (0.1.33.3) | **no** (enforced by test) |
| `errors.py` | **pure**: sanitising error text before it reaches attributes/diagnostics (0.1.33.4) | **no** |
| `shading.py` | **pure**: shading table format, YAML geometry (validation, ray tracing, bypass-diode model), vectorised sun position, application to a response (0.1.33.5) | **no** (enforced by test) |
| `shading_provider.py` | HA glue for shading: bounded file read + cache, repair issues, `ShadingMixin`, `ShadedOpenMeteoSolarForecast` (0.1.33.5) | yes |
| `sensor.py` | forecast sensors + `forecast_source` diagnostic sensor; day masking | yes |
| `diagnostics.py` | export incl. `source` block | yes |
| `energy.py`, `recorder.py` | energy platform (0.1.34: via `runtime_data`, never the hub); recorder exclusions (0.1.34: + `hours`) | yes |

The upstream library `open_meteo_solar_forecast` is pinned to `==0.1.32`.
The adapter depends on two library internals: the `_request(uri, *, params)`
method and the fields it reads from the response (asserted by
`test_payload_has_exactly_the_fields_the_library_reads`). **Re-run the full
suite before changing the pin.**

## Rules for this codebase

1. **Open-Meteo mode must not change** unless that is the explicit purpose
   of a release. (0.1.33.4 relaxed this, with the owner's consent, for the
   safety fixes of the external audit; each deviation is listed in its
   release audit.) Every local-mode code path branches on
   `weather_source == "local"`; parity tests and mutation M25 guard this.
2. `local_source.py` stays pure (no HA, no I/O, no clock). Pass `now` in.
3. Untrusted input (entity states/attributes) is validated before use;
   rejection lists stay bounded.
4. A failure in local mode raises `LocalDataError`; it must never escape to
   Home Assistant as an unhandled exception.
5. Every new rule gets a test that fails when the rule is removed, and an
   entry in `tests/mutation/run_mutations.py`.
6. Every externally controlled collection has a size bound and every time
   series a time window (0.1.33.4). Mutation testing cannot find a *missing*
   rule; review each new input against this list.
7. Error text reaching an attribute or the diagnostics goes through
   `errors.sanitize_error`.
8. Shading (0.1.33.5) only ever reduces the **direct** part of the
   plane-of-array irradiance, and a table factor of 1 must leave a value
   bit-identical (`test_factor_one_leaves_the_payload_unchanged`, M108).
   Without any valid shading table the coordinator must keep the
   unmodified library class (M82).

9. Learning (0.1.34) never fails, blocks or delays a forecast beyond its own
   30 s bound: every learner fault leaves the forecast raw (M171–M173, M178).
   The corrected forecast is served **only** in hub state `applied`
   (gate passed and owner switch on; M170, M160, M174). Members not in a group and
   Open-Meteo entries are untouched (`test_entry_without_hub_or_group_*`).
10. No look-ahead: evidence is usable only after its day's quality decision,
    and a correction uses only evidence decided before its issue time
    (M124–M125). Stored corrections must stay reproducible from the export:
    run `tools/learning_replay.py` in the tests (`test_learning_replay.py`);
    any change that alters corrections bumps `learning.ALGORITHM_VERSION`.
11. Home Assistant ownership and concurrency (0.1.34): runtime objects live
    in `ConfigEntry.runtime_data` (never `hass.data`); cross-entry lookups
    go through `runtime.py` and return only loaded entries. Work in a worker
    thread receives `LearningData.view()`, never the live object; owner
    actions take the hub lock; the recorder is used only through
    `get_instance(hass).async_add_executor_job`. New and changed modules
    must pass `mypy` (`mypy.ini`) without new findings.
12. The learning store is versioned (`learning.STORE_SCHEMA_VERSION`).
    A change to the stored shape bumps it and adds a migration in
    `LearningData._from_json` that keeps every measurement it can
    (station hours, production, models, day decisions; 0.1.34.2: schema 1
    → 2, M211, M212, M217). Never discard measured data to simplify a
    migration: the owner relies on two years of memory for the seasons.
13. The repository is public. No private installation data in any file:
    no home or station location, no hardware brand/serials, no entry ids,
    no e-mail addresses. Tests use the neutral location in
    `tests/fusion_fixtures.py` (Zurich city centre). Private data live in
    `confidential.md` **outside** the repository (`../confidential.md`;
    git-ignored and `export-ignore` if copied in); `tests/test_public_release.py`
    fails if any string of its *Never publish* list appears in a file.

14. Same-day correction (0.1.35): it acts only on top of the forecast that
    would otherwise be served, only on today's remaining hours, only with
    its own check passed **and** its switch on (M253, M254, M262, M229,
    M230). A signal older than 15 min or from a failed run is never used
    (M255, M256). Its learning uses only days before the day it is applied
    to (M233, M240). Untrusted counter readings: unit, sign, step and
    freshness checked (M225–M227, M257, M258).

15. Signal window and station check (0.1.35.1): only the *newest* band may
    be skipped as pending; any older band without a reading refuses the
    signal (M269, M270). One band is enough, but never below the 0.3 kWh
    clear-sky minimum (M222, M268). The station check compares production
    with the model, not with station GHI, in 3-hour sums, and never counts a
    missing model hour as zero (M264–M267). Do not shorten the blocks: hour
    by hour, two places 8 km apart see different clouds.

16. Measured light at the house (0.1.36): **no forecast and no learned
    factor may enter it** - the model runs on `same_day.curve_records` with
    the station's measured temperature only (M289, M290). A bad window never
    carries a GHI and never makes the sensor available (M285, M287, M296);
    a missing counter is never zero (M276). Any change of the clear-sky model,
    the model input or a rule must raise `house_ghi.VERSION` (recorded with
    its date, M286); consumers rely on it. The history survives a full reset
    (M293) and is kept two years (M288, M299).

17. Solcast (0.1.37): **the key and site ID never leave the hub's options** -
    not into the store, an attribute, the export or diagnostics (M325). A
    call is counted and saved before it is sent; planned calls stop one
    below the limit (M300, M301, M304). The weights start at 0, are pulled
    towards 0 and stay in [0, 1] (M312, M313); learning and the check never
    see the judged day or later (M315, M316). Nothing is served without the
    check and the switch (M320, M321, M324).

18. Stored and external data (0.1.37.1, external review of 0.1.37.0): every
    stored field that is read back is validated on load, including derived
    check results (`learning.gate_problem`, M351–M358). Derived data that is
    malformed is dropped and recomputed (event `store_repaired`); only
    measurements justify a quarantine of the whole store. A stored time must
    carry its zone (M360, M364). Limits that the forecast applies (inverters)
    are read through the same rules wherever else they are used
    (`house_ghi.effective_ac_limit_w`, M340–M347). A model or check over a day
    judges the hours it has, with a coverage minimum, and never treats a day
    as complete because *some* hours exist (M332–M339). Caches compare
    content, not file metadata (M368).

19. Timers (0.1.37.2): every function handed to `async_track_time_change`,
    `async_call_later` or a state listener that touches the loop carries
    `@callback` (`test_every_timer_callback_is_marked`, M371–M375). The test
    environment (Python 3.13) tolerates a task started from a worker thread;
    Home Assistant on Python 3.14 does not, so a test that only fires the timer
    is not enough. A periodic job whose absence matters has a watchdog (the
    hourly run catches up an overdue nightly run, M376–M380).

20. Guards that pause the learning (0.1.37.3) judge what they are for: the
    station check looks for a station systematically unlike the house, so it
    uses accepted days and the share of rejected ones, not the raw days the
    day check already removed; its sample must stay large enough in winter
    (window grows to 28 days). Replay real installation data before changing
    such a limit, and record the replay in the constant's docstring.

21. A rejection label must name its cause (0.1.37.4). `not_representative`
    blames the station; a cause on the panels (snow, frost) gets its own
    status, so guards that count rejections judge the right thing. Before
    a guard counts a label, check every way a day can get it.

22. Evidence windows (0.1.37.5): a check that needs N clean days asks for N
    days, not for a calendar window that winter empties. It may reach further
    back (skill gate: 28 → 56 days), but the recent days keep a veto (no worse
    than raw, at least 7 of them when the window grew), so old evidence fills
    gaps and never outvotes the present.
23. Home Assistant reserves entity attribute names for its own features
    (2026.12: `Entity.group`). Integration data on entities uses names with
    no Home Assistant meaning (`group_name`); watch the "Detected that …"
    warnings in the test log at every baseline change.

24. Mutation testing (0.1.37.5): a mutant counts as caught only when a test
    fails — a killed or crashed run is `CRASHED` and is repeated. Test inputs
    for limits use the specified number, not the constant (`limit + 1` built
    from a mutated constant can exhaust memory instead of failing). Run the
    full catalogue at every baseline change (Home Assistant, Python, test
    framework), and at least once a quarter; per-release runs on changed
    modules miss gaps elsewhere (M09 was found only by a full run).
    A step wired into a sequence (startup, nightly) needs one test through the
    real sequence, not only a test of the step's method (M428).

## Running the tests

```bash
python3.14 -m venv .venv                 # Home Assistant 2026.12 needs Python >= 3.14.2
.venv/bin/pip install -r requirements-test.txt
.venv/bin/python -m pytest -q            # full suite (~100 s)
.venv/bin/python -m pyflakes custom_components tests tools
.venv/bin/python -m mypy custom_components/open_meteo_solar_forecast   # 41 known findings, none new (see below)
.venv/bin/python tests/mutation/run_mutations.py --out mutation_results.json   # 428 mutations, hours on 2 CPUs; --from/--to/--only
```

Test baseline (0.1.37.5): **Home Assistant 2026.12.2, Python 3.14**, with Home
Assistant's own test package `pytest-homeassistant` (same version number as
Home Assistant; it replaced the discontinued
`pytest-homeassistant-custom-component`, which stopped at HA 2026.10.4).
Tests import its helpers as `pytest_homeassistant.common`. It brings a real
Home Assistant and disables network sockets. It leaves a working folder
`tests/testing_config/` (ignored by git).

Home Assistant 2026.12 replaced two base libraries and redirects the old
names at import: `voluptuous` → `probatio`, `httpx` → `httpx2`. The integration
keeps `import voluptuous as vol`, which works on 2026.11 and 2026.12 alike;
`voluptuous` is not announced for removal. mypy reports the three service
schemas as `voluptuous.Schema` where 2026.12 types `probatio.Schema` (38
earlier findings + these 3 = 41). Switch to `import probatio` once Home
Assistant announces the end of the redirect, or when the minimum version is
raised to 2026.12. pvlib is a test-only reference; tests needing it
are skipped if it is absent (the test report states which).

Test files:

| File | Scope |
|---|---|
| `tests/test_local_source.py` | engine unit tests, rule by rule |
| `tests/test_local_physics_validation.py` | against pvlib: solar position, sunrise/sunset, Hay–Davies, end-to-end daily energy through the library |
| `tests/test_local_integration.py` | real HA: setup, failure modes, fallback, history, restart, snow, diagnostics, multi-array, config/options flow, Open-Meteo parity |
| `tests/test_translations_local.py` | translation coverage of every new UI string and error key |
| `tests/test_hybrid.py` | hybrid join rule, pure (0.1.33.3) |
| `tests/test_hybrid_integration.py` | real HA: hybrid cases, Open-Meteo cache/failure, provenance, parity, release process (0.1.33.3) |
| `tests/test_v0_1_33_4_audit_remediation.py` | regression tests for every remediated external-audit finding (0.1.33.4) |
| `tests/test_v0_1_37_1_audit_remediation.py` | regression tests for the seven findings of the external 0.1.37.0 review (0.1.37.1) |
| `tests/test_v0_1_37_2_nightly_timer.py` | timer marker and event-loop checks; nightly catch-up by the hourly run (0.1.37.2) |
| `tests/test_v0_1_37_3_station_check.py` | station check over accepted days, winter window, rejected-share guard, startup re-evaluation (0.1.37.3) |
| `tests/test_v0_1_37_4_frost.py` | frost day status, night temperature, re-judging stored days, station guard, startup (0.1.37.4) |
| `tests/test_v0_1_37_5_gate_window.py` | skill-gate window growth, recent-days safeguard, energy over the same window, startup re-evaluation, `Entity.group` left to Home Assistant (0.1.37.5) |
| `tests/test_shading_geometry.py` | geometry: every obstacle type against hand-calculable shadow edges, electrical model hand-worked, validation messages, work budget (0.1.33.5) |
| `tests/test_shading_table_apply.py` | table format, interpolation, vectorised sun vs engine and pvlib, application against pvlib beam (0.1.33.5) |
| `tests/test_shading_integration.py` | real HA: Open-Meteo/local/hybrid with shading, parity without, repair issues, flows, cache, diagnostics, upgrade (0.1.33.5) |
| `tests/test_shading_examples.py` | shipped examples, South geometry vs fitted analysis, CLI tool, translations, purity (0.1.33.5) |
| `tests/test_learning_engine.py` | learning engine rule by rule against hand calculations; synthetic bias recovery; store validation (0.1.34) |
| `tests/test_learning_hub.py` | real HA: hub setup, shadow/applied/raw serving, fail-safe, station parsing, switches, services, export, flows, dashboard, scheduling, concurrency, ownership (0.1.34) |
| `tests/test_learning_recorder.py` | real HA with the in-memory recorder: production statistics, nightly run, station backfill (0.1.34) |
| `tests/test_learning_replay.py` | the independent replay tool reproduces every stored correction and the gate; detects tampering (0.1.34) |
| `tests/test_config_flow.py` | pre-existing wizard tests (with HA-version shim) |
| `tests/fusion_fixtures.py` | builders for the exact Fusion v0.3.3 attribute shape |
| `tests/mutation/run_mutations.py` | mutation record |

## Releasing

From 0.1.33.3 `hacs.json` has no `zip_release`: HACS installs the
`custom_components/open_meteo_solar_forecast/` folder straight from the tag.
A release is: bump `manifest.json` version, commit, create a GitHub release
with a new tag. No asset upload. Before releasing, run the suite with
`confidential.md` available so `test_public_release.py` actually scans. (0.1.33.2 still needed the manually attached
zip; the inherited `release.yml` that built it is removed. Guarded by
`test_hacs_installs_from_the_tag_without_a_release_zip`.)

## Honest gaps

See §8 of the release audit and §7 of the test report. In short: no run on
a live Home Assistant with the real Fusion integration; the Fusion attribute
shape is reproduced from Fusion's source code, not captured from a live
instance; Home Assistant verified at 2026.2.3 only.
