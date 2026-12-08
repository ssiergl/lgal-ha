# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Browser tests of the cards against the local test bench of ``tools/dev_ha.py``.

They need pytest-playwright (with a browser: ``playwright install chromium``) and the running bench
(Home Assistant at LGAL_E2E_URL, default http://127.0.0.1:8123, user "dev"). Without either they are
skipped, so the normal ``pytest`` run is unaffected.

The tests build their cards on a dashboard of their own ("lgal-e2e", removed again at the end) and
use the dashboard "lgal-dev" that dev_ha.py creates for the dashboard template.
"""

from __future__ import annotations

import importlib.util
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from .bench import CLIENT_ID, HA, STRATEGY_DASHBOARD, TEST_DASHBOARD, HomeAssistant, login

E2E = Path(__file__).parent


def _unavailable() -> str | None:
    if importlib.util.find_spec("pytest_playwright") is None:
        return "pytest-playwright is not installed"
    try:
        urllib.request.urlopen(f"{HA}/manifest.json", timeout=2)  # noqa: S310 - local test bench
    except (OSError, urllib.error.URLError):
        return f"no Home Assistant at {HA} (start tools/dev_ha.py)"
    return None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    ours = [item for item in items if E2E in item.path.parents]
    if not ours:
        return
    # last: Playwright's event loop runs from the first of them to the end of the session, the asyncio
    # tests of pytest-homeassistant-custom-component could not start theirs after it
    items[:] = [item for item in items if item not in ours] + ours
    reason = _unavailable()
    if reason and os.environ.get("LGAL_CI"):
        # in CI a missing bench or Playwright is an error, not a reason to skip
        raise pytest.UsageError(f"browser tests required: {reason}")
    for item in ours:
        item.add_marker(pytest.mark.e2e)
        if reason:
            item.add_marker(pytest.mark.skip(reason=reason))


# -- the fixtures of tests/conftest.py and pytest-homeassistant-custom-component are not for these
# tests: no Home Assistant in the test process, no asyncio (Playwright's sync API runs its own loop)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations():
    yield


@pytest.fixture(autouse=True)
def verify_cleanup():
    yield


@pytest.fixture(autouse=True)
def configure_event_loop():
    yield


@pytest.fixture(autouse=True)
def enable_event_loop_debug():
    yield


@pytest.fixture(scope="session")
def ha_tokens() -> dict[str, Any]:
    tokens = login()
    # what the frontend keeps after signing in (localStorage "hassTokens")
    return {**tokens, "hassUrl": HA, "clientId": CLIENT_ID, "expires": int(time.time() * 1000) + tokens["expires_in"] * 1000}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict, ha_tokens: dict) -> dict:
    """Every page signed in as the test user, 1400 x 1000 unless a test sets another size."""
    return {
        **browser_context_args,
        "base_url": HA,
        "viewport": {"width": 1400, "height": 1000},
        "storage_state": {"cookies": [], "origins": [
            {"origin": HA, "localStorage": [{"name": "hassTokens", "value": json.dumps(ha_tokens)}]},
        ]},
    }


@pytest.fixture(scope="session")
def ha(browser, browser_context_args: dict, ha_tokens: dict):
    """Home Assistant with control of the doser and the empty test dashboard; restored at the end."""
    context = browser.new_context(**browser_context_args)
    page = context.new_page()
    page.goto("/profile/general")
    page.wait_for_function("() => document.querySelector('home-assistant')?.hass?.connection")
    hass = HomeAssistant(ha_tokens, page)
    control_before = hass.control()
    hass.set_control(True)
    dashboards = hass.ws({"type": "lovelace/dashboards/list"})
    if not any(d["url_path"] == TEST_DASHBOARD for d in dashboards):
        hass.ws({"type": "lovelace/dashboards/create", "url_path": TEST_DASHBOARD, "title": "LGAL e2e",
                 "require_admin": False, "show_in_sidebar": False, "mode": "storage"})
    # warm-up: the first dashboard with the cards loads the frontend and the card module, which can take
    # longer than a test's 5 s on a cold or slow machine (CI container)
    page.goto(f"/{STRATEGY_DASHBOARD}/doser")
    page.locator("lgal-doser-card .grid").first.wait_for(timeout=60_000)
    yield hass
    for d in hass.ws({"type": "lovelace/dashboards/list"}):
        if d["url_path"] == TEST_DASHBOARD:
            hass.ws({"type": "lovelace/dashboards/delete", "dashboard_id": d["id"]})
    hass.set_control(control_before)
    context.close()
