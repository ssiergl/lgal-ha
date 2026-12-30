# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Entities every LG Aquatic Life device has from its core firmware (``lgal_core``): alarm and warning,
network, clock, supply, status LED, restart and firmware update. A device type lists them next to its own."""

from __future__ import annotations

from datetime import datetime, time, timezone
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.button import ButtonDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfElectricPotential

from .api import utc_dt
from .descriptions import (
    LgalBinarySensorDescription,
    LgalButtonDescription,
    LgalNumberDescription,
    LgalSensorDescription,
    LgalSwitchDescription,
    LgalTimeDescription,
    LgalUpdateDescription,
)


def _uptime_start(c, _n: int) -> datetime | None:
    info = c.info()
    uptime = (info.get("system") or {}).get("uptime_s")
    utc = (info.get("time") or {}).get("utc")
    if not isinstance(uptime, (int, float)) or not isinstance(utc, (int, float)) or utc <= 0:
        return None
    start = datetime.fromtimestamp(utc - uptime, tz=timezone.utc)
    return start.replace(second=0, microsecond=0)  # stable state, no change every poll


def _ip(c, _n: int) -> str | None:
    net = c.info().get("network") or {}
    return net.get("eth_ip") if net.get("active") == "lan" else net.get("wlan_ip") or net.get("eth_ip")


def _night(c) -> dict[str, Any]:
    return ((c.data.led or {}).get("night") or {}) if c.data else {}


def _parse_hm(text: Any) -> time | None:
    try:
        hours, minutes = str(text).split(":")
        return time(int(hours), int(minutes))
    except (ValueError, TypeError):
        return None


SENSORS = (
    LgalSensorDescription(
        key="supply_voltage", translation_key="supply_voltage",
        device_class=SensorDeviceClass.VOLTAGE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT, suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=lambda c, _n: "supply" in c.info(),
        value_fn=lambda c, _n: (c.info().get("supply") or {}).get("volts"),
    ),
    LgalSensorDescription(
        key="last_boot", translation_key="last_boot",
        device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_uptime_start,
        attrs_fn=lambda c, _n: {"reset_reason": (c.info().get("system") or {}).get("reset_reason")},
    ),
    LgalSensorDescription(
        key="ip_address", translation_key="ip_address", entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_ip,
    ),
    LgalSensorDescription(
        key="network", translation_key="network", entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.ENUM, options=["lan", "wlan", "none"],
        value_fn=lambda c, _n: (c.info().get("network") or {}).get("active"),
    ),
    LgalSensorDescription(
        key="time_source", translation_key="time_source", entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda c, _n: (c.info().get("time") or {}).get("source"),
        attrs_fn=lambda c, _n: {
            "timezone": (c.info().get("time") or {}).get("timezone"),
            "ntp_server": (c.info().get("time") or {}).get("ntp_server"),
            "last_ntp_sync": utc_dt((c.info().get("time") or {}).get("last_ntp_sync")),
        },
    ),
    LgalSensorDescription(
        key="heap_free", translation_key="heap_free", entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement="B", state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda c, _n: (c.info().get("system") or {}).get("heap_free"),
        attrs_fn=lambda c, _n: {
            "heap_min_free": (c.info().get("system") or {}).get("heap_min_free"),
            "heap_largest_block": (c.info().get("system") or {}).get("heap_largest_block"),
            "psram_free": (c.info().get("system") or {}).get("psram_free"),
        },
    ),
)

# What the device has to report: device_alarms() of its coordinator
ALARM = LgalBinarySensorDescription(
    key="alarm", translation_key="alarm", device_class=BinarySensorDeviceClass.PROBLEM,
    value_fn=lambda c, _n: c.device_alarms()["critical"],
    attrs_fn=lambda c, _n: {"conditions": c.device_alarms()["conditions"]},
)
WARNING = LgalBinarySensorDescription(
    key="warning", translation_key="warning", device_class=BinarySensorDeviceClass.PROBLEM,
    value_fn=lambda c, _n: c.device_alarms()["warning"],
    attrs_fn=lambda c, _n: {"conditions": c.device_alarms()["conditions"]},
)
CLOCK_PROBLEM = LgalBinarySensorDescription(
    key="clock_problem", translation_key="clock_problem", device_class=BinarySensorDeviceClass.PROBLEM,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda c, _n: not c.data.clock_valid or (c.info().get("time") or {}).get("rtc_ok") is False
    or bool((c.info().get("time") or {}).get("rtc_lost")),
    attrs_fn=lambda c, _n: {
        "time_valid": c.data.clock_valid,
        "rtc_ok": (c.info().get("time") or {}).get("rtc_ok"),
        "rtc_lost": (c.info().get("time") or {}).get("rtc_lost"),
    },
)
SUPPLY_PROBLEM = LgalBinarySensorDescription(
    key="supply_problem", translation_key="supply_problem", device_class=BinarySensorDeviceClass.PROBLEM,
    exists_fn=lambda c, _n: "supply" in c.info(),
    value_fn=lambda c, _n: (c.info().get("supply") or {}).get("state") in ("low", "missing"),
    attrs_fn=lambda c, _n: {"state": (c.info().get("supply") or {}).get("state")},
)
LIVE_CONNECTION = LgalBinarySensorDescription(
    key="live_connection", translation_key="live_connection", device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
    value_fn=lambda c, _n: c.ws_connected,
)

NUMBERS = (
    LgalNumberDescription(
        key="led_night_brightness", translation_key="led_night_brightness", entity_category=EntityCategory.CONFIG,
        native_min_value=0, native_max_value=100, native_step=1, native_unit_of_measurement=PERCENTAGE,
        exists_fn=lambda c, _n: bool(c.data.led), value_fn=lambda c, _n: _night(c).get("brightness"),
        set_fn=lambda c, _n, v: c.async_led({"brightness": int(v)}),
    ),
)

SWITCHES = (
    LgalSwitchDescription(
        key="led_night_mode", translation_key="led_night_mode", entity_category=EntityCategory.CONFIG,
        exists_fn=lambda c, _n: bool(c.data.led), value_fn=lambda c, _n: bool(_night(c).get("enabled")),
        set_fn=lambda c, _n, v: c.async_led({"enabled": bool(v)}),
        attrs_fn=lambda c, _n: {"active": _night(c).get("active")},
    ),
)

TIMES = (
    LgalTimeDescription(
        key="led_night_start", translation_key="led_night_start", entity_category=EntityCategory.CONFIG,
        exists_fn=lambda c, _n: bool(c.data.led), value_fn=lambda c, _n: _parse_hm(_night(c).get("start")),
        set_fn=lambda c, _n, v: c.async_led({"start": v.strftime("%H:%M")}),
    ),
    LgalTimeDescription(
        key="led_night_end", translation_key="led_night_end", entity_category=EntityCategory.CONFIG,
        exists_fn=lambda c, _n: bool(c.data.led), value_fn=lambda c, _n: _parse_hm(_night(c).get("end")),
        set_fn=lambda c, _n, v: c.async_led({"end": v.strftime("%H:%M")}),
    ),
)

BUTTONS = (
    LgalButtonDescription(
        key="restart", translation_key="restart", device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.DIAGNOSTIC, press_fn=lambda c, _n: c.async_reboot(),
    ),
    LgalButtonDescription(
        key="check_update", translation_key="check_update", entity_category=EntityCategory.DIAGNOSTIC,
        exists_fn=lambda c, _n: bool((c.data.release or {}).get("source")),
        press_fn=lambda c, _n: c.async_check_update(),
    ),
)

UPDATES = (
    LgalUpdateDescription(
        key="firmware", translation_key="firmware", entity_category=EntityCategory.CONFIG,
        exists_fn=lambda c, _n: c.data.release is not None,
    ),
)
