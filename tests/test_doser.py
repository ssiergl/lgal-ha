# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The integration in a real Home Assistant against the firmware's device mock."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import aiohttp
import pytest
import voluptuous as vol
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import slugify

from custom_components.lg_aquatic_life.api import DeviceIdentity, LgalApi, LgalConnectionError, identity_from_info
from custom_components.lg_aquatic_life.const import DOMAIN

from conftest import MAC


async def _setup(hass: HomeAssistant, host: str) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": host, "api_key": "lgal_test"}, title="Doser")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


def _eid(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, unique_id
    return entity_id


async def _get(host: str, path: str):
    async with aiohttp.ClientSession() as s, s.get(f"http://{host}{path}") as r:
        return await r.json()


async def _wait_for(predicate, timeout=8.0):
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if await predicate():
            return True
        await asyncio.sleep(0.1)
    return False


async def test_setup_devices_and_entities(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    pumps = await _get(mock_device, "/api/v1/pumps")
    fitted = tuple(p["pump"] for p in pumps["pumps"] if p["fitted"])
    assert coordinator.fitted == fitted

    # the doser and one child device per fitted pump
    registry = dr.async_get(hass)
    controller = registry.async_get_device_by_identifier(config_entry_id=entry.entry_id, identifier=(DOMAIN, MAC))
    assert controller is not None and controller.model == "LGAL Doser 5"
    children = dr.async_child_entries_for_config_entry(registry, entry.entry_id)
    assert len(children) == len(fitted)
    assert {c.parent_device_id for c in children} == {controller.id}
    named = {c.name for c in children}
    assert "KH" in named and "Calcium" in named
    # pump entity ids carry the pump number, not its name; the shown name follows the pump
    ents = er.async_get(hass)
    level = ents.async_get_entity_id("sensor", DOMAIN, f"{MAC}_p1_container_remaining")
    assert level == f"sensor.{slugify(controller.name)}_pump_1_container_remaining"
    pump1 = next(c for c in children if c.id == ents.async_get(level).device_id)
    assert hass.states.get(level).name.startswith(pump1.name)
    assert ents.async_get_entity_id("button", DOMAIN, f"{MAC}_p3_dose") == f"button.{slugify(controller.name)}_pump_3_dose"
    # the doser's entities: doser name and key, no area
    assert ents.async_get_entity_id("binary_sensor", DOMAIN, f"{MAC}_alarm") == f"binary_sensor.{slugify(controller.name)}_alarm"
    assert entry.data["entity_id_scheme"] == 2

    # values from the mock
    p1 = pumps["pumps"][0]
    state = hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_container_remaining"))
    assert float(state.state) == pytest.approx(p1["container"]["remaining_ml"], abs=1)
    assert hass.states.get(_eid(hass, "select", f"{MAC}_p1_mode")).state == p1["mode"]
    assert hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_schedule")).state == "spread"
    assert hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_next_dose")).state not in ("unknown", "unavailable")
    # pump 2 had a driver fault in its last run (mock): alarm of the device
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p2_driver_fault")).state == "on"
    alarm = hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_alarm"))
    assert alarm.state == "on" and "pump2_driver_fault" in alarm.attributes["conditions"]
    # it was a dose: the device keeps an alarm for it until one succeeds
    assert "pump2_dose_failed" in alarm.attributes["conditions"]
    failed = hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p2_dose_alarm"))
    assert (failed.state, failed.attributes["level"], failed.attributes["reason"]) == ("on", "critical", "fault")
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p1_dose_alarm")).state == "off"
    assert hass.states.get(_eid(hass, "update", f"{MAC}_firmware")) is not None
    activity = hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_activity"))
    assert activity.attributes["doser"] == MAC and activity.attributes["pump"] == 1

    # live connection is up
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def _true(value):
    return bool(value)


async def test_controller_registered_from_device_info(hass: HomeAssistant, mock_device: str) -> None:
    """Newer Home Assistant registers a DeviceInfo dataclass as is (unpacking it is deprecated)."""
    calls = []

    def from_info(self, *, config_entry_id, device_info, config_subentry_id=None):
        calls.append(device_info)
        return self.async_get_or_create(config_entry_id=config_entry_id, **device_info)

    with patch.object(dr.DeviceRegistry, "async_get_or_create_from_info", from_info, create=True):
        entry = await _setup(hass, mock_device)
    assert len(calls) == 1 and (DOMAIN, MAC) in calls[0]["identifiers"]
    device = dr.async_get(hass).async_get(entry.runtime_data.coordinator.controller_device_id)
    assert device and (DOMAIN, MAC) in device.identifiers


async def test_old_entity_ids_are_fixed_once(hass: HomeAssistant, mock_device: str) -> None:
    """Ids from pump names and areas (restored after removing and re-adding) are renamed once."""
    ents = er.async_get(hass)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": mock_device, "api_key": "lgal_test"}, title="Doser")
    entry.add_to_hass(hass)
    old_pump = ents.async_get_or_create("sensor", DOMAIN, f"{MAC}_p1_container_remaining", suggested_object_id="doser_kh_container_content", config_entry=entry)
    old_doser = ents.async_get_or_create("binary_sensor", DOMAIN, f"{MAC}_alarm", suggested_object_id="wohnzimmer_doser_alarm", config_entry=entry)
    assert old_pump.entity_id == "sensor.doser_kh_container_content"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    pump_id = ents.async_get_entity_id("sensor", DOMAIN, f"{MAC}_p1_container_remaining")
    doser_id = ents.async_get_entity_id("binary_sensor", DOMAIN, f"{MAC}_alarm")
    assert pump_id.endswith("_pump_1_container_remaining") and not pump_id.startswith("sensor.doser_kh")
    assert doser_id.endswith("_alarm") and "wohnzimmer" not in doser_id
    assert hass.states.get(pump_id) is not None and hass.states.get(old_pump.entity_id) is None
    assert entry.data["entity_id_scheme"] == 2

    # an id the user changes afterwards stays, also after a reload
    ents.async_update_entity(pump_id, new_entity_id="sensor.my_kh_level")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert ents.async_get_entity_id("sensor", DOMAIN, f"{MAC}_p1_container_remaining") == "sensor.my_kh_level"
    assert old_doser.unique_id == f"{MAC}_alarm"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_stop_all_button_is_removed(hass: HomeAssistant, mock_device: str) -> None:
    """The "stop all" button of versions up to 0.5.1 goes; the per-pump stop buttons stay."""
    ents = er.async_get(hass)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": mock_device, "api_key": "lgal_test"}, title="Doser")
    entry.add_to_hass(hass)
    ents.async_get_or_create("button", DOMAIN, f"{MAC}_stop_all", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ents.async_get_entity_id("button", DOMAIN, f"{MAC}_stop_all") is None
    assert ents.async_get_entity_id("button", DOMAIN, f"{MAC}_p1_stop") is not None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_dose_via_action_and_live_push(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    pump1 = coordinator.pump_device_ids[1]
    await hass.services.async_call(DOMAIN, "dose", {"device_id": pump1, "amount": 3}, blocking=True)
    running = _eid(hass, "binary_sensor", f"{MAC}_p1_running")

    async def is_running():
        await hass.async_block_till_done()
        return hass.states.get(running).state == "on"

    assert await _wait_for(is_running)
    # no "stop all" (the device stops one pump at a time): the doser itself needs a pump number
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "stop", {"device_id": coordinator.controller_device_id}, blocking=True)
    await hass.services.async_call(DOMAIN, "stop", {"device_id": coordinator.controller_device_id, "pump": 1}, blocking=True)

    async def stopped():
        await hass.async_block_till_done()
        return hass.states.get(running).state == "off"

    assert await _wait_for(stopped)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_failed_dose_raises_an_alarm_until_one_succeeds(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    result, alarm = _eid(hass, "sensor", f"{MAC}_p1_last_result"), _eid(hass, "binary_sensor", f"{MAC}_p1_dose_alarm")

    async def dose_ends(motor_open: int, *expected):
        async with aiohttp.ClientSession() as s, s.post(f"http://{mock_device}/mock/motor?open={motor_open}") as r:
            assert r.status == 200
        await hass.services.async_call(DOMAIN, "dose", {"device_id": coordinator.pump_device_ids[1], "amount": 0.2}, blocking=True)

        async def ended():
            await hass.async_block_till_done()
            last, dose = hass.states.get(result), hass.states.get(alarm)
            return (last.state, last.attributes["fault"], dose.state, dose.attributes["reason"]) == expected

        # the push brings the result at once, the alarm comes with the next query: Home Assistant may hold it back for 10 s
        assert await _wait_for(ended, timeout=15), (hass.states.get(result), hass.states.get(alarm))

    def conditions():
        return [c for c in coordinator.device_alarms()["conditions"] if c.startswith("pump1_")]

    before = conditions()
    await dose_ends(1, "fault", "motor_open", "on", "fault")
    assert set(conditions()) - set(before) == {"pump1_driver_fault", "pump1_dose_failed"}
    await dose_ends(0, "success", None, "off", None)
    assert conditions() == before
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_live_push_forgets_the_fault_of_an_earlier_run(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    result = _eid(hass, "sensor", f"{MAC}_p1_last_result")
    for last in ({"result": "fault", "fault": "motor_open", "at": 1000}, {"result": "success", "at": 2000}):
        entry.runtime_data.coordinator._on_status_frame({"pumps": [{"pump": 1, "activity": "idle", "last": last}]})
        state = hass.states.get(result)
        assert (state.state, state.attributes["fault"]) == (last["result"], last.get("fault"))
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(("status", "info", "condition", "critical"), [
    ({"level": "critical", "reason": "supply_missing"}, {}, "pump1_dose_failed", True),
    ({"level": "critical", "reason": "driver_unavailable"}, {}, "pump1_driver_unavailable", True),
    ({"level": "warning", "reason": "missed"}, {}, "pump1_dose_missed", False),
    (None, {"eeprom_ok": False}, "eeprom_fault", False),
])
async def test_alarm_and_warning_like_the_status_led(
    hass: HomeAssistant, mock_device: str, status: dict | None, info: dict, condition: str, critical: bool
) -> None:
    entry = await _setup(hass, mock_device)
    data = entry.runtime_data.coordinator.data
    for pump in data.pumps.values():  # no other alarm
        pump.update(last={}, container={}, tube={})
    for n, pump in data.status.items():
        pump["dose_alarm"] = status if n == 1 else None
    data.info.update(info)
    entry.runtime_data.coordinator.async_update_listeners()
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p1_dose_alarm")).state == ("on" if status else "off")
    alarm, warning = (hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_{k}")) for k in ("alarm", "warning"))
    assert (alarm.state, warning.state) == (("on", "off") if critical else ("off", "on"))
    assert alarm.attributes["conditions"] == warning.attributes["conditions"] == [condition]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_dose_alarm_comes_with_the_firmware_update(hass: HomeAssistant, mock_device: str) -> None:
    """Before firmware 0.1.8 there is no such entity, and the other alarms stay as they were; after the
    update of the device it appears without a restart of Home Assistant."""
    get = LgalApi.get

    async def older(self, path, **params):
        answer = await get(self, path, **params)
        if path == "/api/v1/schedule/status":
            for pump in answer["pumps"]:
                del pump["dose_alarm"]
        if path == "/api/v1/system/info":
            answer["firmware"]["version"] = "0.1.7"
        return answer

    dose_alarm = ("binary_sensor", DOMAIN, f"{MAC}_p2_dose_alarm")
    with patch.object(LgalApi, "get", older):
        entry = await _setup(hass, mock_device)
        coordinator = entry.runtime_data.coordinator
        assert er.async_get(hass).async_get_entity_id(*dose_alarm) is None
        alarm = hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_alarm"))
        assert alarm.state == "on" and [c for c in alarm.attributes["conditions"] if c.startswith("pump2_d")] == ["pump2_driver_fault"]
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert entry.runtime_data.coordinator is coordinator, "the same firmware: no reload"

    coordinator.schedule_slow_refresh()
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED and entry.runtime_data.coordinator is not coordinator
    assert hass.states.get(er.async_get(hass).async_get_entity_id(*dose_alarm)).state == "on"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_dose_button_uses_amount(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    amount = _eid(hass, "number", f"{MAC}_p3_dose_amount")
    await hass.services.async_call("number", "set_value", {"entity_id": amount, "value": 0.5}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": _eid(hass, "button", f"{MAC}_p3_dose")}, blocking=True)
    pumps = await _get(mock_device, "/api/v1/pumps")
    assert pumps["pumps"][2]["activity"] == "dosing"
    assert pumps["pumps"][2]["target_ml"] == pytest.approx(0.5)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_device_errors_are_translated(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    pump1, pump2 = coordinator.pump_device_ids[1], coordinator.pump_device_ids[2]
    # a lock time between pumps 1 and 2: while pump 2 doses, pump 1 is refused with the pump
    await hass.services.async_call(
        DOMAIN, "set_lock_rules",
        {"device_id": coordinator.controller_device_id, "manual": "reject", "rules": [{"pumps": [1, 2], "gap_min": 1}]},
        blocking=True,
    )
    await hass.services.async_call(DOMAIN, "dose", {"device_id": pump2, "amount": 5}, blocking=True)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(DOMAIN, "dose", {"device_id": pump1, "amount": 1}, blocking=True)
    assert err.value.translation_key == "err_collision_lock"
    assert err.value.translation_placeholders["pump"] == "2"
    # the policy "ask" (firmware 0.1.1): refused with the choice, then dosed over the lock time
    await hass.services.async_call(DOMAIN, "set_lock_rules", {"device_id": coordinator.controller_device_id, "manual": "ask"}, blocking=True)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(DOMAIN, "dose", {"device_id": pump1, "amount": 1}, blocking=True)
    assert err.value.translation_key == "err_collision_lock_ask"
    await hass.services.async_call(DOMAIN, "dose", {"device_id": pump1, "amount": 1, "lock": "override"}, blocking=True)
    assert (await _get(mock_device, "/api/v1/pumps"))["pumps"][0]["activity"] == "dosing"
    await hass.services.async_call(DOMAIN, "stop", {"device_id": pump1}, blocking=True)
    # a pump number on a pump device is not needed, on the doser it is
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "dose", {"device_id": coordinator.controller_device_id, "amount": 1}, blocking=True)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_update_while_the_last_one_is_still_checked(hass: HomeAssistant, start_mock) -> None:
    """Firmware 0.1.8 and newer"""
    entry = await _setup(hass, start_mock(FIRMWARE="unconfirmed"))
    with pytest.raises(HomeAssistantError) as err:
        await entry.runtime_data.coordinator.async_install_update()
    assert err.value.translation_key == "err_ota_unconfirmed"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_settings_and_container(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    await hass.services.async_call("select", "select_option", {"entity_id": _eid(hass, "select", f"{MAC}_p1_mode"), "option": "manual_only"}, blocking=True)
    await hass.services.async_call("number", "set_value", {"entity_id": _eid(hass, "number", f"{MAC}_p1_daily_limit"), "value": 42.5}, blocking=True)
    await hass.services.async_call("text", "set_value", {"entity_id": _eid(hass, "text", f"{MAC}_p1_name"), "value": "Alk"}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": _eid(hass, "button", f"{MAC}_p2_refill")}, blocking=True)
    pumps = (await _get(mock_device, "/api/v1/pumps"))["pumps"]
    assert pumps[0]["mode"] == "manual_only"
    assert pumps[0]["daily"]["limit_ml"] == pytest.approx(42.5)
    assert pumps[0]["name"] == "Alk"
    assert pumps[1]["container"]["remaining_ml"] == pumps[1]["container"]["capacity_ml"]
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "switch", f"{MAC}_p1_automatic")).state == "off"
    # the pump device follows the new name
    device = dr.async_get(hass).async_get(entry.runtime_data.coordinator.pump_device_ids[1])
    assert device.name == "Alk"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_schedule_and_boost(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    pump5 = coordinator.pump_device_ids[5]
    await hass.services.async_call(
        DOMAIN, "set_schedule",
        {"device_id": pump5, "kind": "spread", "amount": 4.5, "doses": 3, "start": "08:00", "end": "20:00", "days": "daily"},
        blocking=True,
    )
    sched = await _get(mock_device, "/api/v1/pumps/schedule?pump=5")
    assert sched["kind"] == "spread" and sched["count"] == 3 and sched["ml"] == 4.5
    await hass.async_block_till_done()
    state = hass.states.get(_eid(hass, "sensor", f"{MAC}_p5_schedule"))
    assert state.state == "spread" and len(state.attributes["today"]["slots"]) == 3

    # off the grid -> translated validation error
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "set_schedule", {"device_id": pump5, "kind": "times", "times": [{"time": "09:03", "ml": 1}]}, blocking=True
        )
    assert err.value.translation_key == "err_off_grid"

    await hass.services.async_call(DOMAIN, "start_boost", {"device_id": pump5, "amount": 3, "days": 2}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p5_boost_active")).state == "on"
    await hass.services.async_call(DOMAIN, "stop_boost", {"device_id": pump5}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p5_boost_active")).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_prime_with_duration_and_hold(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    pump2 = coordinator.pump_device_ids[2]
    # filling runs at the pump's own speed (firmware 0.1.2 refuses a tier)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "prime", {"device_id": pump2, "duration": 1.0, "speed": "fast"}, blocking=True)
    await hass.services.async_call(DOMAIN, "prime", {"device_id": pump2, "duration": 1.0}, blocking=True)
    assert (await _get(mock_device, "/api/v1/pumps"))["pumps"][1]["activity"] == "priming"

    async def idle():
        return (await _get(mock_device, "/api/v1/pumps"))["pumps"][1]["activity"] == "idle"

    assert await _wait_for(idle, 5)
    # hold: start, keep beating, release -> stops shortly after the last beat
    await hass.services.async_call(DOMAIN, "prime", {"device_id": pump2, "action": "start"}, blocking=True)
    for _ in range(4):
        await asyncio.sleep(0.5)
        await hass.services.async_call(DOMAIN, "prime", {"device_id": pump2, "action": "beat"}, blocking=True)
    assert (await _get(mock_device, "/api/v1/pumps"))["pumps"][1]["activity"] == "priming"
    assert await _wait_for(idle, 5)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_container_empty_pause_and_since_empty(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    pump4 = coordinator.pump_device_ids[3]  # the mock's pump 4 is off
    await hass.services.async_call(DOMAIN, "set_container", {"device_id": pump4, "capacity": 500, "remaining": 0}, blocking=True)
    await hass.services.async_call(DOMAIN, "dose", {"device_id": pump4, "amount": 0.3}, blocking=True)

    async def since_empty():
        await coordinator.async_refresh()
        return (coordinator.pump(3).get("container") or {}).get("since_empty_ml", 0) > 0

    assert await _wait_for(since_empty, 8)
    await hass.async_block_till_done()
    # the new alarm: critical, together with "almost empty"; the range counts as 0 days
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p3_container_empty")).state == "on"
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p3_container_low")).state == "on"
    alarm = hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_alarm"))
    assert alarm.state == "on" and "pump3_container_empty" in alarm.attributes["conditions"]
    assert float(hass.states.get(_eid(hass, "sensor", f"{MAC}_p3_since_empty")).state) > 0
    assert hass.states.get(_eid(hass, "sensor", f"{MAC}_p3_remaining_days")).state in ("0", "unknown")
    # pause at an empty container: every dose is refused until it is refilled
    await hass.services.async_call("select", "select_option", {"entity_id": _eid(hass, "select", f"{MAC}_p3_on_empty"), "option": "pause"}, blocking=True)
    await _wait_for(lambda: _idle(mock_device, 3), 8)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(DOMAIN, "dose", {"device_id": pump4, "amount": 0.3}, blocking=True)
    assert err.value.translation_key == "err_container_empty"
    await hass.services.async_call(DOMAIN, "refill", {"device_id": pump4}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_p3_container_empty")).state == "off"
    assert float(hass.states.get(_eid(hass, "sensor", f"{MAC}_p3_since_empty")).state) == 0
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_drain_and_boost_preview(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    pump2 = coordinator.pump_device_ids[2]
    await hass.services.async_call(DOMAIN, "drain", {"device_id": pump2, "duration": 1.0}, blocking=True)
    assert (await _get(mock_device, "/api/v1/pumps"))["pumps"][1]["activity"] == "draining"
    assert await _wait_for(lambda: _idle(mock_device, 2), 5)
    # the boost preview counts the scheduled doses of the period
    pump5 = coordinator.pump_device_ids[5]
    await hass.services.async_call(
        DOMAIN, "set_schedule",
        {"device_id": pump5, "kind": "spread", "amount": 3, "doses": 3, "start": "08:00", "end": "20:00", "days": "daily"},
        blocking=True,
    )
    preview = await hass.services.async_call(
        DOMAIN, "preview_boost", {"device_id": pump5, "days": 2}, blocking=True, return_response=True
    )
    assert preview["doses"] >= 5 and preview["end"]
    await hass.async_block_till_done()
    plan = hass.states.get(_eid(hass, "sensor", f"{MAC}_p5_schedule")).attributes["plan"]
    assert plan["every_day"] is True and plan["day_doses"] == 3
    assert await hass.config_entries.async_unload(entry.entry_id)


async def _idle(host: str, n: int) -> bool:
    return (await _get(host, "/api/v1/pumps"))["pumps"][n - 1]["activity"] == "idle"


async def test_calibration(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    pump1 = entry.runtime_data.coordinator.pump_device_ids[1]
    await hass.services.async_call(DOMAIN, "calibrate", {"device_id": pump1, "action": "start", "amount": 2}, blocking=True)

    async def pending():
        return (await _get(mock_device, "/api/v1/pumps"))["pumps"][0]["calibration"]["pending"]

    assert await _wait_for(pending, 8)
    await hass.services.async_call(DOMAIN, "calibrate", {"device_id": pump1, "action": "apply", "amount": 2.1}, blocking=True)
    cal = (await _get(mock_device, "/api/v1/pumps"))["pumps"][0]["calibration"]
    assert not cal["pending"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_history_events(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    coordinator = entry.runtime_data.coordinator
    events = []
    hass.bus.async_listen(f"{DOMAIN}_event", lambda e: events.append(e.data))
    await asyncio.sleep(1.1)  # the history cursor is in whole seconds
    await hass.services.async_call(DOMAIN, "dose", {"device_id": coordinator.pump_device_ids[3], "amount": 0.2}, blocking=True)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    doses = [e for e in events if e["kind"] == "dose" and e["pump"] == 3]
    assert doses and doses[0]["pump_device_id"] == coordinator.pump_device_ids[3]
    state = hass.states.get(_eid(hass, "event", f"{MAC}_p3_events"))
    assert state.attributes["event_type"] == "dose"
    # response actions
    daily = await hass.services.async_call(
        DOMAIN, "get_daily_history", {"device_id": coordinator.controller_device_id, "days": 7}, blocking=True, return_response=True
    )
    assert len(daily["days"]) == 7 and daily["pumps"]
    # a period of calendar days, up to 90 days back (firmware 0.1.1)
    daily = await hass.services.async_call(
        DOMAIN, "get_daily_history",
        {"device_id": coordinator.controller_device_id, "from_date": "2026-11-01", "to_date": "2026-11-30"},
        blocking=True, return_response=True,
    )
    assert len(daily["days"]) == 30
    history = await hass.services.async_call(
        DOMAIN, "get_history", {"device_id": coordinator.pump_device_ids[3], "kinds": ["dose"]}, blocking=True, return_response=True
    )
    assert history["events"] and all(e["pump"] == 3 for e in history["events"])
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_wrong_key_starts_reauth(hass: HomeAssistant, mock_device_strict: str) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": mock_device_strict, "api_key": "lgal_wrong"})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_a_key_that_only_reads_stays_signed_in(
    hass: HomeAssistant, mock_device_strict: str, mock_password: str
) -> None:
    async with aiohttp.ClientSession(f"http://{mock_device_strict}", cookie_jar=aiohttp.CookieJar(unsafe=True)) as web:
        async with web.post("/api/v1/auth/login", json={"password": mock_password}) as r:
            assert r.status == 200
        async with web.post("/api/v1/auth/keys", json={"name": "Reads", "access": "read"}) as r:
            key = (await r.json())["key"]
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": mock_device_strict, "api_key": key},
                            options={"control": True}, title="Doser")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data.coordinator
    pump1 = coordinator.pump_device_ids[1]
    assert await _wait_for(lambda: _true(coordinator.ws_connected))
    # over REST and, for holding, over the live connection: the reason, not "the API key was refused"
    for action, data in (("dose", {"amount": 1}), ("prime", {"action": "start"})):
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(DOMAIN, action, {"device_id": pump1, **data}, blocking=True)
        assert err.value.translation_key == "err_key_not_allowed", action
    # the key is valid: nobody is asked for a new one, and the values keep coming
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress()
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_config_flow_user(hass: HomeAssistant, mock_device: str) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": mock_device, "api_key": "lgal_x"})
    assert result["type"] == "create_entry"
    assert result["result"].unique_id == MAC
    assert result["result"].options == {"control": False}, "a new device starts read only"
    await hass.async_block_till_done()
    # the same device again
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": mock_device, "api_key": "lgal_x"})
    assert result["type"] == "abort" and result["reason"] == "already_configured"
    for entry in hass.config_entries.async_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)


async def test_config_flow_bad_key(hass: HomeAssistant, mock_device_strict: str) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": mock_device_strict, "api_key": "lgal_x"})
    assert result["type"] == "form" and result["errors"] == {"api_key": "invalid_auth"}


async def test_config_flow_unreachable(hass: HomeAssistant, socket_enabled) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "127.0.0.1:9", "api_key": "lgal_x"})
    assert result["errors"] == {"base": "cannot_connect"}


def _zeroconf(vendor: str = "LG Aquatic Life", short_id: str = MAC[-4:], addresses: tuple[str, ...] = ("192.0.2.10",)):
    from ipaddress import ip_address

    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

    return ZeroconfServiceInfo(
        ip_address=ip_address(addresses[0]), ip_addresses=[ip_address(a) for a in addresses], port=80,
        hostname=f"lgal-doser-{short_id}.local.", type="_http._tcp.local.",
        name=f"LGAL Doser {short_id}._http._tcp.local.",
        properties={"vendor": vendor, "type": "doser", "id": short_id},
    )


async def test_zeroconf_discovery(hass: HomeAssistant) -> None:
    """A doser announced over mDNS asks for the API key; other vendors and known devices are ignored."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=_zeroconf())
    assert result["type"] == "form" and result["step_id"] == "zeroconf_confirm"
    assert result["description_placeholders"]["host"] == f"lgal-doser-{MAC[-4:]}.local"

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=_zeroconf(vendor="Other"))
    assert result["type"] == "abort" and result["reason"] == "not_lgal"

    # known device added by IP: the new address is taken over, not the old one a router still names
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": "192.0.2.99", "api_key": "lgal_x"})
    entry.add_to_hass(hass)
    asked: list[str] = []

    async def identify(api: LgalApi) -> DeviceIdentity:
        asked.append(api.host)
        if api.host != "192.0.2.10":
            raise LgalConnectionError("no answer")
        return identity_from_info({"device": {"mac": MAC}})

    async def announce(*addresses: str) -> None:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "zeroconf"}, data=_zeroconf(addresses=addresses))
        assert result["type"] == "abort" and result["reason"] == "already_configured"

    with patch.object(LgalApi, "identify", identify), patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await announce("192.0.2.7")
        assert entry.data["host"] == "192.0.2.99", "the device does not answer at the announced address"
        reload.assert_not_called()
        await announce("192.0.2.7", "fe80::1", "192.0.2.10")
        assert entry.data["host"] == "192.0.2.10"
        reload.assert_called_once_with(entry.entry_id)
        assert asked == ["192.0.2.7", "192.0.2.7", "192.0.2.10"]
        await announce("192.0.2.7", "192.0.2.10")
        assert asked[3:] == ["192.0.2.10"], "the known address first"
        await announce("192.0.2.10")
        assert entry.data["host"] == "192.0.2.10" and len(asked) == 4, "nothing new announced"
        reload.assert_called_once()


async def test_read_only_and_switching_to_control(hass: HomeAssistant, mock_device: str) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": mock_device, "api_key": "lgal_test"},
                            options={"control": False}, title="Doser")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    domains = {e.domain for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert not domains & {"number", "select", "switch", "text", "time", "button"}, domains
    # the settings as sensors: same key and value, nothing to change
    limit = hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_daily_limit"))
    assert limit.state not in ("unknown", "unavailable") and limit.attributes.get("unit_of_measurement") == "mL"
    mode = hass.states.get(_eid(hass, "sensor", f"{MAC}_p1_mode"))
    assert mode.state in mode.attributes["options"]
    assert hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_led_night_mode")).state in ("on", "off")
    alarm = hass.states.get(_eid(hass, "binary_sensor", f"{MAC}_alarm"))
    assert alarm.attributes["control"] is False, "the cards show values only"
    firmware = hass.states.get(_eid(hass, "update", f"{MAC}_firmware"))
    assert firmware.attributes["supported_features"] == 0
    pump1 = entry.runtime_data.coordinator.pump_device_ids[1]
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "dose", {"device_id": pump1, "amount": 1}, blocking=True)
    assert err.value.translation_key == "read_only"
    daily = await hass.services.async_call(DOMAIN, "get_daily_history", {"device_id": pump1, "days": 7}, blocking=True, return_response=True)
    assert "days" in daily

    # Configure: allow control; the device is set up again with its controls
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form" and result["data_schema"]({})["control"] is False
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"control": True})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED and entry.runtime_data.coordinator.control
    assert registry.async_get_entity_id("number", DOMAIN, f"{MAC}_p1_daily_limit")
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{MAC}_p1_daily_limit") is None, "the read-only sensor is gone"
    assert hass.states.get(_eid(hass, "update", f"{MAC}_firmware")).attributes["supported_features"] != 0
    assert await hass.config_entries.async_unload(entry.entry_id)
