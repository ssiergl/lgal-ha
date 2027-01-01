# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the integration finds the device by its .local name, with a router that names old addresses, and when
the name changes."""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Iterator
from unittest.mock import Mock, patch

import aiohttp
import pytest
from aiohttp.abc import AbstractResolver, ResolveResult
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.lg_aquatic_life.api import DeviceIdentity, LgalApi, LgalConnectionError, identity_from_info
from custom_components.lg_aquatic_life.const import ADDRESS_FAMILY, DOMAIN
from custom_components.lg_aquatic_life.ui_proxy import BASE

from conftest import MAC, announced

NAME = "lgal-doser.local"
OTHER = "aabbccdd0001"  # the MAC of another device


class Router(AbstractResolver):
    """Knows the IPv4 address of the device, and an IPv6 address the device no longer has."""

    def __init__(self) -> None:
        self.questions = 0
        self.answers = True
        self.ports = {NAME: 0}  # of the names it knows; 0: the one that is asked for

    async def resolve(self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET) -> list[ResolveResult]:
        self.questions += 1
        if not self.answers or host not in self.ports:
            raise OSError(None, "no answer")
        ip, kind = ("127.0.0.1", socket.AF_INET) if family == socket.AF_INET else ("fe80::1", socket.AF_INET6)
        port = self.ports[host] or port
        return [ResolveResult(hostname=host, host=ip, port=port, family=kind, proto=0, flags=socket.AI_NUMERICHOST)]

    async def close(self) -> None:
        """Nothing to close."""

    real_close = close


@pytest.fixture
def router() -> Iterator[Router]:
    router = Router()
    with patch("homeassistant.helpers.aiohttp_client._async_make_resolver", return_value=router):
        yield router


async def _add(hass: HomeAssistant, host: str) -> ConfigEntry:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": host, "api_key": "lgal_test"})
    assert flow["type"] == "create_entry", flow.get("errors")
    await hass.async_block_till_done()
    entry = flow["result"]
    assert entry.state is ConfigEntryState.LOADED
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"control": True, "web_ui": True})
    assert result["type"] == "create_entry", result.get("errors")
    await hass.async_block_till_done()
    return entry


async def test_only_the_ipv4_address_is_used(hass: HomeAssistant, mock_device: str, router: Router, hass_client) -> None:
    entry = await _add(hass, mock_device.replace("127.0.0.1", NAME))
    client = await hass_client()
    await client.post(f"/api/{DOMAIN}/ui_session")
    assert (await client.get(f"{BASE}/{entry.entry_id}/")).status == 200


async def test_no_name_lookup_while_the_live_connection_is_open(
    hass: HomeAssistant, mock_device: str, router: Router, hass_client
) -> None:
    host = mock_device.replace("127.0.0.1", NAME)
    entry = await _add(hass, host)
    coordinator = entry.runtime_data.coordinator
    async with asyncio.timeout(8):
        while not coordinator.ws_connected:
            await asyncio.sleep(0.05)
    assert coordinator.api.address == mock_device and coordinator.api.host == host

    async_get_clientsession(hass, family=ADDRESS_FAMILY).connector.clear_dns_cache()
    router.answers, router.questions = False, 0
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    client = await hass_client()
    await client.post(f"/api/{DOMAIN}/ui_session")
    assert (await client.get(f"{BASE}/{entry.entry_id}/")).status == 200
    assert router.questions == 0

    # without the live connection the name counts again: the address may have changed
    await coordinator.api._live.close()
    assert coordinator.api.address == host
    await coordinator.async_refresh()
    assert not coordinator.last_update_success and router.questions
    router.answers = True
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert (await client.get(f"{BASE}/{entry.entry_id}/")).status == 200


async def test_the_name_counts_when_the_device_left_the_address(mock_device: str) -> None:
    """From Wi-Fi to the cable: the live connection still looks open, but nobody answers there any more."""
    async with aiohttp.ClientSession() as session:
        api = LgalApi(session, mock_device, "lgal_test")
        api._live = Mock(closed=False, get_extra_info=lambda name: ("127.0.0.1", 9))
        assert api.address == "127.0.0.1:9"
        answers = await asyncio.gather(api.identify(), api.identify())
        assert [a.mac for a in answers] == [MAC] * 2 and api.address == mock_device


async def _announce(hass: HomeAssistant, *args, **kwargs) -> dict:
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "zeroconf"}, data=announced(*args, **kwargs))
    await hass.async_block_till_done()
    return flow


async def test_a_device_with_a_new_name_is_found_again(hass: HomeAssistant, mock_device: str, router: Router) -> None:
    """Its network name follows from the name it gets in its web interface."""
    port = int(mock_device.rsplit(":", 1)[1])
    router.ports = {NAME: port}
    flow = await _announce(hass, NAME)
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {"api_key": "lgal_test"})
    assert flow["type"] == "create_entry", flow.get("errors")
    await hass.async_block_till_done()
    entry = flow["result"]
    assert entry.data["host"] == NAME and entry.state is ConfigEntryState.LOADED

    async with aiohttp.ClientSession() as session:
        answer = await session.put(f"http://{mock_device}/api/v1/system/device", json={"name": "Reef tank"})
        new = f"{(await answer.json())['hostname']}.local"
    router.ports = {new: port}
    async_get_clientsession(hass, family=ADDRESS_FAMILY).connector.clear_dns_cache()
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY, "nobody answers to the old name any more"

    flow = await _announce(hass, new)
    assert flow["type"] == "abort" and flow["reason"] == "already_configured"
    assert entry.data["host"] == new == "reef-tank.local"
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(("known", "answers", "then"), [
    ("lgal-doser-e4f5.local", MAC, "reef-tank.local"),
    ("http://LGAL-Doser-e4f5.local/", MAC, "reef-tank.local"),  # copied from a browser
    ("http://192.0.2.99/", MAC, "192.0.2.10"),
    ("lgal-doser-e4f5.local", OTHER, "lgal-doser-e4f5.local"),
    ("lgal-doser-e4f5.local", None, "lgal-doser-e4f5.local"),
])
async def test_a_new_address_has_to_lead_to_the_device(hass: HomeAssistant, known: str, answers: str | None, then: str) -> None:
    async def identify(api: LgalApi) -> DeviceIdentity:
        assert api.host in ("reef-tank.local", "192.0.2.10")
        if answers is None:
            raise LgalConnectionError("no answer")
        return identity_from_info({"device": {"mac": answers}})

    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": known, "api_key": "lgal_x"})
    entry.add_to_hass(hass)
    with patch.object(LgalApi, "identify", identify), patch.object(hass.config_entries, "async_schedule_reload") as reload:
        for _ in range(2):  # the second time nothing is new
            assert (await _announce(hass, "reef-tank.local"))["reason"] == "already_configured"
    assert entry.data == {"host": then, "api_key": "lgal_x"}
    assert reload.call_count == (then != known)


@pytest.mark.parametrize("known", ["reef-tank.local", "Reef-Tank.local", "doser.example.org"])
async def test_an_address_that_still_counts_stays(hass: HomeAssistant, known: str) -> None:
    """The announced name itself, and a name somebody gave the device on the router."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": known, "api_key": "lgal_x"})
    entry.add_to_hass(hass)
    with patch.object(LgalApi, "identify") as identify:
        assert (await _announce(hass, "reef-tank.local"))["reason"] == "already_configured"
    identify.assert_not_called()
    assert entry.data["host"] == known


async def test_two_devices_that_swapped_their_names(hass: HomeAssistant) -> None:
    there = {"left.local": OTHER, "right.local": MAC}  # now

    async def identify(api: LgalApi) -> DeviceIdentity:
        return identity_from_info({"device": {"mac": there[api.host]}})

    entries = [MockConfigEntry(domain=DOMAIN, unique_id=mac, data={"host": name, "api_key": "lgal_x"})
               for name, mac in (("left.local", MAC), ("right.local", OTHER))]
    for entry in entries:
        entry.add_to_hass(hass)
    with patch.object(LgalApi, "identify", identify), patch.object(hass.config_entries, "async_schedule_reload"):
        for name, mac in there.items():
            assert (await _announce(hass, name, short_id=mac[-4:]))["reason"] == "already_configured"
    assert [entry.data["host"] for entry in entries] == ["right.local", "left.local"]
