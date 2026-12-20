"""Writable setpoint on the indoor unit."""

from homeassistant.components.number import NumberDeviceClass, NumberEntity
from homeassistant.const import UnitOfTemperature

from .unit import UnitEntity, setup_units

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    setup_units(entry, async_add_entities, TargetTemperature)


class TargetTemperature(UnitEntity, NumberEntity):
    suffix = "_target_temperature"
    _attr_translation_key = "target_temperature"
    _attr_icon = "mdi:thermometer"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = 18
    _attr_native_max_value = 30
    _attr_native_step = 1

    @property
    def native_value(self):
        return self.unit.tempSet if self.unit else None

    async def async_set_native_value(self, value):
        await self.coordinator.command(self.key, self._temperature(value))
