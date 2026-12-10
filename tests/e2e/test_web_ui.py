# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The device's own web UI in the Home Assistant sidebar (option "web_ui", ui_proxy.py)."""

from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright", reason="pytest-playwright is not installed")
from playwright.sync_api import Page, expect  # noqa: E402

from .bench import HomeAssistant  # noqa: E402

UI = "/api/lg_aquatic_life/ui/"


def test_device_pages_in_the_sidebar(page: Page, ha: HomeAssistant) -> None:
    ha.set_web_ui(True)
    try:
        outside = []
        page.on("request", lambda r: "/api/v1/" in r.url and UI not in r.url and outside.append(r.url))
        page.goto("/lgal-devices")
        frame = page.frame_locator("lgal-devices-panel iframe")
        # the device's overview with its live connection, through Home Assistant
        expect(frame.locator("header .live")).to_have_class(re.compile(r"\bon\b"), timeout=30_000)
        expect(frame.get_by_role("heading", level=1)).to_be_visible()
        frame.locator('a[href="#/settings"]').first.click()
        expect(frame.get_by_role("heading", level=1)).to_be_visible()
        assert outside == [], "the device's pages stay under the proxy path"
        expect(page.locator('ha-sidebar a[href="/lgal-devices"]')).to_have_count(1)
    finally:
        ha.set_web_ui(False)
    page.goto("/")
    page.locator("ha-sidebar").wait_for()
    expect(page.locator('ha-sidebar a[href="/lgal-devices"]')).to_have_count(0)
