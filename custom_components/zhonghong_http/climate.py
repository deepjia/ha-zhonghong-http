"""One climate entity per indoor unit."""

from typing import ClassVar

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from .unit import FAN_NAMES, FANS, MODE_NAMES, MODES, UnitEntity, setup_units

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    setup_units(entry, async_add_entities, IndoorUnit)


class IndoorUnit(UnitEntity, ClimateEntity):
    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = 18
    _attr_max_temp = 30
    _attr_hvac_modes: ClassVar = [HVACMode.OFF, *MODES]
    _attr_fan_modes: ClassVar = list(FANS)
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    @property
    def icon(self) -> str:
        """Show the off icon only when the gateway reports a powered-off unit."""
        return "mdi:hvac-off" if self.unit and not self.unit.on else "mdi:hvac"

    @property
    def native_current_temperature(self):
        return self.unit.room if self.unit else None

    @property
    def native_target_temperature(self):
        return self.unit.tempSet if self.unit else None

    @property
    def hvac_mode(self):
        if not self.unit:
            return None
        return MODE_NAMES.get(self.unit.mode) if self.unit.on else HVACMode.OFF

    @property
    def fan_mode(self):
        return FAN_NAMES.get(self.unit.fan) if self.unit else None

    @property
    def extra_state_attributes(self):
        return {
            "unit_address": self.key,
            "alarm_code": self.unit.alarm if self.unit else None,
        }

    async def async_set_temperature(self, **kwargs):
        patch = self._temperature(kwargs[ATTR_TEMPERATURE])
        if kwargs.get("hvac_mode") is not None:
            patch.update(self._mode(kwargs["hvac_mode"]))
        await self.coordinator.command(self.key, patch)

    async def async_set_hvac_mode(self, hvac_mode):
        await self.coordinator.command(self.key, self._mode(hvac_mode))

    async def async_set_fan_mode(self, fan_mode):
        await self._set_fan(fan_mode)

    async def async_turn_on(self):
        await self.coordinator.command(self.key, {"on": 1})

    async def async_turn_off(self):
        await self.coordinator.command(self.key, {"on": 0})
