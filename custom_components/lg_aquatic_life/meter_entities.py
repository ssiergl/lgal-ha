# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Entities of the LGAL Meter. Which ones there are depends on its kind, and for the temperature on
whether it has a sensor for it."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfConductivity, UnitOfTemperature

from . import core_entities
from .api import utc_dt
from .descriptions import (
    LgalBinarySensorDescription,
    LgalNumberDescription,
    LgalSelectDescription,
    LgalSensorDescription,
    ModelEntities,
)
from .meter import CONDITIONS, PROBE_STATES, TEMPERATURE_SOURCES, TEMPERATURE_STATES, WATERS


def _only(*kinds: str) -> dict[str, Any]:
    """For meters of these kinds. When a meter gets another one (tools/provision.py --kind of the firmware),
    the entities of the old one go; as long as its kind is not known, there are none, and none go."""
    return {
        "exists_fn": lambda c, _n: c.kind in kinds,
        "gone_fn": lambda c, _n: c.kind is not None and c.kind not in kinds,
    }


# with a probe, also when it is not known yet which one
WITH_PROBE = {"exists_fn": lambda c, _n: c.kind != "temp", "gone_fn": lambda c, _n: c.kind == "temp"}
IN_SEA_WATER = {"exists_fn": lambda c, _n: c.kind == "ec" and c.salinity_counts,
                "gone_fn": lambda c, _n: c.kind is not None and not (c.kind == "ec" and c.salinity_counts)}
IN_FRESH_WATER = {"exists_fn": lambda c, _n: c.kind == "ec" and not c.salinity_counts,
                  "gone_fn": lambda c, _n: c.kind is not None and (c.kind != "ec" or c.salinity_counts)}
WITH_SENSOR = {"exists_fn": lambda c, _n: c.has_sensor, "gone_fn": lambda c, _n: not c.has_sensor}


def _one_of(value: Any, options: tuple[str, ...]) -> str | None:
    return value if value in options else None


def _calibration(c) -> dict[str, Any]:
    return c.data.probe.get("calibration") or {}


def _condition_attrs(c, _n: int) -> dict[str, Any]:
    slope = c.data.details.get("slope") or {}
    return {"slope_acid": slope.get("acid"), "slope_base": slope.get("base"), "offset_mv": slope.get("offset_mv")}


def _calibrated_attrs(c, _n: int) -> dict[str, Any]:
    out = {"points": _calibration(c).get("points")}
    if c.kind == "ec":
        out["cell_constant"] = c.data.details.get("k")
    return out


def _limits(name: str, value: str, top: float, step: float, **more: Any) -> tuple[LgalNumberDescription, ...]:
    """The lower and the upper limit of a value. A number cannot be empty: the end of the range is no limit"""

    def number(side: str, none: float) -> LgalNumberDescription:
        return LgalNumberDescription(
            key=f"{name}_{side}", translation_key=f"{name}_{side}", entity_category=EntityCategory.CONFIG,
            native_min_value=0, native_max_value=top, native_step=step, mode=NumberMode.BOX, **more,
            value_fn=lambda c, _n: none if c.limit(value, side) is None else c.limit(value, side),
            set_fn=lambda c, _n, v: c.async_config(limits={value: {side: None if v == none else round(float(v), 2)}}),
        )

    return number("low", 0), number("high", top)


SENSORS = (
    LgalSensorDescription(
        key="ph", translation_key="ph", **_only("ph"),
        device_class=SensorDeviceClass.PH, state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        value_fn=lambda c, _n: c.data.probe.get("ph"),
    ),
    LgalSensorDescription(
        key="salinity", translation_key="salinity", **_only("ec"),
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement="PSU", suggested_display_precision=1,
        value_fn=lambda c, _n: c.data.probe.get("psu"),
    ),
    LgalSensorDescription(
        key="conductivity", translation_key="conductivity", **_only("ec"),
        device_class=SensorDeviceClass.CONDUCTIVITY, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfConductivity.MICROSIEMENS_PER_CM,
        value_fn=lambda c, _n: c.data.probe.get("us_cm"),
    ),
    LgalSensorDescription(
        key="temperature", translation_key="temperature", **WITH_SENSOR,
        device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS, suggested_display_precision=1,
        value_fn=lambda c, _n: c.data.temperature.get("celsius"),
    ),
    LgalSensorDescription(
        key="probe_state", translation_key="probe_state", **WITH_PROBE,
        device_class=SensorDeviceClass.ENUM, options=list(PROBE_STATES), entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c, _n: _one_of(c.data.probe.get("state"), PROBE_STATES),
        attrs_fn=lambda c, _n: {"ezo_firmware": c.data.probe.get("firmware")},
    ),
    LgalSensorDescription(
        key="temperature_state", translation_key="temperature_state", **WITH_SENSOR,
        device_class=SensorDeviceClass.ENUM, options=list(TEMPERATURE_STATES), entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c, _n: _one_of(c.data.temperature.get("state"), TEMPERATURE_STATES),
    ),
    LgalSensorDescription(
        key="condition", translation_key="condition", **_only("ph"),
        device_class=SensorDeviceClass.ENUM, options=list(CONDITIONS), entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c, _n: _one_of(c.data.probe.get("condition"), CONDITIONS), attrs_fn=_condition_attrs,
    ),
    LgalSensorDescription(
        key="calibrated_at", translation_key="calibrated_at", **_only("ph", "ec"),
        device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c, _n: utc_dt(_calibration(c).get("calibrated_at")), attrs_fn=_calibrated_attrs,
    ),
    LgalSensorDescription(
        key="next_calibration", translation_key="next_calibration", **_only("ph"),
        device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c, _n: utc_dt(_calibration(c).get("due_at")),
    ),
    *core_entities.SENSORS,
)

BINARY_SENSORS = (
    LgalBinarySensorDescription(
        key="calibration_due", translation_key="calibration_due", **_only("ph"),
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda c, _n: bool(_calibration(c).get("due")),
    ),
    core_entities.ALARM, core_entities.WARNING, core_entities.CLOCK_PROBLEM,
    replace(core_entities.SUPPLY_PROBLEM, translation_key="supply"),  # 12 to 24 V, not 24 V
    core_entities.LIVE_CONNECTION,
)

NUMBERS = (
    LgalNumberDescription(
        key="fixed_celsius", translation_key="fixed_celsius", **WITH_PROBE, entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=0, native_max_value=50, native_step=0.1, mode=NumberMode.BOX,
        value_fn=lambda c, _n: c.data.config.get("fixed_celsius"),
        set_fn=lambda c, _n, v: c.async_config(fixed_celsius=round(float(v), 2)),
    ),
    LgalNumberDescription(
        key="remind_months", translation_key="remind_months", **_only("ph"), entity_category=EntityCategory.CONFIG,
        native_min_value=0, native_max_value=24, native_step=1, mode=NumberMode.BOX, native_unit_of_measurement="mo",
        value_fn=lambda c, _n: c.data.config.get("remind_months"),
        set_fn=lambda c, _n, v: c.async_config(remind_months=int(v)),
    ),
    *_limits("ph", "ph", 14, 0.01, **_only("ph"), device_class=NumberDeviceClass.PH),
    *_limits("salinity", "psu", 50, 0.1, **IN_SEA_WATER, native_unit_of_measurement="PSU"),
    *_limits("conductivity", "us_cm", 500000, 1, **IN_FRESH_WATER, device_class=NumberDeviceClass.CONDUCTIVITY,
             native_unit_of_measurement=UnitOfConductivity.MICROSIEMENS_PER_CM),
    *_limits("temperature", "celsius", 50, 0.1, **WITH_SENSOR, device_class=NumberDeviceClass.TEMPERATURE,
             native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    *core_entities.NUMBERS,
)

SELECTS = (
    LgalSelectDescription(
        key="water", translation_key="water", **WITH_PROBE, entity_category=EntityCategory.CONFIG, options=list(WATERS),
        value_fn=lambda c, _n: c.data.config.get("water"), set_fn=lambda c, _n, v: c.async_config(water=v),
    ),
    LgalSelectDescription(
        key="temperature_source", translation_key="temperature_source", **WITH_PROBE,
        entity_category=EntityCategory.CONFIG, options=list(TEMPERATURE_SOURCES),
        value_fn=lambda c, _n: c.data.config.get("temperature_source"),
        set_fn=lambda c, _n, v: c.async_config(temperature_source=v),
    ),
)

METER_ENTITIES = ModelEntities(
    sensors=SENSORS,
    binary_sensors=BINARY_SENSORS,
    numbers=NUMBERS,
    selects=SELECTS,
    switches=core_entities.SWITCHES,
    buttons=core_entities.BUTTONS,
    times=core_entities.TIMES,
    updates=core_entities.UPDATES,
)
