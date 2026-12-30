# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The device's own web UI in the Home Assistant sidebar (option "web_ui", off by default).

    POST /api/lg_aquatic_life/ui_session         HA sign-in, admins only -> cookie for the UI path
    ANY  /api/lg_aquatic_life/ui/<entry_id>/...  that cookie             -> http://<device>/...

As the ingress of Home Assistant's apps: an iframe cannot send Home Assistant's token, so a
short-lived cookie that only the UI path gets opens it (HttpOnly, SameSite=Strict). The device's
own sign-in stays: the pages ask for the device's admin password as when opened directly.

The device checks that a changing request comes from its own pages (Origin). Behind this proxy the
browser names Home Assistant's address, so the proxy checks Origin against that address itself and
sends the request without it, as an app would. Only the device's session cookie goes to the device,
its cookie path becomes the UI path of this device, and its redirects stay under it. The pages use
relative addresses (firmware MIN_FIRMWARE or newer), so nothing in them is rewritten.
"""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
from http import HTTPStatus
from typing import Any

import aiohttp
from aiohttp import web
from awesomeversion import AwesomeVersion, AwesomeVersionException
from homeassistant.components import frontend
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from multidict import CIMultiDict

from .const import ADDRESS_FAMILY, CONF_WEB_UI, DOMAIN, FRONTEND_URL, VERSION

_LOGGER = logging.getLogger(__name__)

# firmware whose pages use relative addresses (lgal_core: relative pages and redirects)
MIN_FIRMWARE = "0.1.3-rc.2"

BASE = f"/api/{DOMAIN}/ui"
PANEL = "lgal-devices"  # sidebar address /lgal-devices
COOKIE = "lgal_ui"  # Home Assistant's cookie for the UI path
DEVICE_COOKIE = "lgal_session"  # the device's own session (lgal_core auth.cpp)
SESSION_TTL = 900  # s; the panel renews it while it is open
DATA_SESSIONS = f"{DOMAIN}_ui_sessions"
DATA_PANEL = f"{DOMAIN}_ui_panel"

# not passed on: connection headers, Home Assistant's cookies and token, the browser's origin
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
       "transfer-encoding", "upgrade", "content-length", "host"}
DROP_REQUEST = HOP | {"cookie", "origin", "referer", "authorization"}
DROP_RESPONSE = HOP | {"set-cookie", "location"}
TIMEOUT = aiohttp.ClientTimeout(total=None, connect=10, sock_read=120)  # firmware upload, long downloads


def firmware_supported(version: str | None) -> bool:
    """Does the device's firmware serve its pages with relative addresses?"""
    try:
        return AwesomeVersion(version or "0") >= AwesomeVersion(MIN_FIRMWARE)
    except AwesomeVersionException:
        return False


def enabled_entries(hass: HomeAssistant, *, loaded: bool = False, removed: str | None = None) -> list:
    """The devices with the option on (not disabled; loaded: set up and reachable through the proxy)."""
    entries = [e for e in hass.config_entries.async_entries(DOMAIN)
               if e.options.get(CONF_WEB_UI) and e.disabled_by is None and e.entry_id != removed]
    if loaded:
        entries = [e for e in entries if e.state is ConfigEntryState.LOADED]
    return entries


async def _session_user(hass: HomeAssistant, request: web.Request):
    """The admin behind the UI cookie, or None."""
    tok = request.cookies.get(COOKIE)
    found = hass.data.get(DATA_SESSIONS, {}).get(tok or "")
    if not found or found[1] < time.monotonic():
        return None
    user = await hass.auth.async_get_user(found[0])
    return user if user and user.is_active and user.is_admin else None


def _same_origin(request: web.Request) -> bool:
    """What the device checks (lgal_core http.cpp own_origin), here against Home Assistant's address."""
    if request.method in ("GET", "HEAD"):
        return True
    origin = request.headers.get("Origin")
    return origin is None or origin.lower() == f"{request.scheme}://{request.host}".lower()


class UiSessionView(HomeAssistantView):
    """Opens the UI path for the signed-in admin; lists the devices with the option on."""

    url = f"/api/{DOMAIN}/ui_session"
    name = f"api:{DOMAIN}:ui_session"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        user = request[KEY_HASS_USER]
        if not user.is_admin:
            return web.Response(status=HTTPStatus.FORBIDDEN)
        now = time.monotonic()
        sessions: dict[str, tuple[str, float]] = self.hass.data.setdefault(DATA_SESSIONS, {})
        for k in [k for k, v in sessions.items() if v[1] < now]:
            del sessions[k]
        sessions.pop(request.cookies.get(COOKIE) or "", None)
        tok = secrets.token_urlsafe(32)
        sessions[tok] = (user.id, now + SESSION_TTL)
        devices = [{"entry_id": e.entry_id, "title": e.title} for e in enabled_entries(self.hass, loaded=True)]
        resp = web.json_response({"devices": devices, "renew_s": SESSION_TTL // 3})
        resp.set_cookie(COOKIE, tok, path=f"{BASE}/", max_age=SESSION_TTL, httponly=True,
                        samesite="Strict", secure=request.secure)
        return resp


class UiProxyView(HomeAssistantView):
    """Passes the device's pages, API and WebSocket through."""

    url = BASE + "/{entry_id}/{path:.*}"
    name = f"api:{DOMAIN}:ui"
    requires_auth = False  # the cookie of UiSessionView instead (an iframe has no token)
    cors_allowed = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        # own session without a cookie jar: no device cookie is kept between browsers
        self.session = async_create_clientsession(hass, family=ADDRESS_FAMILY, cookie_jar=aiohttp.DummyCookieJar())

    def _host(self, entry_id: str) -> str | None:
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or entry not in enabled_entries(self.hass, loaded=True):
            return None
        return entry.runtime_data.api.address

    async def _handle(self, request: web.Request, entry_id: str, path: str) -> web.StreamResponse:
        if await _session_user(self.hass, request) is None:
            return web.Response(status=HTTPStatus.UNAUTHORIZED, text="Open the device from the Home Assistant sidebar.")
        if not _same_origin(request):
            return web.Response(status=HTTPStatus.FORBIDDEN)
        host = self._host(entry_id)
        if host is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        prefix = f"{BASE}/{entry_id}/"
        headers = {k: v for k, v in request.headers.items()
                   if k.lower() not in DROP_REQUEST
                   and not k.lower().startswith(("x-forwarded", "x-real-ip", "sec-websocket", "sec-fetch"))}
        if dev := request.cookies.get(DEVICE_COOKIE):
            headers["Cookie"] = f"{DEVICE_COOKIE}={dev}"
        url = f"http://{host}/{path}" + (f"?{request.query_string}" if request.query_string else "")
        try:
            if request.headers.get("Upgrade", "").lower() == "websocket":
                return await self._websocket(request, url, headers)
            return await self._http(request, url, headers, prefix)
        except (aiohttp.ClientError, TimeoutError) as err:  # device off or restarting (firmware update)
            _LOGGER.debug("Web UI %s %s: %s", request.method, url, err)
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=f"The device does not answer ({type(err).__name__}).")

    async def _http(self, request: web.Request, url: str, headers: dict[str, str], prefix: str) -> web.StreamResponse:
        data = None
        if request.body_exists:
            # the device's web server takes no chunked bodies: the body goes on with its length
            if request.content_length is None:
                return web.Response(status=HTTPStatus.LENGTH_REQUIRED)
            headers["Content-Length"] = str(request.content_length)
            data = request.content  # streamed (firmware upload)
        async with self.session.request(request.method, url, headers=headers, data=data,
                                        allow_redirects=False, auto_decompress=False, timeout=TIMEOUT) as r:
            out: CIMultiDict[str] = CIMultiDict(
                (k, v) for k, v in r.headers.items() if k.lower() not in DROP_RESPONSE)
            if loc := r.headers.get("Location"):
                # the firmware redirects relatively; an address from the root stays under the UI path
                out["Location"] = prefix + loc[1:] if loc.startswith("/") and not loc.startswith("//") else loc
            for c in r.headers.getall("Set-Cookie", []):
                out.add("Set-Cookie", _cookie(c, prefix, request.secure))
            out["X-Frame-Options"] = "SAMEORIGIN"  # only Home Assistant's own pages may show it
            out.setdefault("Referrer-Policy", "same-origin")
            resp = web.StreamResponse(status=r.status, reason=r.reason, headers=out)
            if r.content_length is not None:
                resp.content_length = r.content_length
            await resp.prepare(request)
            async for chunk in r.content.iter_chunked(64 * 1024):
                await resp.write(chunk)
            await resp.write_eof()
            return resp

    async def _websocket(self, request: web.Request, url: str, headers: dict[str, str]) -> web.StreamResponse:
        keep = ("cookie", "user-agent", "accept-language")
        async with self.session.ws_connect(url.replace("http://", "ws://", 1),
                                           headers={k: v for k, v in headers.items() if k.lower() in keep}) as device:
            browser = web.WebSocketResponse()
            await browser.prepare(request)

            async def pipe(src: Any, dst: Any) -> None:
                async for msg in src:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await dst.send_str(msg.data)
                    elif msg.type == aiohttp.WSMsgType.BINARY:
                        await dst.send_bytes(msg.data)
                    else:
                        break

            tasks = [asyncio.create_task(pipe(browser, device)), asyncio.create_task(pipe(device, browser))]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for t in tasks:
                    t.cancel()
                await browser.close()
            return browser

    get = post = put = delete = patch = _handle


def _cookie(c: str, prefix: str, secure: bool) -> str:
    """The device's cookie only for its UI path (each device its own session)."""
    c, n = re.subn(r"(?i)(^|;\s*)path=[^;]*", rf"\1Path={prefix}", c)
    if not n:
        c += f"; Path={prefix}"
    if secure and "secure" not in c.lower():
        c += "; Secure"
    return c


async def async_setup_ui(hass: HomeAssistant) -> None:
    """The views (they answer only for devices with the option on); the panel follows the option."""
    hass.http.register_view(UiSessionView(hass))
    hass.http.register_view(UiProxyView(hass))


@callback
def async_update_panel(hass: HomeAssistant, removed: str | None = None) -> None:
    """The sidebar entry while at least one device has the option on (admins only)."""
    want = bool(enabled_entries(hass, removed=removed))
    if want == bool(hass.data.get(DATA_PANEL)):
        return
    if want:
        frontend.async_register_built_in_panel(
            hass, component_name="custom", sidebar_title="LG Aquatic Life", sidebar_icon="mdi:fishbowl-outline",
            frontend_url_path=PANEL, require_admin=True,
            config={"_panel_custom": {"name": "lgal-devices-panel",
                                      "module_url": f"{FRONTEND_URL}/lgal-devices-panel.js?v={VERSION}",
                                      "embed_iframe": False, "trust_external": False}},
        )
    else:
        frontend.async_remove_panel(hass, PANEL, warn_if_unknown=False)
        hass.data.pop(DATA_SESSIONS, None)
    hass.data[DATA_PANEL] = want
