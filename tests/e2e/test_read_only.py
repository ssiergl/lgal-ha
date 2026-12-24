# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read only (the entry's option "control" off): values yes, controls no."""

from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright", reason="pytest-playwright is not installed")
from playwright.sync_api import Page, expect  # noqa: E402

from .bench import STRATEGY_DASHBOARD, HomeAssistant  # noqa: E402

CONTROL_CARDS = [
    "lgal-doser-manual-card",
    "lgal-doser-schedule-card",
    "lgal-doser-boost-card",
    "lgal-doser-calibration-card",
    "lgal-doser-pump-settings-card",
    "lgal-doser-device-card",
]


@pytest.fixture(scope="module")
def read_only(ha: HomeAssistant):
    """The doser read only for this module (the entry is set up again with sensors for the settings)."""
    ha.set_control(False)
    yield ha
    ha.set_control(True)


def test_cards_read_only(page: Page, read_only: HomeAssistant) -> None:
    read_only.show(page, [{"type": "custom:lgal-doser-pump-card"}, {"type": "custom:lgal-doser-history-card"},
                          *({"type": f"custom:{tag}"} for tag in CONTROL_CARDS)])

    # the pump card shows the container and its values
    pump = page.locator("lgal-doser-pump-card")
    expect(pump.locator(".pump .pct")).to_have_text(re.compile(r"^(\d+ %|–)$"))
    expect(pump.locator(".card > .hint")).to_have_count(0)
    values = pump.locator(".kv .v")
    expect(values.first).to_be_visible()
    texts = values.all_inner_texts()
    assert len(texts) >= 10
    assert sum(t != "–" for t in texts) >= len(texts) // 2, texts

    # the history card reads the device's history
    history = page.locator("lgal-doser-history-card")
    expect(history.locator("svg rect:not(.band)").first).to_be_attached()
    expect(history.locator(".legend button")).to_have_count(5)

    # every card that controls the doser only explains why it cannot
    for tag in CONTROL_CARDS:
        card = page.locator(f"{tag} ha-card .card")
        expect(card.locator("> .hint"), tag).to_contain_text("LG Aquatic Life")
        expect(card.locator("button, input, select, textarea"), tag).to_have_count(0)


def test_dashboard_template_read_only(page: Page, read_only: HomeAssistant) -> None:
    page.goto(f"/{STRATEGY_DASHBOARD}/doser")
    expect(page.locator("lgal-doser-card .pump")).to_have_count(5)
    # there is no name entity: the containers carry the pumps' names from their devices, as the history does
    names = page.locator("lgal-doser-card .pump .name").all_inner_texts()
    assert names[:2] == ["KH", "Calcium"], names
    expect(page.locator("lgal-doser-history-card .legend button")).to_have_text(names)
    expect(page.locator("lgal-doser-history-card ha-card")).to_be_visible()
    expect(page.locator("lgal-doser-device-card")).to_have_count(0)

    # a pump's page: its values and history, no controls
    page.goto(f"/{STRATEGY_DASHBOARD}/pump-1")
    expect(page.locator("lgal-doser-pump-card ha-card")).to_be_visible()
    expect(page.locator("lgal-doser-pump-card .pump .name")).to_have_text("KH")
    expect(page.locator("lgal-doser-history-card ha-card")).to_be_visible()
    for tag in CONTROL_CARDS:
        expect(page.locator(tag), tag).to_have_count(0)
