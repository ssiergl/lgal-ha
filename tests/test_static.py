# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Consistency of translations, icons, actions and the files the integration ships."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import voluptuous as vol
import yaml

from custom_components.lg_aquatic_life.const import CARD_FILES, VERSION
from custom_components.lg_aquatic_life.coordinator import ERROR_KEYS
from custom_components.lg_aquatic_life.models import DEVICE_TYPES
from custom_components.lg_aquatic_life.readonly import read_only_binary_sensors, read_only_sensors
from custom_components.lg_aquatic_life.services import SCHEMAS

# the card tests run the JavaScript in node; in CI (LGAL_CI) a missing node is an error, not a reason to skip
NEEDS_NODE = pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("LGAL_CI"), reason="node is not installed")

BASE = Path(__file__).parent.parent / "custom_components" / "lg_aquatic_life"


def _json(name: str) -> dict:
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def _keys(tree: dict, prefix: str = "") -> set[str]:
    out = set()
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        out |= _keys(value, path) if isinstance(value, dict) else {path}
    return out


def _services_yaml() -> dict:
    class Loader(yaml.SafeLoader):
        pass

    return yaml.load((BASE / "services.yaml").read_text(encoding="utf-8"), Loader=Loader)  # noqa: S506


def _descriptions(*projects: str):
    for device_type in (DEVICE_TYPES[p] for p in projects or DEVICE_TYPES):
        ents = device_type.entities
        for platform in ("sensors", "binary_sensors", "numbers", "local_numbers", "selects", "switches",
                         "buttons", "texts", "times", "events", "updates"):
            for desc in getattr(ents, platform):
                yield desc.__class__.__name__, platform, desc
        # read only: the settings as sensors (readonly.py)
        for desc in read_only_sensors(ents):
            yield desc.__class__.__name__, "sensors", desc
        for desc in read_only_binary_sensors(ents):
            yield desc.__class__.__name__, "binary_sensors", desc


PLATFORM = {
    "sensors": "sensor", "binary_sensors": "binary_sensor", "numbers": "number", "local_numbers": "number",
    "selects": "select", "switches": "switch", "buttons": "button", "texts": "text", "times": "time",
    "events": "event", "updates": "update",
}


def test_translations_have_the_same_keys() -> None:
    en = _json("translations/en.json")
    de = _json("translations/de.json")
    assert _keys(en) == _keys(de)


def test_translations_are_generated_and_current(tmp_path: Path) -> None:
    script = BASE.parent.parent / "tools" / "gen_translations.py"
    subprocess.run(["python3", str(script), str(tmp_path)], check=True)
    for lang in ("en", "de"):
        assert (tmp_path / f"{lang}.json").read_text("utf-8") == (BASE / "translations" / f"{lang}.json").read_text("utf-8"), (
            f"translations/{lang}.json is out of date: run tools/gen_translations.py"
        )


def test_every_entity_has_a_translation_and_states() -> None:
    en = _json("translations/en.json")["entity"]
    for _cls, platform, desc in _descriptions():
        domain = PLATFORM[platform]
        assert desc.translation_key in en.get(domain, {}), f"{domain}.{desc.translation_key} missing in en.json"
        options = getattr(desc, "options", None)
        if options:
            states = en[domain][desc.translation_key].get("state", {})
            assert set(options) <= set(states), f"{domain}.{desc.translation_key}: states {set(options) - set(states)}"


@pytest.mark.parametrize("project", DEVICE_TYPES)
def test_unique_keys_per_platform(project: str) -> None:
    seen = set()
    for _cls, platform, desc in _descriptions(project):
        key = (PLATFORM[platform], desc.key, bool(desc.pump))
        assert key not in seen, key
        seen.add(key)


def test_every_entity_has_an_icon_or_a_device_class() -> None:
    icons = _json("icons.json")["entity"]
    for _cls, platform, desc in _descriptions():
        domain = PLATFORM[platform]
        if domain == "update" or getattr(desc, "device_class", None):
            continue
        assert desc.translation_key in icons.get(domain, {}), f"no icon for {domain}.{desc.translation_key}"


def test_actions_yaml_translations_icons_schemas_agree() -> None:
    services = _services_yaml()
    en = _json("translations/en.json")["services"]
    icons = _json("icons.json")["services"]
    assert set(services) == set(SCHEMAS) == set(en) == set(icons)
    for name, spec in services.items():
        fields = set((spec or {}).get("fields", {}))
        schema_fields = {str(k) for k in SCHEMAS[name].schema}
        assert fields == schema_fields, f"{name}: yaml {fields ^ schema_fields}"
        assert fields == set(en[name].get("fields", {})), f"{name}: translation fields"


def test_catch_up_window_is_1_to_1440_minutes() -> None:
    """As on the device, in the action and in its form."""
    schema = SCHEMAS["set_schedule"]
    for minutes in (1, 1440):
        assert schema({"device_id": "x", "catch_up_min": minutes})["catch_up_min"] == minutes
    for minutes in (0, 1441):
        with pytest.raises(vol.Invalid):
            schema({"device_id": "x", "catch_up_min": minutes})
    number = _services_yaml()["set_schedule"]["fields"]["catch_up_min"]["selector"]["number"]
    assert (number["min"], number["max"]) == (1, 1440)


def test_error_codes_are_translated() -> None:
    exceptions = _json("translations/en.json")["exceptions"]
    for code in ERROR_KEYS | {"device_error"}:
        assert f"err_{code}" in exceptions, code
    placeholders = re.compile(r"\{(\w+)\}")
    for key, value in exceptions.items():
        names = set(placeholders.findall(value["message"]))
        if key.startswith("err_"):
            assert names <= {"code", "message", "retry", "conflicts", "pump"}, key


def test_manifest_and_version() -> None:
    manifest = _json("manifest.json")
    assert manifest["domain"] == "lg_aquatic_life"
    assert manifest["version"] == VERSION
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "local_push"
    hacs = json.loads((BASE.parent.parent / "hacs.json").read_text("utf-8"))
    assert hacs["name"] == manifest["name"]


def test_card_files_exist_and_carry_the_version() -> None:
    for card in CARD_FILES:
        text = (BASE / "frontend" / card).read_text("utf-8")
        assert f'const VERSION = "{VERSION}"' in text
        for tag in (
            "lgal-doser-card", "lgal-doser-pump-card", "lgal-doser-manual-card", "lgal-doser-schedule-card", "lgal-doser-boost-card",
            "lgal-doser-calibration-card", "lgal-doser-usage-card", "lgal-doser-pump-settings-card", "lgal-doser-device-card",
            "lgal-doser-history-card", "ll-strategy-dashboard-lgal-doser",
        ):
            assert f'"{tag}"' in text, tag
    readme = (BASE.parent.parent / "README.md").read_text("utf-8")
    assert f"lgal-cards.js?v={VERSION}" in readme, "README: YAML resource with an old version"


@NEEDS_NODE
def test_card_javascript_parses() -> None:
    for card in (*CARD_FILES, "lgal-devices-panel.js"):
        subprocess.run(["node", "--check", str(BASE / "frontend" / card)], check=True)


# Loads the cards with a few browser stand-ins and generates the dashboard template for a doser
# with two pumps: an overview whose containers open the pump pages, and a sub page per pump.
STRATEGY_JS = r"""
const defined = new Map();
globalThis.window = globalThis;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (t) => defined.get(t), define: (t, c) => defined.set(t, c) };
globalThis.matchMedia = () => ({ matches: false });
console.info = () => {};
require(process.argv[1]);
const entities = {}, states = {};
const add = (id, device, key, attributes = {}, state = "idle") => {
  entities[id] = { platform: "lg_aquatic_life", device_id: device, translation_key: key };
  states[id] = { state, attributes };
};
add("sensor.alarm", "ctrl", "alarm", { doser: "aa:bb" }, "ok");
add("sensor.p1", "dev1", "activity", { doser: "aa:bb", pump: 1 });
add("sensor.p2", "dev2", "activity", { doser: "aa:bb", pump: 2 });
add("text.p1_name", "dev1", "name", {}, ""); // a pump without a name
add("text.p2_name", "dev2", "name", {}, "KH");
const devices = { ctrl: { name: "LGAL Doser" }, dev1: { name: "Pump 1" }, dev2: { name: "KH" } };
const hass = { entities, states, devices, locale: { language: "de" } };
const info = window.customStrategies.find((s) => s.type === "lgal-doser" && s.strategyType === "dashboard");
if (!info) throw new Error("strategy not registered");
defined.get("ll-strategy-dashboard-lgal-doser").generate({}, hass).then((r) => process.stdout.write(JSON.stringify(r)));
"""


@NEEDS_NODE
def test_dashboard_strategy_generates_pump_pages() -> None:
    out = subprocess.run(
        ["node", "-e", STRATEGY_JS, str(BASE / "frontend" / CARD_FILES[0])], check=True, capture_output=True, text=True
    ).stdout
    views = json.loads(out)["views"]
    assert [v["path"] for v in views] == ["doser", "pump-1", "pump-2"]
    overview, pump1, pump2 = views
    assert overview["title"] == "LGAL Doser" and not overview.get("subview")
    doser_card = overview["sections"][0]["cards"][0]
    assert doser_card == {"type": "custom:lgal-doser-card", "device": "ctrl", "navigation_path": "pump-{pump}"}
    assert pump1["subview"] and pump2["subview"]
    assert pump1["title"] == "Pumpe 1" and pump2["title"] == "KH"
    cards = [c for section in pump2["sections"] for c in section["cards"]]
    assert {c["type"] for c in cards} == {
        f"custom:lgal-doser-{k}-card"
        for k in ("pump", "manual", "boost", "schedule", "history", "pump-settings", "calibration", "usage")
    }
    assert cards[0]["type"] == "custom:lgal-doser-pump-card", "the pump's overview comes first"
    assert all(c["device"] == "dev2" for c in cards)


@NEEDS_NODE
def test_dashboard_strategy_read_only() -> None:
    script = STRATEGY_JS.replace('{ doser: "aa:bb" }, "ok"', '{ doser: "aa:bb", control: false }, "ok"')
    assert script != STRATEGY_JS
    script = re.sub(r'add\("text\..*', "", script)  # read only there are no name entities: the devices carry the names
    out = subprocess.run(["node", "-e", script, str(BASE / "frontend" / CARD_FILES[0])], check=True, capture_output=True, text=True).stdout
    overview, pump1, pump2 = json.loads(out)["views"]
    assert (pump1["title"], pump2["title"]) == ("Pump 1", "KH")
    assert all(c["type"] != "custom:lgal-doser-device-card" for s in overview["sections"] for c in s["cards"])
    assert [c["type"] for s in pump1["sections"] for c in s["cards"]] == ["custom:lgal-doser-pump-card", "custom:lgal-doser-history-card"]


# Every card's visual editor: its fields and display switches, each with a label in both languages.
EDITOR_JS = r"""
const defined = new Map();
globalThis.window = globalThis;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (t) => defined.get(t), define: (t, c) => defined.set(t, c) };
console.info = () => {};
require(process.argv[1]);
const out = {};
for (const [tag, cls] of defined) {
  if (!cls.getConfigForm) continue;
  const form = cls.getConfigForm();
  const fields = form.schema.flatMap((f) => (f.type === "expandable" ? f.schema : [f]));
  out[tag] = Object.fromEntries(fields.map((f) => [f.name, form.computeLabel(f)]));
}
process.stdout.write(JSON.stringify(out));
"""


@NEEDS_NODE
def test_card_editors_have_display_switches_and_labels() -> None:
    card = BASE / "frontend" / CARD_FILES[0]
    forms = json.loads(subprocess.run(["node", "-e", EDITOR_JS, str(card)], check=True, capture_output=True, text=True).stdout)
    assert len(forms) == 10, sorted(forms)
    for tag, fields in forms.items():
        assert any(k.startswith("show_") for k in fields), f"{tag}: no display switches"
        for name, label in fields.items():
            assert label and not label.startswith("cfg_"), f"{tag}: no label for {name}"
    assert "max_columns" in forms["lgal-doser-card"] and "confirm" in forms["lgal-doser-manual-card"]
    text = card.read_text("utf-8")
    en, de = text.split("\n  de: {", 1)
    keys = lambda block: set(re.findall(r"\b(cfg_\w+):", block))
    assert keys(en) and keys(en) == keys(de.split("\n};", 1)[0]), "card editor labels differ between English and German"


# One card for the pump of a doser with the given entities (translation key -> [state, attributes]),
# without a browser: runs the function of the second argument on it.
CARD_JS = r"""
const defined = new Map();
globalThis.window = globalThis;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: (t) => defined.get(t), define: (t, c) => defined.set(t, c) };
console.info = () => {};
require(process.argv[1]);
const { tag, pump } = JSON.parse(process.argv[2]);
const entities = {}, states = {};
for (const [key, [state, attributes]] of Object.entries({ activity: ["idle", { doser: "aa:bb", pump: 1 }], ...pump })) {
  entities[`x.${key}`] = { platform: "lg_aquatic_life", device_id: "dev1", translation_key: key };
  states[`x.${key}`] = { state: String(state), attributes: attributes || {} };
}
const card = Object.create(defined.get(tag).prototype);
card._config = {};
card._hass = { entities, states, devices: {}, locale: { language: "en" } };
process.stdout.write(JSON.stringify(eval(process.argv[3])(card)));
"""


def _card(tag: str, pump: dict, js: str = "(card) => card._body()"):
    args = ["node", "-e", CARD_JS, str(BASE / "frontend" / CARD_FILES[0]), json.dumps({"tag": tag, "pump": pump}), js]
    return json.loads(subprocess.run(args, check=True, capture_output=True, text=True).stdout)


@NEEDS_NODE
@pytest.mark.parametrize(("own", "in_force", "hint"), [(0, 7, "0 = default (7)"), (20, 20, "0 = default")])
def test_threshold_hint_names_the_default_only_when_known(own: int, in_force: int, hint: str) -> None:
    """The device tells the threshold in force: the default, or the pump's own one when it has one."""
    body = _card("lgal-doser-pump-settings-card", {
        "container_remaining": [250, {"tracked": True, "capacity_ml": 500, "warn_days": in_force, "low_days": in_force}],
        "warn_days": [own, {"min": 0, "max": 60}], "low_days": [own, {"min": 0, "max": 60}],
    })
    assert re.findall(r"<small>(0 = default[^<]*)</small>", body) == [hint, hint]


@NEEDS_NODE
@pytest.mark.parametrize(("minutes", "problems"), [(0, ["Catch up: 1–1440 min"]), (1, []), (1440, []), (1441, ["Catch up: 1–1440 min"])])
def test_schedule_card_checks_the_catch_up_window(minutes: int, problems: list[str]) -> None:
    schedule = {"times": [{"time": "09:00", "ml": 1}], "power_loss": "catch_up_window", "catch_up_min": 30}
    js = f"(card) => card._problems({{ ...card._fromState(card._pump()), catch_up_min: {minutes} }})"
    assert _card("lgal-doser-schedule-card", {"schedule": ["times", schedule]}, js) == problems


def _alerts(pump: dict) -> list[str]:
    body = _card("lgal-doser-pump-card", pump)
    return [f"{level}: {text}" for level, text in re.findall(r'<div class="alert (err|warn)">([^<]*)</div>', body)]


@NEEDS_NODE
@pytest.mark.parametrize(("alarm", "others", "alerts"), [
    (None, {}, []),
    (("critical", "supply_missing"), {}, ["err: Dose failed: supply_missing"]),
    (("critical", "driver_unavailable"), {}, ["err: driver_unavailable"]),
    (("warning", "missed"), {}, ["warn: Dose failed: missed"]),
    # nothing twice: the last run ended with this fault, the only skipped dose of today
    (("critical", "fault"), {"driver_fault": ["on", {}]}, ["err: Driver fault in the last run"]),
    (("critical", "supply_low"), {"driver_fault": ["on", {}]}, ["err: Driver fault in the last run", "err: Dose failed: supply_low"]),
    (("warning", "missed"), {"skipped_today": [1, {"last_reason": "missed"}]}, ["warn: Dose failed: missed"]),
    (("warning", "missed"), {"skipped_today": [2, {"last_reason": "missed"}]}, ["warn: Dose failed: missed", "warn: 2 dose(s) skipped today"]),
    (("warning", "missed"), {"skipped_today": [1, {"last_reason": "daily_limit"}]}, ["warn: Dose failed: missed", "warn: 1 dose(s) skipped today"]),
    (None, {"driver_fault": ["on", {}], "last_result": ["fault", {"fault": "motor_open"}]}, ["err: Motor not connected in the last run"]),
    # one message for the container
    (None, {"container_low": ["on", {}], "container_warning": ["on", {}], "tube_worn": ["on", {}]}, ["warn: Container almost empty", "warn: Pump tube worn"]),
])
def test_pump_card_names_a_failed_dose(alarm: tuple[str, str] | None, others: dict, alerts: list[str]) -> None:
    level, reason = alarm or (None, None)
    assert _alerts({"dose_alarm": ["on" if alarm else "off", {"level": level, "reason": reason}], **others}) == alerts


@NEEDS_NODE
@pytest.mark.parametrize(("fault", "text"), [("motor_open", "Dose · 0 ml · Motor not connected"), (None, "Dose · 0 ml · fault")])
def test_last_run_names_a_missing_motor(fault: str | None, text: str) -> None:
    last = ["fault", {"activity": "dosing", "done_ml": 0, "fault": fault}]
    assert _card("lgal-doser-usage-card", {"last_result": last}, "(card) => card._lastRun(card._pump())") == text


def test_brand_images() -> None:
    for name in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png"):
        data = (BASE / "brand" / name).read_bytes()
        assert data.startswith(b"\x89PNG"), name
