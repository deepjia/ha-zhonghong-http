"""Independent mode and fan controls for each indoor unit."""

from typing import ClassVar

from homeassistant.components.select import SelectEntity

from .unit import FAN_NAMES, MODE_NAMES, UnitEntity, setup_units

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    setup_units(entry, async_add_entities, Mode, FanSpeed)


class Mode(UnitEntity, SelectEntity):
    suffix = "_mode"
    _attr_translation_key = "mode"
    _attr_icon = "mdi:air-conditioner"
    _attr_options: ClassVar = ["off", "cool", "heat", "dry", "fan_only"]

    @property
    def current_option(self):
        if not self.unit:
            return None
        return MODE_NAMES.get(self.unit.mode) if self.unit.on else "off"

    async def async_select_option(self, option):
        await self.coordinator.command(self.key, self._mode(option))


class FanSpeed(UnitEntity, SelectEntity):
    suffix = "_fan"
    _attr_translation_key = "fan"
    _attr_icon = "mdi:fan"
    _attr_options: ClassVar = ["auto", "low", "medium", "high", "silent"]

    @property
    def current_option(self):
        return FAN_NAMES.get(self.unit.fan) if self.unit else None

    async def async_select_option(self, option):
        await self._set_fan(option)
