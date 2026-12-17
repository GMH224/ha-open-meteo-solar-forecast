"""0.1.37.5: the skill gate's window grows from 28 up to 56 days while it has
fewer than 14 clean days, with the recent-days safeguard. Owner case 17 Dec
2026: 13 clean days in 28 (9 frost, 6 not representative) paused a learning
that was +13 % better.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.open_meteo_solar_forecast import learning as L

from .test_learning_engine import GROUP, TZ, _day_hours_with_sun

UTC = timezone.utc
NOW = datetime(2026, 12, 17, 2, 30, tzinfo=UTC)


def _day(data, offset, *, raw_err=50.0, corr_err=0.0, status=L.DAY_OK, light=True, energy=True,
         energy_raw=20.0, energy_corr=18.0, actual=18.0, member="e1"):
    """A decided day ``offset`` days before NOW with its decision forecast
    (light error raw/corrected) and daily energy (raw/corrected/actual)."""
    day = (NOW.astimezone(TZ).date() - timedelta(days=offset)).isoformat()
    data.d["days"][day] = {"decided": 0, "status": status, "details": {}}
    if light:
        issue = {}
        for k in _day_hours_with_sun(day, 5)[:5]:
            e0h = 300.0
            data.d["station_hours"][k] = [150.0, 75.0, 0.0, 300.0, 10.0, 10.0, 6.0]
            issue[k] = [(150.0 + raw_err) / e0h, (150.0 + corr_err) / e0h, 0.3, 0.3, e0h]
        data.d["issue6"][day] = {"captured": 0, "hours": issue}
    if energy:
        hours = L.local_day_hours(day, TZ)
        for k in hours:
            data.d["production"].setdefault("10K", {})[k] = actual / len(hours)
        data.d["entry_days"][day] = {member: {"captured": 0, "raw": energy_raw * 1000, "corr": energy_corr * 1000}}
    return day


def _gate(data):
    return L.evaluate_gate(data, [GROUP], NOW, TZ)


def test_enough_clean_days_keep_the_28_day_window():
    data = L.LearningData()
    for offset in range(1, 15):
        _day(data, offset)
    _day(data, 30, raw_err=0.0, corr_err=500.0)  # a terrible older day outside the window
    gate = _gate(data)
    assert gate["passed"] and gate["window_days"] == 28 and gate["days"] == 14
    assert gate["recent_days"] == 14 and gate["improvement"] == pytest.approx(1.0)


def test_owner_case_13_clean_days_grow_the_window_to_35():
    data = L.LearningData()
    for offset in range(1, 29):
        _day(data, offset, status=L.DAY_OK if offset <= 13 else L.DAY_FROST)
    for offset in range(29, 36):
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == 35 and gate["days"] == 20 and gate["recent_days"] == 13
    assert gate["passed"] and gate["reasons"] == []
    # 0.1.37.4 rule (28 days fixed): 13/14, not passed
    old = L.LearningData()
    for offset in range(1, 14):
        _day(old, offset)
    assert not _gate(old)["passed"] and _gate(old)["window_days"] == 56


@pytest.mark.parametrize(("older_start", "window"), [(29, 35), (36, 42), (43, 49), (50, 56)])
def test_window_grows_in_steps_of_7(older_start, window):
    data = L.LearningData()
    for offset in range(1, 8):  # 7 recent clean days
        _day(data, offset)
    for offset in range(older_start, older_start + 7):
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == window and gate["days"] == 14 and gate["passed"]


def test_window_stops_at_56_days():
    data = L.LearningData()
    for offset in [*range(1, 8), 57, 58, 59]:
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == 56 and gate["days"] == 7 and not gate["passed"]
    assert gate["reasons"][0] == "7/14 days with a complete decision forecast (sunrise + 1 h) and measurement in 56 days"


def test_grown_window_needs_7_recent_clean_days():
    data = L.LearningData()
    for offset in [*range(1, 7), *range(43, 51)]:  # 6 recent, 8 older
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == 56 and gate["days"] == 14 and gate["recent_days"] == 6
    assert not gate["passed"] and "last 28 days: only 6/7 clean days" in gate["reasons"]


def test_recent_days_worse_than_raw_block_the_gate():
    data = L.LearningData()
    for offset in range(1, 11):  # recent: corrected worse than raw
        _day(data, offset, raw_err=50.0, corr_err=60.0)
    for offset in range(29, 49):  # older: very good
        _day(data, offset, raw_err=200.0, corr_err=0.0)
    gate = _gate(data)
    assert gate["window_days"] == 35 and gate["improvement"] > L.GATE_MIN_IMPROVEMENT
    assert gate["recent_improvement"] == pytest.approx(-0.2) and not gate["passed"]
    assert "last 28 days: corrected light worse than raw (-20.0%)" in gate["reasons"]


def test_recent_days_equal_to_raw_are_accepted():
    data = L.LearningData()
    for offset in range(1, 11):
        _day(data, offset, raw_err=50.0, corr_err=50.0)
    for offset in range(29, 49):
        _day(data, offset, raw_err=200.0, corr_err=0.0)
    gate = _gate(data)
    assert gate["recent_improvement"] == pytest.approx(0.0) and gate["passed"]


def test_safeguard_also_applies_without_growth():
    data = L.LearningData()
    for offset in range(1, 15):
        _day(data, offset, raw_err=50.0, corr_err=55.0)
    gate = _gate(data)
    assert gate["window_days"] == 28 and not gate["passed"]
    assert any(r.startswith("last 28 days: corrected light worse") for r in gate["reasons"])


def test_few_recent_days_do_not_judge_the_safeguard():
    """Below 7 recent days the worse-than-raw rule does not judge (too few),
    but a grown window then fails on the count rule."""
    data = L.LearningData()
    for offset in range(1, 4):
        _day(data, offset, raw_err=50.0, corr_err=80.0)
    for offset in range(29, 49):
        _day(data, offset)
    gate = _gate(data)
    assert not any("worse than raw" in r for r in gate["reasons"])
    assert "last 28 days: only 3/7 clean days" in gate["reasons"] and not gate["passed"]


def test_window_grows_for_missing_energy_days_too():
    data = L.LearningData()
    for offset in range(1, 15):
        _day(data, offset, energy=offset <= 10)  # light on 14 days, energy on 10
    for offset in range(29, 33):
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == 35 and gate["groups"]["10K"]["days"] == 14 and gate["passed"]


def test_window_grows_for_missing_light_days():
    data = L.LearningData()
    for offset in range(1, 15):
        _day(data, offset, light=offset <= 10)
    for offset in range(29, 33):
        _day(data, offset)
    gate = _gate(data)
    assert gate["window_days"] == 35 and gate["days"] == 14 and gate["passed"]


def test_energy_is_judged_over_the_same_window():
    data = L.LearningData()
    for offset in range(1, 8):
        _day(data, offset, energy_raw=20.0, energy_corr=18.0)
    for offset in range(29, 36):
        _day(data, offset, energy_raw=18.0, energy_corr=25.0)  # older energy much worse
    gate = _gate(data)
    assert gate["window_days"] == 35 and gate["groups"]["10K"]["days"] == 14
    assert not gate["groups"]["10K"]["passed"] and "10K: daily energy error would get worse" in gate["reasons"]


def test_result_fields_without_data():
    gate = _gate(L.LearningData())
    assert gate["window_days"] == 56 and gate["recent_days"] == 0 and gate["recent_improvement"] is None
    assert not gate["passed"]


def test_settings_export_the_window_limits():
    settings = L.export_settings(L.LearningData(), [GROUP], TZ, 47.0, 8.0)
    params = settings["parameters"]
    assert params["gate_window_days"] == 28 and params["gate_max_window_days"] == 56
    assert params["gate_recent_min_days"] == 7


# -- Home Assistant 2026.12 baseline ----------------------------------------------------------


@pytest.fixture
def _enable(enable_custom_integrations):
    yield


async def test_learning_entities_leave_entity_group_to_home_assistant(hass, _enable, freezer, caplog):
    """HA 2026.12 reserves ``Entity.group``; a string there is reported and
    stops working in 2027.2. Our group name lives in ``group_name``."""
    from homeassistant.helpers.entity import Entity

    from .test_learning_hub import basic

    _, _, _, hub = await basic(hass, freezer)
    await hass.async_block_till_done()
    entities = [e for e in hass.data["entity_components"]["sensor"].entities
                if e.entity_id.startswith("sensor.solar_forecast_learning_")]
    per_group = [e for e in entities if getattr(e, "group_name", None)]
    assert per_group, "expected per-group learning sensors"
    assert all(e.group is Entity.group for e in entities)
    assert {e.group_name for e in per_group} == {g.name for g in hub.groups}
    assert "sets a `group` attribute" not in caplog.text


# -- startup re-evaluation of a check of the earlier rule ---------------------------------------


@pytest.fixture
async def zurich(hass):
    from .fusion_fixtures import LAT, LON

    await hass.config.async_set_time_zone("Europe/Zurich")
    hass.config.latitude, hass.config.longitude = LAT, LON
    yield


async def _hub_with_owner_case(hass, freezer):
    from .test_learning_hub import basic

    _, _, _, hub = await basic(hass, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    member = hub.groups[0].members[0]
    data = hub.data
    for key in ("days", "issue6", "entry_days"):
        data.d[key].clear()
    data.d["production"].pop(hub.groups[0].name, None)
    for offset in range(1, 29):
        _day(data, offset, status=L.DAY_OK if offset <= 13 else L.DAY_FROST, member=member)
    for offset in range(29, 36):
        _day(data, offset, member=member)
    for day in list(data.d["days"]):  # production under the hub's group name
        for k in L.local_day_hours(day, TZ):
            if k in data.d["production"].get("10K", {}):
                data.d["production"].setdefault(hub.groups[0].name, {})[k] = data.d["production"]["10K"][k]
    await hub.async_set_apply(True)
    return hub


async def test_startup_reevaluates_a_check_of_the_earlier_rule(hass, zurich, _enable, freezer):
    hub = await _hub_with_owner_case(hass, freezer)
    old = L.evaluate_gate(hub.data, hub.groups, NOW, TZ)
    old.pop("window_days"), old.pop("recent_days"), old.pop("recent_improvement")
    old.update(passed=False, reasons=["13/14 days with a complete decision forecast (sunrise + 1 h) and measurement"])
    hub.data.d["gate"] = old
    hub.data.d["gate_history"].append({"evaluated": "2026-12-16T02:30:00+00:00", "algorithm": L.ALGORITHM_VERSION,
                                       "days": 14, "improvement": 0.124, "passed": True})
    hub._recompute_state(NOW)
    assert hub.data.d["state"]["state"] == L.STATE_PAUSED
    history = len(hub.data.d["gate_history"])
    await hub._async_refresh_old_gate(NOW)
    gate = hub.data.d["gate"]
    assert gate["window_days"] == 35 and gate["days"] == 20 and gate["passed"]
    assert hub.data.d["state"]["state"] == L.STATE_APPLIED
    assert len(hub.data.d["gate_history"]) == history + 1
    events = [e for e in hub.data.d["events"] if e[1] == "gate_reevaluated"]
    assert len(events) == 1 and "window 35 days: 20 days, passed" in events[0][2]
    await hub._async_refresh_old_gate(NOW)  # once: the new result has window_days
    assert len([e for e in hub.data.d["events"] if e[1] == "gate_reevaluated"]) == 1


async def test_startup_leaves_a_check_of_the_new_rule_and_no_check(hass, zurich, _enable, freezer):
    hub = await _hub_with_owner_case(hass, freezer)
    current = {"passed": False, "days": 3, "window_days": 56, "reasons": ["x"], "algorithm": L.ALGORITHM_VERSION}
    hub.data.d["gate"] = dict(current)
    await hub._async_refresh_old_gate(NOW)
    assert hub.data.d["gate"] == current
    hub.data.d["gate"] = None
    await hub._async_refresh_old_gate(NOW)
    assert hub.data.d["gate"] is None
    assert not [e for e in hub.data.d["events"] if e[1] == "gate_reevaluated"]


async def test_startup_runs_the_gate_reevaluation_step(hass, zurich, _enable, freezer):
    """The re-evaluation is part of the startup sequence, not only a method."""
    hub = await _hub_with_owner_case(hass, freezer)
    old = L.evaluate_gate(hub.data, hub.groups, NOW, TZ)
    old.pop("window_days"), old.pop("recent_days"), old.pop("recent_improvement")
    old.update(passed=False)
    hub.data.d["gate"] = old
    quiet = AsyncMock(return_value="skipped")
    freezer.move_to(NOW)
    with patch.object(hub, "_async_backfill_station", quiet), patch.object(
        hub, "_async_backfill_counters", quiet), patch.object(
        hub, "_async_refresh_old_representativeness", quiet), patch.object(
        hub, "_async_rejudge_frost", quiet), patch.object(
        hub, "async_run_hourly", AsyncMock()), patch.object(hub, "async_run_nightly", AsyncMock()):
        await hub.async_run_startup()
    assert hub.last_startup["gate"] == "ok"
    assert hub.data.d["gate"]["window_days"] == 35
    assert [e for e in hub.data.d["events"] if e[1] == "gate_reevaluated"]

