# Open-Meteo Solar Forecast (GMH224 fork) v0.1.37.5 — Release Audit (ICS)

**Release type:** guard rule (skill-gate window) and test-baseline update, owner-approved 17 Dec 2026
("with the safeguard should be fine"; "increase Home Assistant baseline to 2026.12"; "functions already
announced for deprecation we should update").

## 1. Finding (owner export of 17 Dec)

| Item | Evidence |
|---|---|
| Symptom | state `paused` since the nightly run of 17 Dec, event: "skill gate failed: 13/14 days with a complete decision forecast (sunrise + 1 h) and measurement; 10k: 13/14 days with energy data; 5k: 13/14 days with energy data" |
| Window 19 Nov – 16 Dec | 13 `ok`, 9 `frost`, 6 `not_representative` days; the frost rule (0.1.37.4) and the station guard (4/28) worked as designed |
| Skill on those 13 days | light +12.97 % (RMSE 70.67 → 61.50 W/m²), daily energy 10k 5.43 → 3.50 kWh, 5k 2.15 → 1.22 kWh |
| Cause | the gate needed 14 clean days in a fixed 28-day window; in winter excluded days (frost, fog) empty the window, and it flaps day by day as clean days leave the old end |

## 2. Change

| # | Rule |
|---|---|
| 1 | window 28 days; while it holds fewer than 14 clean days with light **or** energy data, it grows by 7 days, at most to 56 |
| 2 | unchanged: 14 days, light ≥ 5 % better, daily energy not worse (1 % tolerance), decision forecasts out of sample |
| 3 | safeguard: the clean days of the last 28 days must not show the corrected light worse than raw (improvement ≥ 0 %, judged from 7 days); a grown window needs at least 7 such days |
| 4 | result fields `window_days`, `recent_days`, `recent_improvement`; settings `gate_max_window_days`, `gate_recent_min_days`; the replay tool recomputes over the stored window |
| 5 | at startup, a check result of the earlier rule (no `window_days`) is evaluated again with the new window; state recomputed; event `gate_reevaluated` — the update takes effect at once, not at the next nightly run |
| 6 | `Entity.group` no longer set by the learning sensors (`group_name`) — Home Assistant 2026.12 reserves it and announces "This will stop working in Home Assistant 2027.2" |

Files: `learning.py` (`_gate_day`, `_improvement`, `evaluate_gate`, constants, settings), `learning_hub.py`
(`_async_refresh_old_gate`, startup step), `learning_entities.py`
(`group_name`), `shading_provider.py` (a `type: ignore` the new typing made redundant), `tools/learning_replay.py`,
tests, docs, `requirements-test.txt`, `.gitignore`, `manifest.json` 0.1.37.5.

## 3. Replay of the owner's data (export of 17 Dec, integration's own `evaluate_gate`)

| Rule | Window | Clean days | Light | Last 28 days | Energy 10k / 5k (kWh) | Passed |
|---|---|---|---|---|---|---|
| 0.1.37.4 (reproduces the stored result exactly: 13 days, 70.67 / 61.50 W/m²) | 28 | 13 | +12.97 % | — | 5.43 → 3.50 / 2.15 → 1.22 | no |
| 0.1.37.5 | 35 | 20 | +9.44 % | +12.97 % (13 days) | 3.88 → 3.04 / 2.05 → 1.21 | **yes** |

## 4. Safety analysis (ICS)

| Concern | Assessment |
|---|---|
| Can old days hide a recent degradation? | No: the last 28 days keep a veto (corrected light not worse than raw, judged from 7 days), and a grown window needs 7 recent clean days. Tests: recent −20 % with excellent older days → not passed; recent 6 days with a grown window → not passed |
| Are older days honest evidence? | Yes: every day uses the decision forecast issued that morning with only the knowledge then available; age does not change that |
| Scope | the window only grows when the last 28 days lack clean days; with 14 recent clean days nothing changes (test: a terrible day at day 30 is not used) |
| Fail direction | a failed gate still means the raw forecast; the change can only keep the learning on when 14 clean days and recent confirmation exist |
| Store | no schema change; new result fields only |

## 5. Home Assistant 2026.12 baseline

| Item | Result |
|---|---|
| Test environment | Python 3.14.6, Home Assistant 2026.12.2, `pytest-homeassistant` 2026.12.2 (Home Assistant's own test package; `pytest-homeassistant-custom-component` was discontinued on 3 Nov 2026 and stopped at HA 2026.10.4) |
| Test adaptations | module name `pytest_homeassistant` (9 files); schema serialisation via `probatio.to_field_list` (what the 2026.12 frontend receives); event loop without the deprecated policy API (Python 3.16 removal); one test waits for its options reload (2026.12 flags pending timers) — the sensor's timer is correctly released via `async_on_remove` |
| Announced deprecations from our code | one: `Entity.group` (removal 2027.2) → fixed. After the fix, a full run with deprecation warnings enabled shows none from the integration or its tests |
| Not announced, kept | `import voluptuous as vol`: Home Assistant 2026.12 redirects it to `probatio` on purpose, with no removal date; keeping it keeps the integration working on 2026.11 (owner's installation). Switch when announced or when the minimum version is raised |
| Static checks | pyflakes clean; mypy 41 = the 38 known + 3 service schemas typed `probatio.Schema` in 2026.12 (same object at runtime) |
| Minimum version | unchanged (`hacs.json` 2024.12.0); no 2026.12-only API is used. The release is tested on 2026.12.2 only |

## 6. Findings of the full mutation run (first since 0.1.35.0)

Since 0.1.35.0 each release ran the mutation catalogue on its changed modules only. The baseline change called
for a full run, which found four weaknesses in the verification method itself, none in the integration:

| ID | Finding | Fix |
|---|---|---|
| V-1 | **The runner counted a killed test run as "caught".** Any non-zero exit counted, including a process killed by the kernel (out of memory). The records since 0.1.34 show M54 as `CAUGHT []` (no failing test) for this reason | a run ended by a signal (exit < 0 or ≥ 128) is reported `CRASHED` and repeated; it never counts as caught |
| V-2 | **M54 (no size cap on the Fusion series) was never caught by a test.** The OMSF-008 tests built their oversized input from the constant (`MAX_SERIES_ENTRIES + 1`); the mutant sets it to 10⁹, so the test built 10⁹ entries and was killed | the tests use the specified limit (500 accepted, 501 rejected) and assert the constant; M54 now fails two tests cleanly |
| V-3 | **M09 (instant anchor ignored) escaped** on the new and on the old baseline (verified: unchanged 0.1.35.0 on Python 3.13 / HA 2026.2.3). The test series' published instants match the hour averages, so dropping the anchor moved the payload by ~0.02 W/m², inside the tolerance. The earlier records list it as caught; the run logs of that time no longer exist, so the reason cannot be reconstructed | new test `test_published_instants_anchor_the_hour_start_not_the_hour_average` (instants differ from the hour average, as when a cloud passes at the full hour); M09 fails it |
| V-4 | **M428 (startup re-evaluation step removed) escaped.** The startup tests called the re-evaluation method directly, so removing its call from the startup sequence went unnoticed | new test `test_startup_runs_the_gate_reevaluation_step` runs the real startup sequence; M428 fails it |

## 7. Verification

| Check | Result |
|---|---|
| Test suite (HA 2026.12.2, Python 3.14.6, privacy guard on) | 850 passed (+156 subtests), in the repository and again from the release zip |
| New tests on the 0.1.37.4 code | the 17 window/safeguard tests fail |
| pyflakes / mypy | clean / 41 (38 known + 3 `probatio.Schema`) |
| Full mutation catalogue (428) | 424 caught + 4 documented equivalent (M71, M117, M124, M364); 0 escaped, 0 crashed after the fixes V-1 to V-4 |
| Replay on the owner's export of 17 Dec | old rule reproduces the stored result exactly; new rule: window 35, 20 days, +9.44 %, recent +12.97 %, passed |
| Privacy | repository searched for the station, town, coordinates, keys and entry ids: none |

Details: `omsf_v0_1_37_5_ICS_quality_bug_testing_report.md`.

## 8. Owner actions

1. Release `v0.1.37.5`, HACS redownload, restart. At startup the check is evaluated again with the new window
   (event `gate_reevaluated`); expected: `applied`, window 35 days, 20 clean days.
2. Recommended: update Home Assistant to 2026.12.x, the version this release is tested on.

## 9. Open points

- Frost derating of the forecast; warm-day level 0.82 and morning tree losses (January low-sun work).
- `voluptuous` → `probatio` once Home Assistant announces the end of the redirect.
