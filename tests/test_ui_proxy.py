# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The device's own web UI in the sidebar (ui_proxy.py) against the firmware's device mock."""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.lg_aquatic_life.const import DOMAIN
from custom_components.lg_aquatic_life.models import DEVICE_TYPES
from custom_components.lg_aquatic_life.ui_proxy import BASE, PANEL, _cookie, firmware_supported

from conftest import MAC


async def _setup(hass: HomeAssistant, host: str, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"host": host, "api_key": "lgal_test"},
                            options=options or {"control": True}, title="Doser")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


async def _set_web_ui(hass: HomeAssistant, entry: MockConfigEntry, on: bool) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"control": True, "web_ui": on})
    await hass.async_block_till_done()
    return result


def test_firmware_versions() -> None:
    oldest = DEVICE_TYPES["lgal_doser"].web_ui_firmware
    assert all(firmware_supported(v, oldest) for v in ("0.1.3-rc.2", "0.1.3", "0.5.0-dev"))
    assert not any(firmware_supported(v, oldest) for v in ("0.1.3-rc.1", "0.1.2", None))
    assert firmware_supported("0.1.0-rc.1", DEVICE_TYPES["lgal_meter"].web_ui_firmware), "a meter always had such pages"


def test_device_cookie_only_for_its_path() -> None:
    p = f"{BASE}/abc/"
    assert _cookie("lgal_session=x; Path=/; HttpOnly; SameSite=Lax", p, False) == f"lgal_session=x; Path={p}; HttpOnly; SameSite=Lax"
    assert _cookie("lgal_session=; Path=/; Max-Age=0", p, True) == f"lgal_session=; Path={p}; Max-Age=0; Secure"
    assert _cookie("lgal_session=x", p, False) == f"lgal_session=x; Path={p}"


async def test_off_by_default(hass: HomeAssistant, mock_device: str, hass_client) -> None:
    entry = await _setup(hass, mock_device)
    assert PANEL not in hass.data.get(DATA_PANELS, {}), "no sidebar entry without the option"
    client = await hass_client()
    r = await client.post(f"/api/{DOMAIN}/ui_session")
    assert r.status == 200 and (await r.json())["devices"] == []
    r = await client.get(f"{BASE}/{entry.entry_id}/")
    assert r.status == 404, "the proxy answers only for devices with the option on"


async def test_web_ui_through_home_assistant(hass: HomeAssistant, mock_device: str, hass_client, hass_client_no_auth) -> None:
    entry = await _setup(hass, mock_device)
    result = await _set_web_ui(hass, entry, True)
    assert result["type"] == "create_entry" and entry.options["web_ui"] is True
    assert entry.state is ConfigEntryState.LOADED
    panel = hass.data[DATA_PANELS][PANEL]
    assert panel.require_admin and panel.sidebar_title == "LG Aquatic Life"

    # without Home Assistant's cookie: nothing
    anon = await hass_client_no_auth()
    assert (await anon.get(f"{BASE}/{entry.entry_id}/")).status == 401
    assert (await anon.post(f"/api/{DOMAIN}/ui_session")).status == 401

    client = await hass_client()
    r = await client.post(f"/api/{DOMAIN}/ui_session")
    assert (await r.json())["devices"] == [{"entry_id": entry.entry_id, "title": "Doser"}]
    cookie = r.cookies["lgal_ui"]
    assert cookie["path"] == f"{BASE}/" and cookie["httponly"] and cookie["samesite"] == "Strict"

    ui = f"{BASE}/{entry.entry_id}/"
    r = await client.get(ui)
    assert r.status == 200 and "ui/app.js" in await r.text()
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    pumps = await (await client.get(ui + "api/v1/pumps")).json()
    assert len(pumps["pumps"]) == 5
    # changes: only from Home Assistant's own pages (the device's Origin check, done by the proxy)
    r = await client.post(ui + "api/v1/system/language?lang=de", headers={"Origin": "http://evil.example"})
    assert r.status == 403
    r = await client.post(ui + "api/v1/system/language?lang=de", headers={"Origin": str(client.make_url("/")).rstrip("/")})
    assert r.status == 200
    # an upload goes through with its length (the device takes no chunked bodies)
    r = await client.post(ui + "api/v1/ota/firmware", data=b"\x00" * 100_000)
    assert r.status == 400 and (await r.json())["error"]["code"] == "not_esp_image"
    # the live connection
    async with client.ws_connect(ui + "api/v1/ws") as ws:
        msg = await ws.receive_json(timeout=5)
        assert msg["type"] == "status"
    # an unknown device
    assert (await client.get(f"{BASE}/nope/")).status == 404


async def test_web_ui_needs_new_firmware(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device)
    newer = replace(DEVICE_TYPES["lgal_doser"], web_ui_firmware="99.0.0")
    with patch.dict(DEVICE_TYPES, {"lgal_doser": newer}):
        result = await _set_web_ui(hass, entry, True)
    assert result["type"] == "form" and result["errors"] == {"web_ui": "firmware_too_old"}
    assert result["description_placeholders"]["min"] == "99.0.0"
    assert not entry.options.get("web_ui")


async def test_panel_follows_the_option(hass: HomeAssistant, mock_device: str) -> None:
    entry = await _setup(hass, mock_device, {"control": True, "web_ui": True})
    assert PANEL in hass.data[DATA_PANELS]
    await _set_web_ui(hass, entry, False)
    assert PANEL not in hass.data[DATA_PANELS]
    await _set_web_ui(hass, entry, True)
    assert PANEL in hass.data[DATA_PANELS]
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert PANEL not in hass.data[DATA_PANELS], "gone with the last device"


async def test_only_admins(hass: HomeAssistant, mock_device: str, hass_client, hass_read_only_access_token) -> None:
    await _setup(hass, mock_device, {"control": True, "web_ui": True})
    client = await hass_client(hass_read_only_access_token)
    assert (await client.post(f"/api/{DOMAIN}/ui_session")).status == 403
