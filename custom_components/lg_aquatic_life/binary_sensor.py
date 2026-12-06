# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import LgalEntity, build_entities
from .readonly import read_only_binary_sensors


class LgalBinarySensor(LgalEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.coordinator, self.pump)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    rt = entry.runtime_data
    async_add_entities(build_entities(rt.coordinator, rt.device_type.entities.binary_sensors, LgalBinarySensor))
    if not rt.coordinator.control:  # read only: the switches as binary sensors
        async_add_entities(build_entities(rt.coordinator, read_only_binary_sensors(rt.device_type.entities), LgalBinarySensor))
