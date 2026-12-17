"""Entities of the learning hub (0.1.34): the transparency layer.

Every number the learner uses to decide is visible here or in the hub's
diagnostics; see OMSF_v0_1_34_Learning_Spec.md §10.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfIrradiance
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from . import house_ghi as HG
from . import learning as L
from . import same_day as SD
from . import solcast as SC
from .const import ATTR_LEARNING_HOURS, DOMAIN
from .learning_hub import LearningHub

HUB_DEVICE_NAME = "Solar forecast learning"
ENTITY_PREFIX = "solar_forecast_learning"


def hub_device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        entry_type=DeviceEntryType.SERVICE,
        identifiers={(DOMAIN, entry_id)},
        manufacturer="Open-Meteo Solar Forecast",
        name=HUB_DEVICE_NAME,
    )


class HubEntity(Entity):
    """Pushed by the hub after every run and every owner action."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: LearningHub, key: str, group: str | None = None) -> None:
        self.hub = hub
        # 0.1.37.5: not `group` - Home Assistant 2026.12 reserves Entity.group for
        # its group entities (a string there stops working in 2027.2)
        self.group_name = group
        suffix = f"{slugify(group)}_{key}" if group else key
        self._attr_unique_id = f"{hub.entry.entry_id}_{suffix}"
        self._attr_device_info = hub_device_info(hub.entry.entry_id)
        self._attr_translation_key = key
        if group:
            self._attr_translation_placeholders = {"group": group}
        self.entity_id = f"{self.platform_domain}.{ENTITY_PREFIX}_{suffix}"

    platform_domain = "sensor"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.hub.add_listener(self.async_write_ha_state))

    def group_info(self) -> L.GroupInfo | None:
        return next((g for g in self.hub.groups if g.name == self.group_name), None)


# --------------------------------------------------------------------------
# Sensors
# --------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class HubSensorDescription(SensorEntityDescription):
    value: Callable[[LearningHub, str | None], Any]
    attributes: Callable[[LearningHub, str | None], dict[str, Any]] | None = None
    per_group: bool = False


def _gate(hub: LearningHub) -> dict[str, Any]:
    return hub.data.d.get("gate") or {}


def _state_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    state = hub.data.d["state"]
    return {
        "reason": state.get("reason"),
        "since": state.get("since"),
        "algorithm": L.ALGORITHM_VERSION,
        "apply_switch": hub.data.apply_switch,
        "frozen": hub.data.frozen,
        "configuration_problem": hub.config_problem,
        "store_fault": hub.store_fault,
        "groups": [{"name": g.name, "kwp": round(g.kwp, 2), "members": list(g.members)} for g in hub.groups],
        "station": hub.station_status,
    }


def _improvement(hub: LearningHub, _group: str | None) -> float | None:
    value = _gate(hub).get("improvement")
    return None if value is None else round(value * 100, 1)


def _gate_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    gate = _gate(hub)
    return {
        "rmse_raw_w_m2": gate.get("rmse_raw_w_m2"),
        "rmse_corrected_w_m2": gate.get("rmse_corrected_w_m2"),
        "days": gate.get("days"),
        "hours": gate.get("hours"),
        "passed": gate.get("passed"),
        "reasons": gate.get("reasons"),
        "evaluated": gate.get("evaluated"),
        "required_improvement_percent": L.GATE_MIN_IMPROVEMENT * 100,
        "required_days": L.GATE_MIN_DAYS,
    }


def _group_gate(hub: LearningHub, group: str | None) -> dict[str, Any]:
    result: dict[str, Any] = (_gate(hub).get("groups") or {}).get(group or "", {})
    return result


def _correction(day: str) -> Callable[[LearningHub, str | None], Any]:
    def value(hub: LearningHub, group: str | None) -> Any:
        info = next((g for g in hub.groups if g.name == group), None)
        return None if info is None else hub.group_correction(info, day)["difference_kwh"]

    return value


def _correction_attributes(day: str) -> Callable[[LearningHub, str | None], dict[str, Any]]:
    def attributes(hub: LearningHub, group: str | None) -> dict[str, Any]:
        info = next((g for g in hub.groups if g.name == group), None)
        if info is None:
            return {}
        result = hub.group_correction(info, day)
        result["applied"] = hub.applies
        return result

    return attributes


def _stage2(hub: LearningHub, group: str | None) -> dict[str, Any]:
    result: dict[str, Any] = (hub.data.d["stage2"].get("groups") or {}).get(group or "", {})
    return result


def _calibration_value(hub: LearningHub, group: str | None) -> float | None:
    item = _stage2(hub, group).get("overcast_cool")
    return None if item is None else item["factor"]


def _calibration_attributes(hub: LearningHub, group: str | None) -> dict[str, Any]:
    bins = _stage2(hub, group)
    clear = bins.get("clear_warm") or {}
    suggestion = None
    if clear.get("hours", 0) >= 40:
        suggestion = round((clear.get("ratio", 1.0) - 1.0) * 100, 1)
    return {
        "bins": bins,
        "computed": hub.data.d["stage2"].get("computed"),
        "suggested_efficiency_change_percent": suggestion,
        "note": "a clear-sky ratio settling away from 1 means the efficiency setting should change",
    }


def _station_r(hub: LearningHub, _group: str | None) -> float | None:
    rep = hub.data.d.get("representativeness") or {}
    return rep.get("r")


def _station_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    rep = dict(hub.data.d.get("representativeness") or {})
    excluded = [
        (day, item["status"]) for day, item in sorted(hub.data.d["days"].items()) if item["status"] != L.DAY_OK
    ]
    rep["last_excluded_day"] = excluded[-1] if excluded else None
    rep["required_r"] = L.REPRESENTATIVE_MIN_R
    rep["max_rejected_share"] = round(L.REPRESENTATIVE_MAX_REJECTED_SHARE, 3)  # 0.1.37.3
    return rep


def _albedo(hub: LearningHub, _group: str | None) -> float | None:
    for key in sorted(hub.data.d["station_hours"], reverse=True)[:48]:
        meas = hub.data.d["station_hours"][key]
        ghi, refl = meas[L.H["ghi"]], meas[L.H["refl"]]
        if ghi is not None and refl is not None and ghi > L.SNOW_MIN_GHI:
            return round(float(refl) / float(ghi), 3)
    return None


def _albedo_attributes(hub: LearningHub, group: str | None) -> dict[str, Any]:
    value = _albedo(hub, group)
    return {"snow_likely": None if value is None else value > L.SNOW_ALBEDO, "threshold": L.SNOW_ALBEDO}


def _next_hours_value(hub: LearningHub, _group: str | None) -> int:
    return sum(1 for item in hub.next_hours if item["kt_corrected"] != item["kt"] or item["kd_corrected"] != item["kd"])


def _next_hours_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    return {ATTR_LEARNING_HOURS: hub.next_hours, "applied": hub.applies}


def _evidence_value(hub: LearningHub, _group: str | None) -> int | None:
    return hub.evidence_info.get("hours")


def _evidence_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    return dict(hub.evidence_info)


def _last_run(hub: LearningHub, _group: str | None) -> datetime | None:
    value = hub.data.d.get("last_nightly")
    return dt_util.parse_datetime(value) if value else None


def _last_run_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    return {
        "nightly": hub.last_nightly,
        "hourly": hub.last_hourly,
        "startup": hub.last_startup,
        "store_bytes": hub.store_size,
    }


def _same_day_gate(hub: LearningHub) -> dict[str, Any]:
    return hub.data.d["same_day"].get("gate") or {}


def _same_day_value(hub: LearningHub, _group: str | None) -> float | None:
    signal = hub.signal
    if signal is None or not signal.valid or signal.e is None:
        return None
    return round(signal.e, 3)


def _same_day_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    table = hub.data.d["same_day"].get("table")
    return {
        "state": hub.same_day_state,
        "switch": hub.data.same_day_switch,
        "served": hub.same_day_applies,
        "signal": None if hub.signal is None else hub.signal.as_dict(),
        "computed": None if hub.last_same_day.get("signal_time") is None
        else hub.last_same_day["signal_time"].isoformat(),
        "beta": None if table is None else table.get("beta"),
        "sigma": None if table is None else table.get("sigma"),
        "lead_buckets": list(SD.BUCKET_LABELS),
        "prior_beta": list(SD.PRIOR_BETA),
        "usable_days": None if table is None else table.get("usable_days"),
        "last_run": {k: v for k, v in hub.last_same_day.items() if k != "signal_time"},
    }


def _same_day_improvement(hub: LearningHub, _group: str | None) -> float | None:
    value = _same_day_gate(hub).get("improvement")
    return None if value is None else round(value * 100, 1)


def _same_day_gate_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    gate = dict(_same_day_gate(hub))
    gate["required_improvement_percent"] = SD.GATE_MIN_IMPROVEMENT * 100
    gate["required_days"] = SD.GATE_MIN_DAYS
    gate["required_better_recent"] = f"{SD.GATE_RECENT_BETTER} of {SD.GATE_RECENT_DAYS}"
    return gate


def _coverage(hub: LearningHub, _group: str | None) -> float | None:
    value = _same_day_gate(hub).get("cautious_coverage")
    return None if value is None else round(value * 100, 1)


def _coverage_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    gate = _same_day_gate(hub)
    table = hub.data.d["same_day"].get("table") or {}
    return {
        "target_percent": 20.0,
        "checked": gate.get("cautious_checked"),
        "below": gate.get("cautious_below"),
        "published": (table.get("usable_days") or 0) >= SD.CAUTIOUS_MIN_DAYS,
        "required_days": SD.CAUTIOUS_MIN_DAYS,
        "usable_days": table.get("usable_days"),
    }


def _solcast_section(hub: LearningHub) -> dict[str, Any]:
    section: dict[str, Any] = hub.data.d["solcast"]
    return section


def _solcast_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    """0.1.37: what the combination learned and how the calls go (never the key)."""
    section = _solcast_section(hub)
    blend = section.get("blend") or {}
    now = dt_util.utcnow()
    options = hub.solcast_options
    latest = SC.latest_issue(section, now)
    return {
        "switch": hub.data.solcast_switch,
        "served": hub.blend_applies,
        "weights": blend.get("weights"),
        "lead_buckets_h": [f"{a}-{b}" for a, b in zip(SC.BUCKETS_H, SC.BUCKETS_H[1:])],
        "factor_w_m2_per_kw": blend.get("c"),
        "learned_hours": blend.get("hours"),
        "computed": blend.get("computed"),
        "calls_today": SC.calls_today(section, now),
        "daily_limit": None if options is None else options[2],
        "last_call": section.get("last_call"),
        "last_success": section.get("last_success"),
        "latest_forecast": None if latest is None else L.key_to_dt(latest[0]).isoformat(),
        "failures_in_a_row": section.get("failures"),
        "last_error": section.get("last_error"),
    }


def _solcast_improvement(hub: LearningHub, _group: str | None) -> float | None:
    value = (_solcast_section(hub).get("gate") or {}).get("improvement")
    return None if value is None else round(value * 100, 1)


def _solcast_gate_attributes(hub: LearningHub, _group: str | None) -> dict[str, Any]:
    gate = dict(_solcast_section(hub).get("gate") or {})
    gate["required_improvement_percent"] = L.GATE_MIN_IMPROVEMENT * 100
    gate["required_days"] = SC.GATE_MIN_DAYS
    gate["required_better_recent"] = f"{SC.GATE_RECENT_BETTER} of {SC.GATE_RECENT}"
    return gate


SOLCAST_STATES = ["not_configured", "collecting", "shadow", "eligible", "applied", "paused"]


SENSORS: tuple[HubSensorDescription, ...] = (
    HubSensorDescription(
        key="state", translation_key="state", device_class=SensorDeviceClass.ENUM,
        options=list(L.STATES), value=lambda hub, _g: hub.state, attributes=_state_attributes,
    ),
    HubSensorDescription(
        key="evidence", translation_key="evidence", state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="h", value=_evidence_value, attributes=_evidence_attributes,
    ),
    HubSensorDescription(
        key="irradiance_improvement", translation_key="irradiance_improvement",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        value=_improvement, attributes=_gate_attributes,
    ),
    HubSensorDescription(
        key="next_hours", translation_key="next_hours", state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="h", value=_next_hours_value, attributes=_next_hours_attributes,
    ),
    HubSensorDescription(
        key="station_correlation", translation_key="station_correlation",
        state_class=SensorStateClass.MEASUREMENT, value=_station_r, attributes=_station_attributes,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    HubSensorDescription(
        key="station_albedo", translation_key="station_albedo", state_class=SensorStateClass.MEASUREMENT,
        value=_albedo, attributes=_albedo_attributes, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    HubSensorDescription(
        key="last_run", translation_key="last_run", device_class=SensorDeviceClass.TIMESTAMP,
        value=_last_run, attributes=_last_run_attributes, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    HubSensorDescription(
        key="energy_error", translation_key="energy_error", per_group=True,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value=lambda hub, g: _group_gate(hub, g).get("mae_corrected_kwh"),
        attributes=lambda hub, g: _group_gate(hub, g),
    ),
    HubSensorDescription(
        key="correction_today", translation_key="correction_today", per_group=True,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, state_class=SensorStateClass.MEASUREMENT,
        value=_correction("today"), attributes=_correction_attributes("today"),
    ),
    HubSensorDescription(
        key="correction_tomorrow", translation_key="correction_tomorrow", per_group=True,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, state_class=SensorStateClass.MEASUREMENT,
        value=_correction("tomorrow"), attributes=_correction_attributes("tomorrow"),
    ),
    HubSensorDescription(
        key="calibration", translation_key="calibration", per_group=True,
        state_class=SensorStateClass.MEASUREMENT, value=_calibration_value, attributes=_calibration_attributes,
    ),
    HubSensorDescription(
        key="same_day_correction", translation_key="same_day_correction",
        state_class=SensorStateClass.MEASUREMENT, value=_same_day_value, attributes=_same_day_attributes,
    ),
    HubSensorDescription(
        key="same_day_improvement", translation_key="same_day_improvement",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        value=_same_day_improvement, attributes=_same_day_gate_attributes,
    ),
    HubSensorDescription(
        key="solcast_blend", translation_key="solcast_blend", device_class=SensorDeviceClass.ENUM,
        options=SOLCAST_STATES, value=lambda hub, _g: hub.solcast_state, attributes=_solcast_attributes,
    ),
    HubSensorDescription(
        key="solcast_improvement", translation_key="solcast_improvement",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        value=_solcast_improvement, attributes=_solcast_gate_attributes,
    ),
    HubSensorDescription(
        key="cautious_coverage", translation_key="cautious_coverage",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        value=_coverage, attributes=_coverage_attributes, entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


class HubSensor(HubEntity, SensorEntity):
    entity_description: HubSensorDescription

    def __init__(self, hub: LearningHub, description: HubSensorDescription, group: str | None = None) -> None:
        self.entity_description = description
        super().__init__(hub, description.key, group)

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.hub, self.group_name)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.hub, self.group_name)


class HouseGhiSensor(HubEntity, SensorEntity):
    """Measured light at the house (0.1.36): GHI of the last complete
    15-minute window, from the inverters' energy. ``unavailable`` when the
    window's quality is bad; interface: docs/house_ghi_interface.md."""

    _attr_device_class = SensorDeviceClass.IRRADIANCE
    _attr_native_unit_of_measurement = UnitOfIrradiance.WATTS_PER_SQUARE_METER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, hub: LearningHub) -> None:
        super().__init__(hub, "house_ghi")

    def _latest(self) -> HG.Window | None:
        return HG.latest(self.hub.house_windows(dt_util.utcnow(), hours=2))

    @property
    def available(self) -> bool:
        return HG.published(self._latest(), dt_util.utcnow())

    @property
    def native_value(self) -> float | None:
        window = self._latest()
        return window.ghi if HG.published(window, dt_util.utcnow()) and window is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now = dt_util.utcnow()
        return HG.attributes(self.hub.house_windows(now), now, self.hub.tz)


def hub_sensors(hub: LearningHub) -> list[SensorEntity]:
    entities: list[SensorEntity] = []
    for description in SENSORS:
        if description.per_group:
            entities += [HubSensor(hub, description, group.name) for group in hub.groups]
        else:
            entities.append(HubSensor(hub, description))
    entities.append(HouseGhiSensor(hub))
    return entities


# --------------------------------------------------------------------------
# Switches
# --------------------------------------------------------------------------


class ApplyLearningSwitch(HubEntity, SwitchEntity):
    """Owner's authority: corrections act only when this is on AND the
    skill gate has passed (state ``applied``)."""

    platform_domain = "switch"

    def __init__(self, hub: LearningHub) -> None:
        super().__init__(hub, "apply_learning")

    @property
    def is_on(self) -> bool:
        return self.hub.data.apply_switch

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"state": self.hub.state, "changed": self.hub.data.d["settings"].get("apply_changed")}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.hub.async_set_apply(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.hub.async_set_apply(False)


class FreezeLearningSwitch(HubEntity, SwitchEntity):
    """Frozen: evidence is still recorded, the model no longer changes."""

    platform_domain = "switch"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, hub: LearningHub) -> None:
        super().__init__(hub, "freeze_learning")

    @property
    def is_on(self) -> bool:
        return self.hub.data.frozen

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"intervals": self.hub.data.d["freeze"]}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.hub.async_set_frozen(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.hub.async_set_frozen(False)



class SolcastSwitch(HubEntity, SwitchEntity):
    """Owner's authority over the Solcast combination (0.1.37): it acts
    only when this is on AND its own check has passed."""

    platform_domain = "switch"

    def __init__(self, hub: LearningHub) -> None:
        super().__init__(hub, "solcast_switch")

    @property
    def is_on(self) -> bool:
        return self.hub.data.solcast_switch

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"state": self.hub.solcast_state,
                "changed": self.hub.data.d["settings"].get("solcast_changed")}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.hub.async_set_solcast(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.hub.async_set_solcast(False)


class SameDaySwitch(HubEntity, SwitchEntity):
    """Owner's authority over the same-day correction (0.1.35): it acts
    only when this is on AND its own check has passed."""

    platform_domain = "switch"

    def __init__(self, hub: LearningHub) -> None:
        super().__init__(hub, "same_day_switch")

    @property
    def is_on(self) -> bool:
        return self.hub.data.same_day_switch

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"state": self.hub.same_day_state,
                "changed": self.hub.data.d["settings"].get("same_day_changed")}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.hub.async_set_same_day(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.hub.async_set_same_day(False)
