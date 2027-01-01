# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Config flow: add a device by address and API key, or found by mDNS."""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import DeviceIdentity, LgalApi, LgalAuthError, LgalConnectionError, LgalError, LgalSetupRequired
from .const import ADDRESS_FAMILY, CONF_API_KEY, CONF_CONTROL, CONF_WEB_UI, DOMAIN, VENDOR
from .models import device_type
from . import ui_proxy

_LOGGER = logging.getLogger(__name__)


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


class LgalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add and reconfigure LG Aquatic Life devices."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._name: str | None = None

    async def _probe(self, host: str, api_key: str, errors: dict[str, str]) -> DeviceIdentity | None:
        api = LgalApi(async_get_clientsession(self.hass, family=ADDRESS_FAMILY), host, api_key)
        try:
            identity = await api.identify()
        except LgalAuthError:
            errors[CONF_API_KEY] = "invalid_auth"
        except LgalSetupRequired:
            errors["base"] = "setup_required"
        except LgalConnectionError:
            errors["base"] = "cannot_connect"
        except LgalError:
            errors["base"] = "not_lgal"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unexpected error while probing %s", host)
            errors["base"] = "unknown"
        else:
            if (identity.raw.get("device") or {}).get("vendor") not in (None, VENDOR):
                errors["base"] = "not_lgal"
            elif device_type(identity.project) is None:
                errors["base"] = "unsupported_device"
            elif not identity.setup_completed:
                errors["base"] = "setup_required"
            else:
                return identity
        return None

    def _create(self, identity: DeviceIdentity, host: str, user_input: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(
            title=identity.title,
            data={CONF_HOST: host, CONF_API_KEY: user_input[CONF_API_KEY].strip()},
            options={CONF_CONTROL: bool(user_input.get(CONF_CONTROL))},
            description=device_type(identity.project).created,
            description_placeholders={"name": identity.title},
        )

    def _schema(self, defaults: Mapping[str, Any], with_host: bool = True, with_control: bool = False) -> vol.Schema:
        fields: dict[Any, Any] = {}
        if with_host:
            fields[vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, ""))] = str
        fields[vol.Required(CONF_API_KEY)] = str
        if with_control:  # read only unless chosen
            fields[vol.Required(CONF_CONTROL, default=bool(defaults.get(CONF_CONTROL, False)))] = bool
        return vol.Schema(fields)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> LgalOptionsFlow:
        return LgalOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if identity := await self._probe(host, user_input[CONF_API_KEY], errors):
                await self.async_set_unique_id(identity.mac)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_API_KEY: user_input[CONF_API_KEY].strip()})
                return self._create(identity, host, user_input)
        return self.async_show_form(
            step_id="user", data_schema=self._schema(user_input or {}, with_control=True), errors=errors
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        props = discovery_info.properties
        if str(props.get("vendor", "")).lower() != VENDOR.lower():
            return self.async_abort(reason="not_lgal")
        host = discovery_info.host
        short_id = str(props.get("id") or "").lower()
        hostname = discovery_info.hostname.rstrip(".").removesuffix(".local")
        # The MAC is the unique id; mDNS only has its last four hex digits. They are enough to recognise a
        # known device. Its address counts only without them: another device may have it by now.
        for entry in self._async_current_entries(include_ignore=False):
            if short_id and entry.unique_id:
                same = entry.unique_id.endswith(short_id)
            else:
                same = entry.data.get(CONF_HOST) in (host, hostname, f"{hostname}.local")
            if same:
                if new := await self._current_address(entry, discovery_info):
                    if self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOST: new}):
                        self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="already_configured")
        self._host = f"{hostname}.local" if hostname else host
        self._name = discovery_info.name.split(".")[0] or hostname
        await self.async_set_unique_id(f"mdns_{short_id or hostname}")
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_zeroconf_confirm()

    async def _current_address(self, entry: ConfigEntry, info: ZeroconfServiceInfo) -> str | None:
        """The announced address where the device of this entry answers, None if nothing new is announced.

        A device added by IP address may get another one (DHCP), one added by its .local name another name:
        it follows from the name given in the web interface and from the kind of a meter. Any other name is
        not the device's own and stays. A router may also name an address the device had earlier, so none is
        taken over unchecked.
        """

        def api(host: str) -> LgalApi:
            return LgalApi(async_get_clientsession(self.hass, family=ADDRESS_FAMILY), host, entry.data[CONF_API_KEY])

        known = api(entry.data[CONF_HOST]).host.lower()  # without the http:// of an address from the browser
        if _is_ip(known):
            addresses = [str(ip) for ip in info.ip_addresses if ip.version == 4]
        elif known.endswith(".local"):
            addresses = [info.hostname.rstrip(".").lower()]
        else:
            return None
        if addresses == [known]:
            return None
        for host in sorted(addresses, key=lambda address: address != known):  # the known one first
            try:
                if (await api(host).identify()).mac == entry.unique_id:
                    return host
            except LgalError as err:
                _LOGGER.debug("%s does not answer at the announced address %s: %s", entry.title, host, err)
        return None

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        assert self._host is not None
        if user_input is not None:
            if identity := await self._probe(self._host, user_input[CONF_API_KEY], errors):
                await self.async_set_unique_id(identity.mac, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
                return self._create(identity, self._host, user_input)
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=self._schema(user_input or {}, with_host=False, with_control=True),
            errors=errors,
            description_placeholders={"name": self._name or self._host, "host": self._host, "url": f"http://{self._host}/"},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if identity := await self._probe(entry.data[CONF_HOST], user_input[CONF_API_KEY], errors):
                await self.async_set_unique_id(identity.mac)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY].strip()})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self._schema({}, with_host=False),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST], "url": f"http://{entry.data[CONF_HOST]}/"},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if identity := await self._probe(host, user_input[CONF_API_KEY], errors):
                await self.async_set_unique_id(identity.mac)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host, CONF_API_KEY: user_input[CONF_API_KEY].strip()}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._schema(user_input or {CONF_HOST: entry.data[CONF_HOST]}),
            errors=errors,
        )


class LgalOptionsFlow(OptionsFlowWithReload):
    """Read only or control (the device is set up again with the other entities); the device's own
    web UI in the sidebar (ui_proxy.py, needs firmware with relative addresses)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"min": "?", "version": "?"}  # of the error firmware_too_old
        if user_input is not None:
            web_ui = bool(user_input.get(CONF_WEB_UI))
            if web_ui and not self.config_entry.options.get(CONF_WEB_UI):
                # the firmware the device runs now (an update since the setup counts)
                entry = self.config_entry
                api = LgalApi(async_get_clientsession(self.hass, family=ADDRESS_FAMILY), entry.data[CONF_HOST], entry.data[CONF_API_KEY])
                try:
                    identity = await api.identify()
                except LgalError:
                    errors["base"] = "cannot_connect"
                else:
                    dtype = device_type(identity.project)
                    oldest = dtype.web_ui_firmware if dtype else "0"
                    if not ui_proxy.firmware_supported(identity.firmware, oldest):
                        errors[CONF_WEB_UI] = "firmware_too_old"
                        placeholders = {"min": oldest, "version": identity.firmware or "?"}
            if not errors:
                return self.async_create_entry(
                    data={**self.config_entry.options, CONF_CONTROL: bool(user_input[CONF_CONTROL]), CONF_WEB_UI: web_ui}
                )
        current = user_input or {}
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CONTROL, default=current.get(CONF_CONTROL, control_allowed(self.config_entry))): bool,
                    vol.Required(CONF_WEB_UI, default=bool(self.config_entry.options.get(CONF_WEB_UI, False))): bool,
                }
            ),
            errors=errors,
            description_placeholders=placeholders,
        )


def control_allowed(entry: ConfigEntry) -> bool:
    """May Home Assistant control the device? Entries from before the option keep control."""
    return bool(entry.options.get(CONF_CONTROL, True))
