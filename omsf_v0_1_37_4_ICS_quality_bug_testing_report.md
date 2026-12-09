# Open-Meteo Solar Forecast (GMH224 fork) v0.1.37.4 — ICS Test Report (addendum)

Addendum to `omsf_v0_1_37_3_ICS_quality_bug_testing_report.md`; release audit: `omsf_v0.1.37.4_release_audit.md`.

**Suite:** 828 tests passing (+156 subtests), with the privacy guard (`confidential.md` present); pyflakes clean; mypy 38 (the known set).

## Replay with real data (not in the repository)

The new day check and `rejudge_frost_days()` were run on the owner's export of 7 Dec (station hours with
temperature, production, model, stored decisions): exactly the five expected days became `frost`; a fresh
decision of every day since 14 Oct differs from the stored one only on these days; the station guard's count
fell from 9/28 to 4/28 (release audit §3).

## New test module `tests/test_v0_1_37_4_frost.py` (19 tests)

| Test | Proves |
|---|---|
| `test_low_day_after_frosty_night_is_frost` (−4.2, −0.5, 0.0 °C) | low day after a frosty night → `frost`, `night_min_c` recorded; boundary 0 °C included |
| `test_low_day_after_mild_night_stays_not_representative` (0.1, 2.1, 8.0 °C) | mild night → `not_representative` |
| `test_high_day_after_frosty_night_stays_not_representative` | too much production is never frost |
| `test_ok_day_after_frosty_night_stays_ok` | a normal day after a frosty night stays `ok` |
| `test_cold_afternoon_alone_is_not_a_frosty_night` | only local 00:00–12:00 counts |
| `test_cold_late_morning_counts` | below zero between 08:00 and 12:00 counts |
| `test_without_temperature_it_stays_not_representative` | no temperature → old behaviour |
| `test_night_min_temperature_uses_local_midnight_to_noon` | window and empty store |
| `test_frost_is_a_valid_stored_status` | store validation accepts `frost` |
| `test_rejudge_turns_only_frost_days` | of seven stored cases exactly the two frost days change; details marked; second run changes nothing |
| `test_rejudge_uses_the_lowest_group_ratio_and_skips_mixed_days` | one low group suffices; a group above the band prevents |
| `test_rejudge_survives_odd_details` | malformed stored details are skipped |
| `test_frost_days_do_not_count_against_the_station` | frost decided, not rejected |
| `test_startup_rejudges_and_lifts_the_pause` | in Home Assistant: four frost days re-judged, station check and state evaluated again, pause lifted, one event; idempotent |
| `test_startup_without_frost_days_changes_nothing` | no change, no event, station check untouched |

## Mutations M396–M409 (new): 14/14 caught

| ID | Mutation | Caught by |
|---|---|---|
| M396 | no frost status (old rule) | `test_low_day_after_frosty_night_is_frost` |
| M397 | frost also above the band | `test_high_day_after_frosty_night_stays_not_representative` |
| M398 | 0 °C not frosty | `test_low_day_after_frosty_night_is_frost[0.0]` |
| M399 | night window until midnight | `test_cold_afternoon_alone_is_not_a_frosty_night` |
| M400 | night window until 08:00 | `test_cold_late_morning_counts` |
| M401 | highest instead of lowest temperature | `test_low_day_after_frosty_night_is_frost` |
| M402 | guard counts frost | `test_frost_days_do_not_count_against_the_station` |
| M403 | re-judging ignores a group above the band | `test_rejudge_uses_the_lowest_group_ratio_and_skips_mixed_days` |
| M404 | re-judging uses the highest group ratio | same |
| M405 | re-judging touches other statuses | `test_rejudge_turns_only_frost_days` |
| M406 | hub never re-judges | `test_startup_rejudges_and_lifts_the_pause` |
| M407 | state not recomputed | same |
| M408 | station check not recomputed | same |
| M409 | `frost` not a valid stored status | `test_frost_is_a_valid_stored_status` |

## Regression

All 179 earlier mutants in `learning.py` and `learning_hub.py`: 177 caught, 2 equivalent as documented (M117, M124).

Record: `tests/mutation/mutation_results_0.1.37.4.json`.
