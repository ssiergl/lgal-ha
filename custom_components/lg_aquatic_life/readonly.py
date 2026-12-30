# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read only: the device's settings as sensors instead of controls.

Without control (the option, see ``config_flow.control_allowed``) the numbers, selects and times
become sensors and the switches binary sensors, with the same key, name and icon: every value
stays visible and usable in automations, nothing can be changed. Buttons, the pump name (the
device name shows it) and the dose amount kept in Home Assistant are left out.
"""

from __future__ import annotations

import re
from datetime import time as dt_time

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .descriptions import LgalBinarySensorDescription, LgalSensorDescription, ModelEntities

# domains of the entities that change something on the device
CONTROL_DOMAINS = frozenset({"number", "select", "switch", "text", "time", "button"})
# buttons of earlier versions: "stop all" went with firmware 0.1.2 (the device stops one pump at a time)
RETIRED_BUTTONS = frozenset({"stop_all"})


def _category(category: EntityCategory | None) -> EntityCategory | None:
    # a sensor cannot be a configuration entity
    return EntityCategory.DIAGNOSTIC if category is EntityCategory.CONFIG else category


def _decimals(step: float | None) -> int | None:
    # as many decimals as the control's step: 0.01 → 2, 0.05 → 2, 1 → 0
    if step is None:
        return None
    text = f"{step:f}".rstrip("0").rstrip(".")
    return len(text.split(".")[1]) if "." in text else 0


def _hhmm(fn):
    def value(c, n):
        v = fn(c, n)
        return v.strftime("%H:%M") if isinstance(v, dt_time) else v
    return value


def read_only_sensors(entities: ModelEntities) -> tuple[LgalSensorDescription, ...]:
    """Numbers, selects and times as sensors."""
    common = lambda d: {  # noqa: E731
        "key": d.key, "translation_key": d.translation_key, "pump": d.pump, "exists_fn": d.exists_fn,
        "available_fn": d.available_fn, "attrs_fn": d.attrs_fn, "entity_category": _category(d.entity_category),
        "entity_registry_enabled_default": d.entity_registry_enabled_default,
    }
    out = [
        LgalSensorDescription(
            **common(d), value_fn=d.value_fn, native_unit_of_measurement=d.native_unit_of_measurement,
            suggested_display_precision=_decimals(d.native_step),
            device_class=SensorDeviceClass(d.device_class) if d.device_class else None,
        )
        for d in entities.numbers
    ]
    out += [
        LgalSensorDescription(
            **common(d), value_fn=lambda c, n, d=d: v if (v := d.value_fn(c, n)) in (d.options or ()) else None,
            device_class=SensorDeviceClass.ENUM, options=list(d.options or ()),
        )
        for d in entities.selects
    ]
    out += [LgalSensorDescription(**common(d), value_fn=_hhmm(d.value_fn)) for d in entities.times]
    return tuple(out)


def read_only_binary_sensors(entities: ModelEntities) -> tuple[LgalBinarySensorDescription, ...]:
    """Switches as binary sensors."""
    return tuple(
        LgalBinarySensorDescription(
            key=d.key, translation_key=d.translation_key, pump=d.pump, exists_fn=d.exists_fn,
            available_fn=d.available_fn, attrs_fn=d.attrs_fn, entity_category=_category(d.entity_category),
            entity_registry_enabled_default=d.entity_registry_enabled_default, value_fn=d.value_fn,
        )
        for d in entities.switches
    )


@callback
def async_remove_other_mode(hass: HomeAssistant, entry, entities: ModelEntities, coordinator) -> None:
    """Remove the entities of the other mode, retired ones and those the device has no longer (they would
    stay as "no longer provided")."""
    registry = er.async_get(hass)
    sensor_keys = {d.key for d in read_only_sensors(entities)}
    binary_keys = {d.key for d in read_only_binary_sensors(entities)}
    gone = {d.key for group in vars(entities).values() for d in group if d.gone_fn and d.gone_fn(coordinator, 0)}
    for reg in er.async_entries_for_config_entry(registry, entry.entry_id):
        key = re.sub(r"^p\d+_", "", reg.unique_id.removeprefix(f"{entry.unique_id}_"))
        if key in gone or reg.domain == "button" and key in RETIRED_BUTTONS:
            stale = True
        elif coordinator.control:
            stale = (reg.domain == "sensor" and key in sensor_keys) or (reg.domain == "binary_sensor" and key in binary_keys)
        else:
            stale = reg.domain in CONTROL_DOMAINS
        if stale:
            registry.async_remove(reg.entity_id)
