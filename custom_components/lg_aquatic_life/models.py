# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Registry of the supported LG Aquatic Life device types.

The device type is the firmware project in ``/api/v1/system/info`` (``firmware.project``).
To add a device: write its coordinator (see ``doser.py``), list its entities (see
``doser_entities.py``) and register both here.
"""

from __future__ import annotations

from dataclasses import dataclass

from .descriptions import ModelEntities
from .doser import PROJECT as DOSER_PROJECT, WEB_UI_FIRMWARE as DOSER_WEB_UI_FIRMWARE, DoserCoordinator
from .doser_entities import DOSER_ENTITIES
from .meter import PROJECT as METER_PROJECT, MeterCoordinator
from .meter_entities import METER_ENTITIES


@dataclass(frozen=True)
class DeviceType:
    project: str
    name: str
    coordinator: type
    entities: ModelEntities
    web_ui_firmware: str = "0"  # the oldest firmware whose web interface works in the sidebar
    created: str = "default"  # what the config flow says at the end: its text under create_entry


DEVICE_TYPES: dict[str, DeviceType] = {
    DOSER_PROJECT: DeviceType(
        DOSER_PROJECT, "LGAL Doser", DoserCoordinator, DOSER_ENTITIES, web_ui_firmware=DOSER_WEB_UI_FIRMWARE, created="doser",
    ),
    METER_PROJECT: DeviceType(METER_PROJECT, "LGAL Meter", MeterCoordinator, METER_ENTITIES),
}


def device_type(project: str) -> DeviceType | None:
    return DEVICE_TYPES.get(project)
