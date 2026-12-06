# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import LgalEntity, build_entities


class LgalButton(LgalEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.entity_description.press_fn(self.coordinator, self.pump)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    rt = entry.runtime_data
    if not rt.coordinator.control:  # read only: no controls (see readonly.py)
        return
    async_add_entities(build_entities(rt.coordinator, rt.device_type.entities.buttons, LgalButton))
