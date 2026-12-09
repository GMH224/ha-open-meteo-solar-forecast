"""0.1.37.4: a day with too little production after a frosty night is
``frost`` (panels covered), not ``not_representative`` (station unlike the
house). Owner case 22 Nov-9 Dec 2026: five frost days were counted against the
station and paused the learning.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.open_meteo_solar_forecast import learning as L

from .test_learning_engine import DAY, GROUP, LAT, LON, NIGHT_AFTER, TZ, _full_day
from .test_learning_hub import basic

UTC = timezone.utc


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    yield


@pytest.fixture
async def zurich(hass):
    await hass.config.async_set_time_zone("Europe/Zurich")
    hass.config.latitude, hass.config.longitude = LAT, LON
    yield


def _temps(data, day, night: float, day_temp: float = 3.0, afternoon: float | None = None):
    """Station temperature for every local hour of ``day``: ``night`` before
    08:00, ``day_temp`` until 12:00, ``afternoon`` (default day_temp) after."""
    for k in L.local_day_hours(day, TZ):
        hour = datetime.fromtimestamp(k, TZ).hour
        temp = night if hour < 8 else (day_temp if hour < 12 else (afternoon if afternoon is not None else day_temp))
        row = data.d["station_hours"].get(k)
        if row is None:
            data.d["station_hours"][k] = [0.0, 0.0, 0.0, 280.0, None, temp, 6.0]
        else:
            row[L.H["temp"]] = temp


def _low_day(night: float, ratio: float = 0.4, **kw):
    data = L.LearningData()
    _full_day(data, DAY, prod_per_hour=ratio)
    _temps(data, DAY, night, **kw)
    return data


# -- day check ------------------------------------------------------------------------------


@pytest.mark.parametrize("night", [-4.2, -0.5, 0.0])
def test_low_day_after_frosty_night_is_frost(night):
    status, details = L.decide_day(_low_day(night), DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)
    assert status == L.DAY_FROST and details["night_min_c"] == night
    assert details["ratio"]["10K"] == pytest.approx(0.4)


@pytest.mark.parametrize("night", [0.1, 2.1, 8.0])
def test_low_day_after_mild_night_stays_not_representative(night):
    status, details = L.decide_day(_low_day(night, day_temp=night), DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)
    assert status == "not_representative" and details["night_min_c"] == night


def test_high_day_after_frosty_night_stays_not_representative():
    data = L.LearningData()
    _full_day(data, DAY, prod_per_hour=1.8)  # more than the model: frost cannot explain it
    _temps(data, DAY, -3.0)
    status, details = L.decide_day(data, DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)
    assert status == "not_representative" and "night_min_c" not in details


def test_ok_day_after_frosty_night_stays_ok():
    data = L.LearningData()
    _full_day(data, DAY)
    _temps(data, DAY, -3.0)
    assert L.decide_day(data, DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)[0] == L.DAY_OK


def test_cold_afternoon_alone_is_not_a_frosty_night():
    data = _low_day(night=3.0, day_temp=3.0, afternoon=-2.0)
    assert L.decide_day(data, DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)[0] == "not_representative"


def test_cold_late_morning_counts():
    data = _low_day(night=2.0, day_temp=-0.5)  # 08:00-12:00 below zero
    assert L.decide_day(data, DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)[0] == L.DAY_FROST


def test_without_temperature_it_stays_not_representative():
    data = L.LearningData()
    _full_day(data, DAY, prod_per_hour=0.4)
    for row in data.d["station_hours"].values():
        row[L.H["temp"]] = None
    status, details = L.decide_day(data, DAY, [GROUP], TZ, LAT, LON, NIGHT_AFTER)
    assert status == "not_representative" and "night_min_c" not in details


def test_night_min_temperature_uses_local_midnight_to_noon():
    data = L.LearningData()
    _temps(data, DAY, night=-1.0, day_temp=4.0, afternoon=-9.0)
    assert L.night_min_temperature(data, DAY, TZ) == -1.0
    assert L.night_min_temperature(L.LearningData(), DAY, TZ) is None


def test_frost_is_a_valid_stored_status():
    raw = L.LearningData().to_json()
    raw["days"][DAY] = {"status": "frost", "decided": 0, "details": {"night_min_c": -2.0}}
    assert L.LearningData.from_json(raw).d["days"][DAY]["status"] == L.DAY_FROST


# -- re-judging stored decisions ---------------------------------------------------------------


def _stored(data, day, status, ratio):
    data.d["days"][day] = {"status": status, "decided": 0,
                           "details": {"ratio": {"10K": ratio}} if ratio is not None else {}}


def test_rejudge_turns_only_frost_days():
    data = L.LearningData()
    days = [(datetime(2026, 11, 20) + timedelta(days=i)).date().isoformat() for i in range(7)]
    cases = [  # status, ratio, night
        ("not_representative", 0.31, -4.2),  # frost
        ("not_representative", 0.52, 0.0),  # frost (boundary)
        ("not_representative", 0.38, 2.1),  # mild night: stays
        ("not_representative", 2.04, -1.0),  # too much production: stays
        ("not_representative", None, -3.0),  # no ratio recorded: stays
        ("snow", 0.2, -5.0),  # other status: untouched
        (L.DAY_OK, 0.9, -5.0),
    ]
    for day, (status, ratio, night) in zip(days, cases, strict=True):
        _stored(data, day, status, ratio)
        _temps(data, day, night)
    changed = L.rejudge_frost_days(data, TZ)
    assert changed == days[:2]
    assert [data.d["days"][d]["status"] for d in days] == [
        "frost", "frost", "not_representative", "not_representative", "not_representative", "snow", "ok"]
    assert data.d["days"][days[0]]["details"]["rejudged"] == "0.1.37.4 frost rule"
    assert data.d["days"][days[0]]["details"]["night_min_c"] == -4.2
    assert L.rejudge_frost_days(data, TZ) == []  # once


def test_rejudge_uses_the_lowest_group_ratio_and_skips_mixed_days():
    data = L.LearningData()
    day = "2026-12-03"
    _temps(data, day, -2.0)
    data.d["days"][day] = {"status": "not_representative", "decided": 0,
                           "details": {"ratio": {"10k": 0.95, "5k": 0.45}}}
    assert L.rejudge_frost_days(data, TZ) == [day]
    other = "2026-12-04"
    _temps(data, other, -2.0)
    data.d["days"][other] = {"status": "not_representative", "decided": 0,
                             "details": {"ratio": {"10k": 0.45, "5k": 1.6}}}
    assert L.rejudge_frost_days(data, TZ) == []  # a group above the band is not frost


def test_rejudge_survives_odd_details():
    data = L.LearningData()
    for i, details in enumerate([None, "x", {"ratio": "x"}, {"ratio": {}}, {"ratio": {"10k": True}}]):
        day = f"2026-12-0{i + 1}"
        _temps(data, day, -3.0)
        data.d["days"][day] = {"status": "not_representative", "decided": 0, "details": details}
    assert L.rejudge_frost_days(data, TZ) == []


# -- station check ------------------------------------------------------------------------------


def test_frost_days_do_not_count_against_the_station():
    data = L.LearningData()
    first = datetime(2026, 11, 23)
    for i in range(10):
        day = (first + timedelta(days=i)).date().isoformat()
        data.d["days"][day] = {"status": L.DAY_FROST if i < 5 else L.DAY_OK, "decided": 0, "details": {}}
    rep = L.representativeness(data, [GROUP], datetime(2026, 12, 3, 2, 30, tzinfo=UTC), LAT, LON, TZ)
    assert rep["decided_days"] == 10 and rep["rejected_days"] == 0 and rep["representative"]


# -- hub ------------------------------------------------------------------------------------------


async def test_startup_rejudges_and_lifts_the_pause(hass, zurich, freezer):
    _, _, _, hub = await basic(hass, freezer)
    now = datetime(2026, 10, 7, 6, tzinfo=UTC)
    first = datetime(2026, 9, 26)
    frost_days = []
    for i in range(10):
        day = (first + timedelta(days=i)).date().isoformat()
        frosty = i in (1, 3, 5, 7)
        hub.data.d["days"][day] = {"status": "not_representative" if frosty else L.DAY_OK, "decided": 0,
                                   "details": {"ratio": {"10K": 0.4 if frosty else 0.9}}}
        _temps(hub.data, day, -2.0 if frosty else 4.0)
        if frosty:
            frost_days.append(day)
    hub.data.d["representativeness"] = {"r": None, "window_days": 14, "representative": False,
                                        "reason": "rejected_days", "rejected_days": 4, "decided_days": 10}
    hub._recompute_state(now)
    assert hub.data.d["state"]["reason"] == L.REPRESENTATIVE_REASON_REJECTED
    await hub._async_rejudge_frost(now)
    assert [hub.data.d["days"][d]["status"] for d in frost_days] == ["frost"] * 4
    rep = hub.data.d["representativeness"]
    assert rep["representative"] and rep["rejected_days"] == 0
    assert hub.data.d["state"]["reason"] != L.REPRESENTATIVE_REASON_REJECTED
    events = [e for e in hub.data.d["events"] if e[1] == "days_rejudged"]
    assert len(events) == 1 and "4 days now frost" in events[0][2]
    # a second startup changes nothing
    await hub._async_rejudge_frost(now)
    assert len([e for e in hub.data.d["events"] if e[1] == "days_rejudged"]) == 1


async def test_startup_without_frost_days_changes_nothing(hass, zurich, freezer):
    _, _, _, hub = await basic(hass, freezer)
    now = datetime(2026, 10, 7, 6, tzinfo=UTC)
    stored = {"r": 0.9, "window_days": 14, "representative": True, "reason": None}
    hub.data.d["representativeness"] = dict(stored)
    await hub._async_rejudge_frost(now)
    assert hub.data.d["representativeness"] == stored
    assert not [e for e in hub.data.d["events"] if e[1] == "days_rejudged"]
