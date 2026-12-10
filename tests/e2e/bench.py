# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The local test bench of tools/dev_ha.py as the browser tests use it: address, test user, REST and websocket."""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

import pytest

HA = os.environ.get("LGAL_E2E_URL", "http://127.0.0.1:8123").rstrip("/")
USER = os.environ.get("LGAL_E2E_USER", "dev")
PASSWORD = os.environ.get("LGAL_E2E_PASSWORD", "dev-password")  # test account of the local bench only
CLIENT_ID = f"{HA}/"
STRATEGY_DASHBOARD = os.environ.get("LGAL_E2E_DASHBOARD", "lgal-dev")  # dev_ha.py: strategy custom:lgal-doser
TEST_DASHBOARD = "lgal-e2e"
VIEW = "t"
DOMAIN = "lg_aquatic_life"


# -- Home Assistant ------------------------------------------------------------------------------


def _allow_sockets() -> None:
    """pytest-homeassistant-custom-component blocks sockets before every test: these talk to the bench."""
    try:
        import pytest_socket  # noqa: PLC0415
    except ImportError:
        return
    pytest_socket.enable_socket()


def _request(method: str, path: str, data: Any = None, token: str | None = None, form: bool = False) -> Any:
    _allow_sockets()
    body = None
    headers = {}
    if data is not None:
        body = urllib.parse.urlencode(data).encode() if form else json.dumps(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{HA}{path}", data=body, method=method, headers=headers)  # noqa: S310
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - local test bench
        raw = resp.read()
    return json.loads(raw) if raw else None


def login() -> dict[str, Any]:
    flow = _request("POST", "/auth/login_flow", {"client_id": CLIENT_ID, "handler": ["homeassistant", None], "redirect_uri": CLIENT_ID})
    step = _request("POST", f"/auth/login_flow/{flow['flow_id']}", {"client_id": CLIENT_ID, "username": USER, "password": PASSWORD})
    if step.get("type") != "create_entry":
        pytest.fail(f"cannot sign in to {HA} as {USER!r}: {step.get('errors')}")
    return _request("POST", "/auth/token", {"grant_type": "authorization_code", "code": step["result"], "client_id": CLIENT_ID}, form=True)


class HomeAssistant:
    """The bench's Home Assistant: REST with the test user's token, websocket through a signed-in page."""

    def __init__(self, tokens: dict[str, Any], page) -> None:
        self.token = tokens["access_token"]
        self.page = page

    def rest(self, method: str, path: str, data: Any = None) -> Any:
        return _request(method, path, data, self.token)

    def ws(self, msg: dict[str, Any]) -> Any:
        return self.page.evaluate("(m) => document.querySelector('home-assistant').hass.callWS(m)", msg)

    # the doser

    def entry_id(self) -> str:
        entries = self.rest("GET", f"/api/config/config_entries/entry?domain={DOMAIN}")
        loaded = [e for e in entries if e["state"] == "loaded"]
        if not loaded:
            pytest.fail(f"no loaded {DOMAIN} entry in {HA}")
        return loaded[0]["entry_id"]

    def _doser_states(self) -> tuple[dict | None, list[dict]]:
        """The doser's alarm entity (attribute "control") and the pumps' activity entities."""
        alarm, pumps = None, []
        for s in self.rest("GET", "/api/states"):
            a = s["attributes"]
            if "doser" in a and "control" in a:
                alarm = s
            elif "doser" in a and "pump" in a:
                pumps.append(s)
        return alarm, pumps

    def control(self) -> bool:
        alarm, _ = self._doser_states()
        return bool(alarm and alarm["attributes"]["control"])

    def set_control(self, control: bool, timeout: float = 90) -> None:
        """The option "control" (off: read only); waits until the doser is set up again."""
        if self.control() == control:
            return
        flow = self.rest("POST", "/api/config/config_entries/options/flow", {"handler": self.entry_id()})
        result = self.rest("POST", f"/api/config/config_entries/options/flow/{flow['flow_id']}", {"control": control})
        assert result["type"] == "create_entry", result
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            alarm, pumps = self._doser_states()
            if (alarm and alarm["attributes"]["control"] is control and pumps
                    and all(p["state"] not in ("unavailable", "unknown") for p in pumps)):
                return
            time.sleep(0.5)
        pytest.fail(f"the doser did not come back with control={control}")

    def set_web_ui(self, on: bool, timeout: float = 90) -> None:
        """The option "web_ui" (the device's own pages in the sidebar); waits until the doser is set up again."""
        flow = self.rest("POST", "/api/config/config_entries/options/flow", {"handler": self.entry_id()})
        result = self.rest("POST", f"/api/config/config_entries/options/flow/{flow['flow_id']}",
                           {"control": self.control(), "web_ui": on})
        assert result["type"] == "create_entry", result
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            alarm, pumps = self._doser_states()
            if alarm and pumps and all(p["state"] not in ("unavailable", "unknown") for p in pumps):
                return
            time.sleep(0.5)
        pytest.fail(f"the doser did not come back with web_ui={on}")

    # the test dashboard

    def show(self, page, cards: list[dict[str, Any]], *, edit: bool = False) -> None:
        """Put the cards on the test dashboard (one section across the view) and open it."""
        config = {"views": [{"title": "e2e", "path": VIEW, "type": "sections", "max_columns": 2,
                             "sections": [{"type": "grid", "column_span": 2, "cards": cards}]}]}
        self.ws({"type": "lovelace/config/save", "url_path": TEST_DASHBOARD, "config": config})
        page.goto(f"/{TEST_DASHBOARD}/{VIEW}{'?edit=1' if edit else ''}")
        first = cards[0]["type"].removeprefix("custom:")
        page.locator(f"{first} ha-card").first.wait_for()

    def saved_cards(self) -> list[dict[str, Any]]:
        config = self.ws({"type": "lovelace/config", "url_path": TEST_DASHBOARD, "force": True})
        return config["views"][0]["sections"][0]["cards"]
