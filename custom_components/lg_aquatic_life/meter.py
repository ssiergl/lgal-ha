# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""LGAL Meter: pH, conductivity and salinity, or only the temperature (firmware project ``lgal_meter``).

One firmware for three devices: ``device.kind`` of the system info says which one it is (``ph``, ``ec``
or ``temp``). A device that does not know it measures what its EZO circuit is made for.

Data sources (see docs/technical.md of the firmware):

* ``GET /api/v1/meter/state``, ``/config`` and ``/probe`` every 30 s (10 s without WebSocket).
* WebSocket ``/api/v1/ws``: a new state of probe or temperature and a new calibration, at once. A value
  alone waits for the next query: it moves a little all the time, and Home Assistant stores each change.
* System info, update state and LED every 5 minutes, and with a new state.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from .coordinator import DeviceData, LgalCoordinator

PROJECT = "lgal_meter"
API = "/api/v1/meter"

PROBE_KINDS = ("ph", "ec")
PROBE_STATES = ("ok", "starting", "calibrating", "uncalibrated", "implausible", "wrong_ezo", "no_ezo", "off")
TEMPERATURE_STATES = ("ok", "starting", "calibrating", "no_sensor", "implausible", "no_converter", "off")
CONDITIONS = ("good", "aging", "worn", "doubtful")  # of a pH probe
WATERS = ("sea", "fresh")
TEMPERATURE_SOURCES = ("sensor", "fixed")
# states that turn the status LED yellow
PROBE_FAULTS = ("uncalibrated", "implausible", "wrong_ezo", "no_ezo")
TEMPERATURE_FAULTS = ("no_sensor", "implausible", "no_converter")
# readings: everything else in the state only changes when something happened
READINGS = ("ph", "us_cm", "psu", "compensation", "celsius", "ohms")


@dataclass
class MeterData(DeviceData):
    probe: dict[str, Any] = field(default_factory=dict)  # GET /api/v1/meter/state
    temperature: dict[str, Any] = field(default_factory=dict)  # in the same answer
    config: dict[str, Any] = field(default_factory=dict)  # GET /api/v1/meter/config
    details: dict[str, Any] = field(default_factory=dict)  # GET /api/v1/meter/probe: slope, cell constant


def _without_readings(part: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in part.items() if k not in READINGS}


class MeterCoordinator(LgalCoordinator[MeterData]):
    """One LGAL Meter."""

    _found: str | None = None  # the last EZO circuit the device named

    # -- polling and live push -------------------------------------------------------------

    async def _async_update_data(self) -> MeterData:
        data = MeterData() if self.data is None else copy.copy(self.data)
        state = await self._guard(self.api.get(f"{API}/state")) or {}
        self._take(data, state)
        data.config = await self._guard(self.api.get(f"{API}/config")) or {}
        data.details = await self._guard(self.api.get(f"{API}/probe")) or {}
        if await self._read_core(data):
            data.clock_valid = bool((data.info.get("time") or {}).get("valid"))
        return data

    def _take(self, data: MeterData, state: dict[str, Any]) -> None:
        data.probe, data.temperature = state.get("probe") or {}, state.get("temperature") or {}
        if data.probe.get("kind") in PROBE_KINDS:
            self._found = data.probe["kind"]

    def _on_status_frame(self, frame: dict[str, Any]) -> None:
        data = self.data
        if data is None or not frame.get("probe") or not frame.get("temperature"):
            return
        valid = bool(frame.get("time_valid", data.clock_valid))
        if valid == data.clock_valid and all(
            _without_readings(frame[part]) == _without_readings(getattr(data, part)) for part in ("probe", "temperature")
        ):
            return
        self._take(data, frame)
        data.clock_valid = valid
        self.async_update_listeners()
        # not in the frame: the slope after a calibration, the supply that is missing or back
        self.schedule_slow_refresh()
        self.hass.async_create_task(self.async_request_refresh())

    # -- views used by the entities ------------------------------------------------------

    @property
    def kind(self) -> str | None:
        """``ph``, ``ec`` or ``temp``, None as long as the device does not know it."""
        return (self.info().get("device") or {}).get("kind") or self._found

    @property
    def has_sensor(self) -> bool:
        """Does it measure the temperature, or calculate with a fixed one?"""
        return self.kind == "temp" or self.data.config.get("temperature_source") != "fixed"

    def layout(self) -> tuple[Any, ...]:
        return *super().layout(), self.kind, self.has_sensor

    def device_alarms(self) -> dict[str, Any]:
        info = self.info()
        supply = (info.get("supply") or {}).get("state")
        probe, temperature = self.data.probe.get("state"), self.data.temperature.get("state")
        missing = supply == "missing"
        warnings = [code for code, on in (
            ("supply_low", supply == "low"),
            # without the supply the clock module is off, not faulty
            ("rtc_fault", (info.get("time") or {}).get("rtc_ok") is False and not missing),
            ("time_invalid", not self.data.clock_valid),
            (f"probe_{probe}", probe in PROBE_FAULTS),
            (f"temperature_{temperature}", temperature in TEMPERATURE_FAULTS),
        ) if on]
        return {"critical": missing, "warning": bool(warnings), "conditions": ["supply_missing"] * missing + warnings}

    # -- commands -----------------------------------------------------------------------

    async def async_config(self, **changes: Any) -> None:
        await self.async_command(self.api.put(f"{API}/config", changes))
