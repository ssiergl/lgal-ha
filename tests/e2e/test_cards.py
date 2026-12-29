# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""The cards in a browser: overview layout, card editors, manual dosing and pump pages."""

from __future__ import annotations

import json
import re

import pytest

pytest.importorskip("playwright", reason="pytest-playwright is not installed")
from playwright.sync_api import Page, expect  # noqa: E402

from .bench import STRATEGY_DASHBOARD, HomeAssistant  # noqa: E402

PUMPS = 5  # the device mock's doser

# pumps in a row: all (at most max_columns) where the card's width fits them, else 2, else 1
PUMPS_PER_ROW = """(grid) => {
  const rows = new Map();
  for (const el of grid.children) { const top = Math.round(el.getBoundingClientRect().top); rows.set(top, (rows.get(top) || 0) + 1); }
  return [...rows.values()];
}"""


def _expect_rows(page: Page, per_row: int, card: str = "lgal-doser-card") -> None:
    full, rest = divmod(PUMPS, per_row)
    want = [per_row] * full + ([rest] if rest else [])
    grid = page.locator(f"{card} .grid").first
    expect(grid).to_have_attribute("style", re.compile(rf"grid-template-columns: repeat\({per_row}, "))
    assert grid.evaluate(PUMPS_PER_ROW) == want


# -- 1. overview: pumps per row ------------------------------------------------------------------

# window width -> pumps per row on the dashboard template's overview (a section across two columns;
# below 870 px Home Assistant hides the sidebar, so 768 px gives the card more room than 1000 px)
WIDTHS = {1400: 5, 1000: 2, 768: 2, 500: 1}


@pytest.mark.parametrize(("width", "per_row"), WIDTHS.items())
def test_overview_pumps_per_row(page: Page, ha: HomeAssistant, width: int, per_row: int) -> None:
    page.set_viewport_size({"width": width, "height": 1000})
    page.goto(f"/{STRATEGY_DASHBOARD}/doser")
    _expect_rows(page, per_row)


def test_overview_follows_the_window(page: Page, ha: HomeAssistant) -> None:
    """The observer keeps the columns in step when the card's width changes after the first render."""
    page.goto(f"/{STRATEGY_DASHBOARD}/doser")
    _expect_rows(page, 5)
    # no more state updates for this card: every render sets the columns too, which would hide a
    # missing observer (the device mock changes states every few seconds)
    card = page.locator("lgal-doser-card")
    card.evaluate("(el) => Object.defineProperty(el, 'hass', { configurable: true, get() { return el._hass; }, set() {} })")
    grid = card.locator(".grid").element_handle()
    for width in (1000, 500, 768, 1400):
        page.set_viewport_size({"width": width, "height": 1000})
        _expect_rows(page, WIDTHS[width])
    assert grid.evaluate("(g) => g.isConnected"), "the card rendered again"


@pytest.mark.parametrize(("width", "per_row"), [(1400, 4), (1000, 4), (500, 1)])
def test_overview_max_columns(page: Page, ha: HomeAssistant, width: int, per_row: int) -> None:
    page.set_viewport_size({"width": width, "height": 1000})
    ha.show(page, [{"type": "custom:lgal-doser-card", "max_columns": 4}])
    _expect_rows(page, per_row)


# -- 2. card editors -----------------------------------------------------------------------------

# card -> (display option to switch off, what it hides in the card)
EDITORS = {
    "lgal-doser-card": ("show_amount", ".amount"),
    "lgal-doser-pump-card": ("show_title", ".hdr .title"),
    "lgal-doser-manual-card": ("show_title", ".hdr .title"),
    "lgal-doser-schedule-card": ("show_title", ".hdr .title"),
    "lgal-doser-boost-card": ("show_title", ".hdr .title"),
    "lgal-doser-calibration-card": ("show_title", ".hdr .title"),
    "lgal-doser-usage-card": ("show_drain", '[data-hold="drain"]'),
    "lgal-doser-pump-settings-card": ("show_title", ".hdr .title"),
    "lgal-doser-device-card": ("show_title", ".hdr .title"),
    "lgal-doser-history-card": ("show_title", ".hdr .title"),
}

# the card's "Display" section as its getConfigForm() defines it, labels in the user's language
DISPLAY_FORM = """(tag) => {
  const form = customElements.get(tag).getConfigForm();
  const display = form.schema.find((s) => s.name === "display");
  return display.schema.map((s) => ({ name: s.name, label: form.computeLabel(s), boolean: !!(s.selector && s.selector.boolean) }));
}"""


@pytest.mark.parametrize("tag", EDITORS)
def test_editor_display_switches(page: Page, ha: HomeAssistant, tag: str) -> None:
    option, part = EDITORS[tag]
    ha.show(page, [{"type": f"custom:{tag}"}], edit=True)
    display = page.evaluate(DISPLAY_FORM, tag)
    switches = [d for d in display if d["boolean"]]
    assert option in [d["name"] for d in switches]

    # open the card's editor: Home Assistant's dialog with the card's form and a live preview
    page.locator("hui-card-edit-mode").first.click()
    dialog = page.locator("hui-dialog-edit-card")
    panel = dialog.locator("ha-expansion-panel").filter(has=page.locator("ha-selector-boolean")).first
    panel.locator('[slot="header"]').click()
    rendered = panel.locator("ha-switch")
    expect(rendered).to_have_count(len(switches))
    assert rendered.evaluate_all("(els) => els.map((e) => e.getAttribute('aria-label'))") == [d["label"] for d in switches]
    assert rendered.evaluate_all("(els) => els.map((e) => e.checked)") == [True] * len(switches)  # all on by default
    numbers = [d for d in display if not d["boolean"]]  # the overview's max_columns
    expect(panel.locator("ha-selector-number")).to_have_count(len(numbers))

    preview = dialog.locator(tag)
    expect(preview.locator(part).first).to_be_visible()
    label = next(d["label"] for d in switches if d["name"] == option)
    panel.locator(f'ha-switch[aria-label="{label}"]').click()
    expect(preview.locator(part)).to_have_count(0)

    # saved: the card's config has the option off, the card on the dashboard leaves the part out
    dialog.get_by_role("button", name=re.compile(r"^(Save|Speichern)$")).click()
    expect(dialog.locator("ha-form")).to_have_count(0)
    assert ha.saved_cards()[0][option] is False
    card = page.locator(f"hui-section {tag}")
    expect(card.locator("ha-card").first).to_be_visible()
    expect(card.locator(part)).to_have_count(0)


# -- 4. manual dosing without asking -------------------------------------------------------------


def _dose_calls(page: Page, service: str = "dose") -> list[dict]:
    """The lg_aquatic_life.<service> calls the page sends over Home Assistant's websocket."""
    calls: list[dict] = []

    def frame(payload: str | bytes) -> None:
        try:
            msg = json.loads(payload)
        except (TypeError, ValueError):
            return
        for m in msg if isinstance(msg, list) else [msg]:
            if m.get("type") == "call_service" and m.get("domain") == "lg_aquatic_life" and m.get("service") == service:
                calls.append(m.get("service_data") or {})

    page.on("websocket", lambda ws: ws.on("framesent", frame))
    return calls


def _stop(ha: HomeAssistant, calls: list[dict]) -> None:
    for device_id in {c["device_id"] for c in calls}:
        ha.rest("POST", "/api/services/lg_aquatic_life/stop", {"device_id": device_id})


def test_manual_asks_before_dosing(page: Page, ha: HomeAssistant) -> None:
    calls = _dose_calls(page)
    ha.show(page, [{"type": "custom:lgal-doser-manual-card"}])
    card = page.locator("lgal-doser-manual-card")
    card.locator('input[data-f="amount"]').fill("0.1")
    card.locator('button[data-act="confirm"]').click()
    dialog = card.locator("dialog#dlg")
    expect(dialog).to_have_attribute("open", "")
    expect(dialog.locator('button[data-act="go"]')).to_be_visible()
    dialog.locator('button[data-act="cancel"]').click()
    expect(dialog).not_to_have_attribute("open", "")
    page.wait_for_timeout(500)
    assert calls == []


def test_manual_confirm_false_doses_right_away(page: Page, ha: HomeAssistant) -> None:
    calls = _dose_calls(page)
    ha.show(page, [{"type": "custom:lgal-doser-manual-card", "confirm": False}])
    card = page.locator("lgal-doser-manual-card")
    card.locator('input[data-f="amount"]').fill("0.1")
    try:
        card.locator('button[data-act="confirm"]').click()
        expect(card.locator(".msg.ok")).to_be_visible()
        expect(card.locator("dialog#dlg")).not_to_have_attribute("open", "")
        assert len(calls) == 1
        assert calls[0]["amount"] == 0.1
        assert calls[0]["device_id"]
    finally:
        _stop(ha, calls)


def test_a_run_shows_as_an_icon_in_the_overview(page: Page, ha: HomeAssistant) -> None:
    """The overview stays calm during a dose: a small icon by the name, no running block, no stop button;
    the manual dosing card keeps its progress and stop button."""
    calls = _dose_calls(page)
    ha.show(page, [{"type": "custom:lgal-doser-card"}, {"type": "custom:lgal-doser-manual-card", "confirm": False}])
    overview = page.locator("lgal-doser-card")
    manual = page.locator("lgal-doser-manual-card")
    manual.locator('input[data-f="amount"]').fill("3")
    try:
        manual.locator('button[data-act="confirm"]').click()
        expect(overview.locator(".icons ha-icon.running")).to_have_count(1, timeout=10000)
        expect(overview.locator('button[data-act="stop"]')).to_have_count(0)
        expect(overview.locator(".run, .run-bar")).to_have_count(0)
        expect(manual.locator('.status button[data-act="stop"]')).to_be_visible()
    finally:
        _stop(ha, calls)
    expect(overview.locator(".icons ha-icon.running")).to_have_count(0, timeout=10000)


def test_filling_has_no_stop_button(page: Page, ha: HomeAssistant) -> None:
    """Filling and emptying run while held and stop when let go: no stop button for them."""
    ha.show(page, [{"type": "custom:lgal-doser-usage-card"}])
    card = page.locator("lgal-doser-usage-card")
    hold = card.locator('button[data-hold="prime"]')
    expect(hold).to_be_visible()
    hold.hover()
    page.mouse.down()
    try:
        expect(card.locator(".status")).to_be_visible(timeout=10000)
        expect(card.locator('.status button[data-act="stop"]')).to_have_count(0)
    finally:
        page.mouse.up()
    expect(card.locator(".status")).to_have_count(0, timeout=10000)


def test_a_run_shows_only_in_the_card_that_runs_it(page: Page, ha: HomeAssistant) -> None:
    """A dose by hand shows in the manual dosing card only; filling held in the calibration card shows
    there only. The other cards just keep their buttons disabled."""
    calls = _dose_calls(page)
    ha.show(page, [{"type": "custom:lgal-doser-manual-card", "confirm": False}, {"type": "custom:lgal-doser-usage-card"},
                   {"type": "custom:lgal-doser-calibration-card"}])
    manual = page.locator("lgal-doser-manual-card")
    usage = page.locator("lgal-doser-usage-card")
    calib = page.locator("lgal-doser-calibration-card")
    manual.locator('input[data-f="amount"]').fill("3")
    try:
        manual.locator('button[data-act="confirm"]').click()
        expect(manual.locator(".status")).to_be_visible(timeout=10000)
        expect(usage.locator(".status")).to_have_count(0)
        expect(calib.locator(".status")).to_have_count(0)
        expect(usage.locator('button[data-hold="prime"]')).to_be_disabled()
    finally:
        _stop(ha, calls)
    expect(manual.locator(".status")).to_have_count(0, timeout=10000)

    hold = calib.locator('button[data-hold="prime"]')
    expect(hold).to_be_enabled()
    hold.hover()
    page.mouse.down()
    try:
        expect(calib.locator(".status")).to_be_visible(timeout=10000)
        expect(usage.locator(".status")).to_have_count(0)
        expect(manual.locator(".status")).to_have_count(0)
    finally:
        page.mouse.up()
    expect(calib.locator(".status")).to_have_count(0, timeout=10000)


def test_a_failed_dose_stays_with_its_reason(page: Page, ha: HomeAssistant) -> None:
    """The mock's pump 2 had a driver fault in its last dose. After a good run that is no dose the device keeps
    the alarm, and the card names the reason in the user's language."""
    ha.show(page, [{"type": "custom:lgal-doser-pump-card", "pump": 2}])
    device = page.evaluate("() => { const c = document.querySelector('home-assistant').hass; return Object.values(c.entities)"
                           ".find((e) => c.states[e.entity_id]?.attributes.pump === 2).device_id; }")
    ha.rest("POST", "/api/services/lg_aquatic_life/prime", {"device_id": device, "action": "start", "duration": 0.5})
    alert = page.locator("lgal-doser-pump-card .alert.err")
    expect(alert.filter(has_text=re.compile("^(Dose failed: Driver fault|Dosis ausgefallen: Treiberfehler)$"))).to_have_count(1, timeout=10000)


# -- 5. from the overview to a pump page and back ------------------------------------------------


def test_overview_opens_the_pump_page_and_back(page: Page, ha: HomeAssistant) -> None:
    page.goto(f"/{STRATEGY_DASHBOARD}/doser")
    pump = page.locator('lgal-doser-card .pump[data-p="2"]')
    name = pump.locator(".name").inner_text()
    pump.click()
    expect(page).to_have_url(re.compile(rf"/{STRATEGY_DASHBOARD}/pump-2$"))
    expect(page.locator("lgal-doser-pump-card .pump .name")).to_have_text(name)  # the pump's own page
    expect(page.locator("lgal-doser-manual-card ha-card")).to_be_visible()
    expect(page.locator("lgal-doser-usage-card ha-card")).to_be_visible()

    page.locator("hui-root ha-icon-button-arrow-prev").click()
    expect(page).to_have_url(re.compile(rf"/{STRATEGY_DASHBOARD}/doser$"))
    expect(page.locator('lgal-doser-card .pump[data-p="2"]')).to_be_visible()


# -- history: drawn at the card's own width, so text and height do not grow with the screen ---------


@pytest.mark.parametrize("width", [1400, 500])
def test_history_chart_is_not_scaled(page: Page, ha: HomeAssistant, width: int) -> None:
    page.set_viewport_size({"width": width, "height": 1000})
    ha.show(page, [{"type": "custom:lgal-doser-history-card"}])
    svg = page.locator("lgal-doser-history-card svg")
    expect(svg).to_be_visible()
    size = svg.evaluate("(s) => { const r = s.getBoundingClientRect(); return [r.width, r.height, s.viewBox.baseVal.width, s.viewBox.baseVal.height]; }")
    shown_w, shown_h, view_w, view_h = size
    assert abs(shown_w - view_w) <= 6, size
    assert abs(shown_h - view_h) <= 6 and view_h == 150, size


def test_history_as_lines(page: Page, ha: HomeAssistant) -> None:
    ha.show(page, [{"type": "custom:lgal-doser-history-card", "chart": "lines"}])
    card = page.locator("lgal-doser-history-card")
    expect(card.locator("svg polyline").first).to_be_attached()
    assert card.locator("svg rect:not(.band)").count() == 0


def test_history_day_tooltip(page: Page, ha: HomeAssistant) -> None:
    """Like Home Assistant's charts: a day shows every pump's amount in one tooltip, anywhere in its column."""
    ha.show(page, [{"type": "custom:lgal-doser-history-card", "days": 7}])
    card = page.locator("lgal-doser-history-card")
    svg = card.locator(".chart svg")
    expect(svg).to_be_visible()
    tip = card.locator(".tip")
    expect(tip).to_be_hidden()
    page.wait_for_load_state("networkidle")  # the card draws again once its history has loaded
    box = svg.bounding_box()
    page.mouse.move(box["x"] + box["width"] - 14, box["y"] + 20)  # top of the last column, far above its bars
    page.mouse.move(box["x"] + box["width"] - 10, box["y"] + 20)
    expect(tip).to_be_visible()
    expect(tip.locator(".d")).to_contain_text(re.compile(r"bisher|so far"))
    rows = tip.locator(".r")
    assert rows.count() == card.locator(".legend button").count() >= 1
    expect(rows.first).to_contain_text("ml")
    expect(card.locator("svg .band")).to_have_attribute("visibility", "visible")
    tip_box, chart_box = tip.bounding_box(), card.locator(".chart").bounding_box()
    assert tip_box["x"] >= chart_box["x"] - 1, (tip_box, chart_box)  # moved to the left of the last column
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] + 200)
    expect(tip).to_be_hidden()


def test_history_legend_hides_a_pump(page: Page, ha: HomeAssistant) -> None:
    """The legend names the pumps without range totals; a tap hides or shows one, as in Home Assistant."""
    ha.show(page, [{"type": "custom:lgal-doser-history-card", "days": 7}])
    card = page.locator("lgal-doser-history-card")
    expect(card.locator(".chart svg")).to_be_visible()
    first = card.locator(".legend button").first
    expect(first).not_to_contain_text("ml")
    bars = lambda: card.locator("svg rect:not(.band)").count()  # noqa: E731
    before = bars()
    first.click()
    expect(card.locator(".legend button").first).to_have_class(re.compile(r"\boff\b"))
    assert bars() == before - 7, (before, bars())
    card.locator(".legend button").first.click()
    expect(card.locator(".legend button").first).to_have_attribute("aria-pressed", "true")
    assert bars() == before


def test_text_follows_the_users_text_size(page: Page, ha: HomeAssistant) -> None:
    """Font sizes come from Home Assistant's variables, so the text size of the user profile applies."""
    ha.show(page, [{"type": "custom:lgal-doser-card"}])
    name = page.locator("lgal-doser-card .name").first
    expect(name).to_be_visible()
    size = lambda: name.evaluate("(el) => parseFloat(getComputedStyle(el).fontSize)")  # noqa: E731
    before = size()
    page.evaluate("() => document.documentElement.style.setProperty('--ha-font-size-scale', '1.5')")
    page.wait_for_timeout(200)
    assert size() >= before * 1.4


def test_container_percent_stays_white(page: Page, ha: HomeAssistant) -> None:
    """The percent sits on the fill or the empty part, so a theme's dark text on the primary colour must not reach it."""
    ha.show(page, [{"type": "custom:lgal-doser-card"}])
    pct = page.locator("lgal-doser-card .bottle:not(.empty):not(.untracked) .pct").first
    expect(pct).to_be_visible()
    page.evaluate("() => document.documentElement.style.setProperty('--text-primary-color', '#000')")
    assert pct.evaluate("(el) => getComputedStyle(el).color") == "rgb(255, 255, 255)"


# -- 6. like the device's web interface: consumption card, container in the overview ---------------


def test_fill_and_empty_are_in_the_consumption_card(page: Page, ha: HomeAssistant) -> None:
    """Fill / empty and "Pump tube replaced" sit in their own card, no longer in manual dosing or settings."""
    ha.show(page, [{"type": "custom:lgal-doser-manual-card"}, {"type": "custom:lgal-doser-pump-settings-card"},
                   {"type": "custom:lgal-doser-usage-card"}])
    usage = page.locator("lgal-doser-usage-card")
    expect(usage.locator('[data-hold="prime"]')).to_be_visible()
    expect(usage.locator('[data-hold="drain"]')).to_be_visible()
    expect(usage.locator(".kv")).to_have_count(4)  # daily limit, last run, total, pump tube
    expect(page.locator("lgal-doser-manual-card ha-card")).to_be_visible()
    expect(page.locator("lgal-doser-manual-card [data-hold]")).to_have_count(0)
    expect(page.locator("lgal-doser-pump-settings-card ha-card")).to_be_visible()
    expect(page.locator('lgal-doser-pump-settings-card [data-act="tube"], lgal-doser-pump-settings-card [data-act="refill"]')).to_have_count(0)

    usage.locator('button[data-act="tube"]').click()
    dialog = usage.locator("dialog#dlg")
    expect(dialog).to_have_attribute("open", "")
    expect(dialog.locator('button[data-act="tube-go"]')).to_be_visible()
    dialog.locator('button[data-act="cancel"]').click()
    expect(dialog).not_to_have_attribute("open", "")


def test_container_edit_in_the_pump_overview(page: Page, ha: HomeAssistant) -> None:
    """"Edit" under the container opens size and content; more content than the container is refused in the dialog."""
    calls = _dose_calls(page, "set_container")
    ha.show(page, [{"type": "custom:lgal-doser-pump-card"}])
    card = page.locator("lgal-doser-pump-card")
    expect(card.locator('.ct-actions button[data-act="ct-edit"]')).to_be_visible()
    card.locator('button[data-act="ct-edit"]').click()
    dialog = card.locator("dialog#dlg")
    expect(dialog).to_have_attribute("open", "")
    dialog.locator('input[data-f="cap"]').fill("100")
    dialog.locator('input[data-f="rem"]').fill("150")
    dialog.locator('button[data-act="ct-save"]').click()
    expect(dialog.locator(".error")).to_be_visible()
    expect(dialog).to_have_attribute("open", "")
    dialog.locator('button[data-act="cancel"]').click()
    expect(dialog).not_to_have_attribute("open", "")
    page.wait_for_timeout(300)
    assert calls == []


def test_dialogs_follow_home_assistant(page: Page, ha: HomeAssistant) -> None:
    """A form has a close button at the top left and closes by a tap next to it; a question has neither, only its buttons."""
    ha.show(page, [{"type": "custom:lgal-doser-pump-card"}, {"type": "custom:lgal-doser-manual-card"}])
    card = page.locator("lgal-doser-pump-card")
    dialog = card.locator("dialog#dlg")
    card.locator('button[data-act="ct-edit"]').click()
    expect(dialog).to_have_attribute("open", "")
    expect(dialog.locator('.dhead button[data-act="dlg-x"] + .dtitle')).to_be_visible()  # X before the title
    expect(dialog.locator('button[data-act="cancel"]')).to_be_visible()
    dialog.locator('button[data-act="dlg-x"]').click()
    expect(dialog).not_to_have_attribute("open", "")
    card.locator('button[data-act="ct-edit"]').click()
    page.mouse.click(5, 5)  # next to the dialog
    expect(dialog).not_to_have_attribute("open", "")

    manual = page.locator("lgal-doser-manual-card")
    manual.locator('input[data-f="amount"]').fill("0.1")
    manual.locator('button[data-act="confirm"]').click()
    question = manual.locator("dialog#dlg")
    expect(question).to_have_attribute("open", "")
    expect(question.locator('[data-act="dlg-x"]')).to_have_count(0)
    page.mouse.click(5, 5)
    expect(question).to_have_attribute("open", "")  # a question stays until answered
    question.locator('button[data-act="cancel"]').click()
    expect(question).not_to_have_attribute("open", "")


def test_schedule_editor_cancel_keeps_the_plan(page: Page, ha: HomeAssistant) -> None:
    """"Cancel" in the schedule editor drops what was changed in it; the card has no unsaved changes then."""
    ha.show(page, [{"type": "custom:lgal-doser-schedule-card"}])
    card = page.locator("lgal-doser-schedule-card")
    card.locator('button[data-act="edit"]').click()
    dialog = card.locator("dialog#dlg")
    expect(dialog.locator('.dhead [data-act="dlg-x"]')).to_be_visible()
    dialog.locator('[data-act="kind"][data-v="none"]').click()
    expect(card.locator(".badge.dirty")).to_be_visible()
    dialog.locator('button[data-act="dcancel"]').click()
    expect(dialog).not_to_have_attribute("open", "")
    expect(card.locator(".badge.dirty")).to_have_count(0)
