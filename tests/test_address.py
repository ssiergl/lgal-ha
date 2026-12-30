# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""How the integration finds the device by its .local name, with a router that names old addresses."""

from __future__ import annotations

import socket
from collections.abc import Iterator
from unittest.mock import patch

import pytest
from aiohttp.abc import AbstractResolver, ResolveResult

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.lg_aquatic_life.const import DOMAIN
from custom_components.lg_aquatic_life.ui_proxy import BASE

NAME = "lgal-doser.local"


class Router(AbstractResolver):
    """Knows the IPv4 address of the device, and an IPv6 address the device no longer has."""

    async def resolve(self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET) -> list[ResolveResult]:
        assert host == NAME
        ip, kind = ("127.0.0.1", socket.AF_INET) if family == socket.AF_INET else ("fe80::1", socket.AF_INET6)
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
