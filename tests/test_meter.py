# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The LGAL Meter in a real Home Assistant against the device mock of its firmware."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.lg_aquatic_life.api import LgalApi
from custom_components.lg_aquatic_life.const import DOMAIN

from conftest import MAC

# the entities a meter has by its kind, besides those of every device
def _limits(name: str) -> set[str]:
    return {f"number.{name}_low", f"number.{name}_high"}


PROBE = {"sensor.probe_state", "number.fixed_celsius", "select.water", "select.temperature_source"}
SENSOR = {"sensor.temperature", "sensor.temperature_state"} | _limits("temperature")
PH = {"sensor.ph", "sensor.condition", "sensor.calibrated_at", "sensor.next_calibration", "binary_sensor.calibration_due",
      "number.remind_months"} | _limits("ph")
EC = {"sensor.salinity", "sensor.conductivity", "sensor.calibrated_at"} | _limits("salinity")
OWN = PROBE | SENSOR | PH | EC | _limits("conductivity")


async def _setup(hass: HomeAssistant, host: str, control: bool = True) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": host, "api_key": "lgal_test"},
                            options={"control": control}, title="Meter")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


def _own(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    """The entities that only a meter has, as platform.key"""
    found = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return {f"{e.domain}.{e.unique_id.removeprefix(f'{MAC}_')}" for e in found} & OWN


def _state(hass: HomeAssistant, name: str) -> State:
    platform, key = name.split(".")
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{MAC}_{key}")
    assert entity_id, name
    return hass.states.get(entity_id)


async def _ask(host: str, path: str, method: str = "GET", body: dict | None = None) -> dict:
    async with aiohttp.ClientSession() as s, s.request(method, f"http://{host}{path}", json=body) as r:
        assert r.status == 200, await r.text()
        return await r.json()


async def _until(hass: HomeAssistant, there, timeout: float = 20) -> None:  # refreshes are 10 s apart
    deadline = asyncio.get_running_loop().time() + timeout
    while not there():
        assert asyncio.get_running_loop().time() < deadline, "it never came"
        await asyncio.sleep(0.05)
    await hass.async_block_till_done()


async def _unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(("kind", "model", "own", "values"), [
    ("ph", "LGAL Meter pH", PROBE | SENSOR | PH, {
        "sensor.ph": ("8.213", None), "sensor.temperature": ("25.4", "°C"), "sensor.probe_state": ("ok", None),
        "sensor.condition": ("good", None), "number.remind_months": ("12", "mo"), "select.water": ("sea", None),
        "binary_sensor.calibration_due": ("off", None), "binary_sensor.warning": ("off", None)}),
    ("ec", "LGAL Meter EC", PROBE | SENSOR | EC, {
        "sensor.salinity": ("35.02", "PSU"), "sensor.conductivity": ("53060", "μS/cm"), "sensor.temperature": ("25.4", "°C"),
        "number.fixed_celsius": ("25.0", "°C"), "select.temperature_source": ("sensor", None)}),
    ("temp", "LGAL Meter Temp", SENSOR, {
        "sensor.temperature": ("25.4", "°C"), "sensor.temperature_state": ("ok", None), "binary_sensor.warning": ("off", None)}),
])
async def test_devices(hass: HomeAssistant, start_meter, kind: str, model: str, own: set[str], values: dict) -> None:
    entry = await _setup(hass, start_meter(KIND=kind, DEMO="1"))
    device = dr.async_get(hass).async_get(entry.runtime_data.coordinator.controller_device_id)
    assert device.model == model and (DOMAIN, MAC) in device.identifiers
    assert _own(hass, entry) == own
    for name, (value, unit) in values.items():
        state = _state(hass, name)
        assert (state.state, state.attributes.get("unit_of_measurement")) == (value, unit), name
    assert _state(hass, "binary_sensor.live_connection") and _state(hass, "update.firmware"), "what every device has"
    if kind == "ph":
        assert _state(hass, "sensor.condition").attributes["slope_base"] == 97.3
        days = (dt_util.utcnow() - dt_util.parse_datetime(_state(hass, "sensor.calibrated_at").state)) / timedelta(days=1)
        assert days == pytest.approx(2, abs=0.1)
    if kind == "ec":
        assert _state(hass, "sensor.calibrated_at").attributes["cell_constant"] == 1.0
    await _unload(hass, entry)


async def test_a_new_state_comes_at_once_a_value_with_the_query(hass: HomeAssistant, start_meter) -> None:
    host = start_meter()  # the water moves
    entry = await _setup(hass, host)
    coordinator = entry.runtime_data.coordinator
    await _until(hass, lambda: coordinator.ws_connected)
    changes = []
    coordinator.async_add_listener(lambda: changes.append(_state(hass, "sensor.probe_state").state))
    await asyncio.sleep(3)
    assert changes == [], "Home Assistant stores each change, and the value moves all the time"

    await _ask(host, "/mock/meter", "POST", {"probe": "implausible"})
    await _until(hass, lambda: _state(hass, "sensor.probe_state").state == "implausible")
    assert _state(hass, "sensor.ph").state == "unknown"
    warning = _state(hass, "binary_sensor.warning")
    assert warning.state == "on" and warning.attributes["conditions"] == ["probe_implausible"]
    await _unload(hass, entry)


async def test_settings(hass: HomeAssistant, start_meter) -> None:
    host = start_meter()
    entry = await _setup(hass, host)
    for platform, service, key, value in (
        ("select", "select_option", "water", {"option": "fresh"}),
        ("number", "set_value", "remind_months", {"value": 6}),
        ("number", "set_value", "fixed_celsius", {"value": 24.5}),
    ):
        target = {"entity_id": _state(hass, f"{platform}.{key}").entity_id}
        await hass.services.async_call(platform, service, target | value, blocking=True)
    config = await _ask(host, "/api/v1/meter/config")
    assert {k: v for k, v in config.items() if k != "limits"} == {
        "water": "fresh", "remind_months": 6, "fixed_celsius": 24.5, "temperature_source": "sensor"}
    assert _state(hass, "select.water").state == "fresh"
    assert _state(hass, "sensor.next_calibration").state < (dt_util.utcnow() + timedelta(days=200)).isoformat()
    await _unload(hass, entry)


async def test_limits(hass: HomeAssistant, start_meter) -> None:
    host = start_meter(DEMO="1")  # pH 8.213
    entry = await _setup(hass, host)
    await _until(hass, lambda: entry.runtime_data.coordinator.ws_connected)

    async def put(key: str, value: float) -> None:
        target = {"entity_id": _state(hass, f"number.{key}").entity_id}
        await hass.services.async_call("number", "set_value", target | {"value": value}, blocking=True)

    async def limits(name: str) -> dict:
        return (await _ask(host, "/api/v1/meter/config"))["limits"][name]

    # none is at the end of the range
    assert [_state(hass, f"number.ph_{side}").state for side in ("low", "high")] == ["0", "14"]
    await put("ph_high", 8.6)
    assert await limits("ph") == {"low": None, "high": 8.6} and _state(hass, "number.ph_high").state == "8.6"
    assert _state(hass, "binary_sensor.alarm").state == "off"
    await put("ph_low", 8.3)
    await _until(hass, lambda: _state(hass, "binary_sensor.alarm").state == "on")
    assert _state(hass, "binary_sensor.alarm").attributes["conditions"] == ["ph_low"]
    await put("ph_low", 0)
    await _until(hass, lambda: _state(hass, "binary_sensor.alarm").state == "off")
    assert await limits("ph") == {"low": None, "high": 8.6}
    with pytest.raises(HomeAssistantError):  # the lower one is above the upper one
        await put("ph_low", 9)
    await _unload(hass, entry)


async def test_the_water_says_which_value_has_limits(hass: HomeAssistant, start_meter) -> None:
    entry = await _setup(hass, start_meter(KIND="ec"))
    assert _own(hass, entry) == PROBE | SENSOR | EC
    water = _state(hass, "select.water").entity_id
    await hass.services.async_call("select", "select_option", {"entity_id": water, "option": "fresh"}, blocking=True)
    own = (PROBE | SENSOR | EC | _limits("conductivity")) - _limits("salinity")
    await _until(hass, lambda: entry.state is ConfigEntryState.LOADED and _own(hass, entry) == own)
    assert _state(hass, "number.conductivity_high").state == "500000"
    await _unload(hass, entry)


async def test_a_fixed_temperature_takes_the_sensor_away(hass: HomeAssistant, start_meter) -> None:
    entry = await _setup(hass, start_meter())
    assert _own(hass, entry) == PROBE | SENSOR | PH
    for option, own in (("fixed", PROBE | PH), ("sensor", PROBE | SENSOR | PH)):
        source = _state(hass, "select.temperature_source").entity_id
        await hass.services.async_call("select", "select_option", {"entity_id": source, "option": option}, blocking=True)
        await _until(hass, lambda: entry.state is ConfigEntryState.LOADED and _own(hass, entry) == own)  # noqa: B023
        assert _state(hass, "select.temperature_source").state == option
    await _unload(hass, entry)


async def test_a_calibration_brings_the_new_slope(hass: HomeAssistant, start_meter) -> None:
    host = start_meter(STEADY="0.2")
    entry = await _setup(hass, host)
    await _until(hass, lambda: entry.runtime_data.coordinator.ws_connected)
    await _ask(host, "/mock/meter", "POST", {"result": "aging"})
    await _ask(host, "/api/v1/meter/cal", "POST", {"action": "start"})
    await _until(hass, lambda: _state(hass, "sensor.probe_state").state == "calibrating")
    # probe and sensor are in the solution: what they measure there is nothing for an automation
    assert _state(hass, "sensor.temperature_state").state == "calibrating"
    assert [_state(hass, f"sensor.{key}").state for key in ("ph", "temperature")] == ["unknown", "unknown"]

    with pytest.raises(HomeAssistantError) as err:  # an update ends in a restart, in the middle of it
        await entry.runtime_data.coordinator.async_install_update()
    assert err.value.translation_key == "err_calibration_running"

    async def reached(**there) -> None:
        while not there.items() <= (await _ask(host, "/api/v1/meter/cal")).items():
            await asyncio.sleep(0.05)

    for step in range(2):
        await reached(state="waiting", step=step, steady=100)
        await _ask(host, "/api/v1/meter/cal", "POST", {"action": "store"})
    await reached(state="done")
    await _ask(host, "/api/v1/meter/cal", "POST", {"action": "finish"})
    await _until(hass, lambda: _state(hass, "sensor.condition").state == "aging"
                 and _state(hass, "sensor.condition").attributes["slope_base"] == 88.1)
    at = dt_util.parse_datetime(_state(hass, "sensor.calibrated_at").state)
    assert abs(dt_util.utcnow() - at) < timedelta(minutes=1)
    await _unload(hass, entry)


@pytest.mark.parametrize(("settings", "alarm", "warning", "conditions"), [
    ({}, "off", "off", []),
    ({"PROBE": "uncalibrated"}, "off", "on", ["probe_uncalibrated"]),
    ({"PROBE": "no_ezo", "TEMPERATURE": "no_sensor"}, "off", "on", ["probe_no_ezo", "temperature_no_sensor"]),
    ({"PROBE": "wrong_ezo"}, "off", "on", ["probe_wrong_ezo"]),
    ({"KIND": "temp", "TEMPERATURE": "no_converter"}, "off", "on", ["temperature_no_converter"]),
    ({"SUPPLY": "9.4"}, "off", "on", ["supply_low"]),
    ({"SUPPLY": "0"}, "on", "off", ["supply_missing"]),  # and the probe is off, not faulty
])
async def test_alarm_and_warning_like_the_status_led(
    hass: HomeAssistant, start_meter, settings: dict, alarm: str, warning: str, conditions: list[str]
) -> None:
    host = start_meter(**settings)
    entry = await _setup(hass, host)
    shown = [_state(hass, f"binary_sensor.{k}") for k in ("alarm", "warning")]
    assert [s.state for s in shown] == [alarm, warning]
    assert all(s.attributes["conditions"] == conditions for s in shown)
    led = (await _ask(host, "/api/v1/system/led"))["shown"]
    assert (led == "critical", led == "warning") == (alarm == "on", warning == "on"), "the same as the light of the device"
    await _unload(hass, entry)


async def test_another_kind_takes_the_old_entities_away(hass: HomeAssistant, start_meter) -> None:
    """The kind is stored over USB (tools/provision.py --kind), later too"""
    entry = await _setup(hass, start_meter())
    assert _own(hass, entry) == PROBE | SENSOR | PH
    await _unload(hass, entry)
    for kind, own in (("ec", PROBE | SENSOR | EC), ("temp", SENSOR)):
        hass.config_entries.async_update_entry(entry, data={**entry.data, "host": start_meter(KIND=kind)})
        if entry.state is not ConfigEntryState.LOADED:
            assert await hass.config_entries.async_setup(entry.entry_id)
        await _until(hass, lambda: entry.state is ConfigEntryState.LOADED and _own(hass, entry) == own)  # noqa: B023
        await _unload(hass, entry)


async def test_a_kind_nobody_knows_takes_nothing_away(hass: HomeAssistant, start_meter) -> None:
    """Nothing stored: the EZO says what it measures, and when that does not answer, nothing is known"""
    entry = await _setup(hass, start_meter(KIND=""))
    assert _own(hass, entry) == PROBE | SENSOR | PH
    await _unload(hass, entry)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "host": start_meter(KIND="", PROBE="no_ezo")})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.coordinator.kind is None
    assert _own(hass, entry) == PROBE | SENSOR | PH, "the history of the pH stays"
    await _unload(hass, entry)


async def test_actions_of_the_doser_are_not_for_a_meter(hass: HomeAssistant, start_meter) -> None:
    entry = await _setup(hass, start_meter())
    meter = entry.runtime_data.coordinator.controller_device_id
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "dose", {"device_id": meter, "pump": 1, "amount": 1}, blocking=True)
    assert err.value.translation_key == "doser_only"
    await _unload(hass, entry)


async def test_read_only(hass: HomeAssistant, start_meter) -> None:
    entry = await _setup(hass, start_meter(), control=False)
    found = {e.domain for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    assert found == {"sensor", "binary_sensor", "update"}
    fixed = _state(hass, "sensor.fixed_celsius")
    assert (fixed.state, fixed.attributes["device_class"]) == ("25.0", "temperature")
    assert _state(hass, "sensor.water").state == "sea"
    await _unload(hass, entry)


async def test_config_flow(hass: HomeAssistant, start_meter) -> None:
    host = start_meter(KIND="ec")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": host, "api_key": "lgal_x"})
    assert result["type"] == "create_entry" and result["title"].startswith("LGAL Meter EC")
    assert result["description"] == "default", "without the cards, they are for a doser"
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.unique_id == MAC and _own(hass, entry) >= {"sensor.salinity"}

    # its own pages in the sidebar: a meter always had them
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"control": False, "web_ui": True})
    assert result["type"] == "create_entry" and entry.options["web_ui"] is True
    await hass.async_block_till_done()
    await _unload(hass, entry)


async def test_the_state_of_a_newer_firmware(hass: HomeAssistant, start_meter) -> None:
    """A state this integration does not know yet must not break it"""
    get = LgalApi.get

    async def newer(self, path, **params):
        answer = await get(self, path, **params)
        if path == "/api/v1/meter/state":
            answer["probe"] |= {"state": "dreaming", "condition": "vintage"}
        return answer

    with patch.object(LgalApi, "get", newer):
        entry = await _setup(hass, start_meter())
        assert [_state(hass, f"sensor.{k}").state for k in ("probe_state", "condition", "ph")][:2] == ["unknown", "unknown"]
        assert float(_state(hass, "sensor.ph").state) == pytest.approx(8.2, abs=0.1)
        await _unload(hass, entry)
