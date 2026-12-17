# Open-Meteo Solar Forecast (GMH224 fork) v0.1.37.5 — ICS Test Report (addendum)

Addendum to `omsf_v0_1_37_4_ICS_quality_bug_testing_report.md`; release audit: `omsf_v0.1.37.5_release_audit.md`.

**Environment (new baseline):** Python 3.14.6, Home Assistant 2026.12.2, `pytest-homeassistant` 2026.12.2.
**Suite:** 850 passed (+156 subtests), privacy guard on, identical in the repository and from the release zip; pyflakes clean; mypy 41.

## Baseline change, step by step

1. The unchanged 0.1.37.4 suite was moved to the new framework (module name only, 9 files) and run on Home
   Assistant 2026.12.2 before any functional change: 828 passed after two test adaptations (schema
   serialisation via `probatio`, as the 2026.12 frontend receives it; one test waits for its options reload —
   2026.12 reports pending timers; the sensor releases its timer correctly via `async_on_remove`).
2. A full run with Python deprecation warnings enabled and Home Assistant's "Detected that …" reports
   collected: one report from the integration (`Entity.group`, removal 2027.2) and one deprecated call in the
   test helper (`asyncio.get_event_loop_policy`, removal Python 3.16). Both fixed; a second run shows none
   from the integration or its tests. Remaining notices come from third-party code (pvlib, backoff, Home
   Assistant's http server).
3. Static checks on the new baseline: pyflakes clean; mypy 41 (38 known + 3 service schemas now typed
   `probatio.Schema`; one `type: ignore` the new typing made redundant was removed).

## Replay with real data (not in the repository)

The integration's `evaluate_gate` on the owner's export of 17 Dec (decision forecasts, station hours, day
decisions, daily energy, production): with the window fixed at 28 days it reproduces the stored result
exactly (13 days, 70.67 / 61.50 W/m², +12.97 %, not passed); with 0.1.37.5 the window grows to 35 days, 20
clean days, +9.44 %, last 28 days +12.97 % from 13 days, energy 10k 3.88 → 3.04 kWh, 5k 2.05 → 1.21 kWh:
passed.

## New test module `tests/test_v0_1_37_5_gate_window.py` (21 tests)

| Test | Proves |
|---|---|
| `test_enough_clean_days_keep_the_28_day_window` | 14 recent clean days: window 28, an older bad day is not used |
| `test_owner_case_13_clean_days_grow_the_window_to_35` | the owner's case passes at 35 days; the old fixed window does not |
| `test_window_grows_in_steps_of_7` (4 cases) | 35, 42, 49, 56 days |
| `test_window_stops_at_56_days` | cap; reason names the window |
| `test_grown_window_needs_7_recent_clean_days` | 6 recent clean days with a grown window: not passed |
| `test_recent_days_worse_than_raw_block_the_gate` | recent −20 % with excellent older days: not passed |
| `test_recent_days_equal_to_raw_are_accepted` | boundary 0 % |
| `test_safeguard_also_applies_without_growth` | the recent veto also within 28 days |
| `test_few_recent_days_do_not_judge_the_safeguard` | below 7 recent days the veto does not judge; the count rule fails instead |
| `test_window_grows_for_missing_energy_days_too`, `test_window_grows_for_missing_light_days` | growth for either kind of evidence |
| `test_energy_is_judged_over_the_same_window` | worse older energy fails the energy check |
| `test_result_fields_without_data`, `test_settings_export_the_window_limits` | fields and exported limits |
| `test_learning_entities_leave_entity_group_to_home_assistant` | in Home Assistant 2026.12: no learning entity sets `Entity.group`, per-group names in `group_name`, no "sets a `group` attribute" report |
| `test_startup_reevaluates_a_check_of_the_earlier_rule` | a paused old-rule result becomes applied at startup; one event; once |
| `test_startup_leaves_a_check_of_the_new_rule_and_no_check` | no re-evaluation otherwise |
| `test_startup_runs_the_gate_reevaluation_step` | the real startup sequence runs the step (`last_startup["gate"] == "ok"`), window 35 (finding V-4) |

All 17 window/safeguard tests fail on 0.1.37.4.

### Changed tests

| Test | Change |
|---|---|
| 9 files | `pytest_homeassistant_custom_component` → `pytest_homeassistant` |
| `test_config_flow.py` | schema serialisation via `probatio.to_field_list` first |
| `conftest.py` | event loop without the deprecated policy API |
| `test_v0_1_37_1_audit_remediation.py::test_ics02_multi_array_entry_limits` | waits for the options reload |
| `test_v0_1_33_4_audit_remediation.py` (OMSF-008, 3 tests) | sizes from the specified limit (500/501), not from the constant (finding V-2) |
| `test_local_source.py` | new `test_published_instants_anchor_the_hour_start_not_the_hour_average` (finding V-3) |

## Method findings (full run)

See release audit §6: V-1 the runner counted a killed run as caught (now `CRASHED`, repeated); V-2 M54 was
only ever "caught" by an out-of-memory kill (tests fixed); V-3 M09 escaped on both baselines (test gap closed); V-4 M428 escaped because the startup tests called the method
directly (new test runs the real startup sequence).

## Mutations

New M410–M428 (19) and retargeted M156/M157 (the restructured gate): see the record. Because the whole test
basis changed (Home Assistant, framework, Python), the **full catalogue** was run on the new baseline:
**424 caught + 4 documented equivalent (M71, M117, M124, M364), 0 escaped, 0 crashed.** M54, M09 and M428
were repeated after their fixes (V-2, V-3, V-4) and are caught. New M410–M428: 19/19 caught.

| Equivalent | Why |
|---|---|
| M71, M117, M124 | unchanged since their records (see earlier reports) |
| M364 | a time without zone cannot be compared with the clock; the error is caught and the value ignored (the explicit check is defence in depth) |

Record: `tests/mutation/mutation_results_0.1.37.5.json`.
