"""One climate entity per indoor unit."""

import math
from typing import ClassVar

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN

PARALLEL_UPDATES = 0
MODES = {HVACMode.COOL: 1, HVACMode.DRY: 2, HVACMode.FAN_ONLY: 4, HVACMode.HEAT: 8}
MODE_NAMES = {v: k for k, v in MODES.items()} | {5: HVACMode.DRY}
FANS = {"auto": 0, "high": 1, "medium": 2, "low": 4, "silent": 6}
FAN_NAMES = {v: k for k, v in FANS.items()}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()

    def discover():
        new = coordinator.data.keys() - known
        if new:
            known.update(new)
            async_add_entities(
                [
                    IndoorUnit(coordinator, entry, coordinator.data[key])
                    for key in sorted(new)
                ]
            )

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


class IndoorUnit(CoordinatorEntity, ClimateEntity):
    _attr_has_entity_name = True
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

    def __init__(self, coordinator, entry, unit):
        super().__init__(coordinator)
        self.key = unit.key
        self._attr_unique_id = f"{entry.entry_id}_{unit.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=unit.name,
            manufacturer="ZhongHong",
            model="VRF Indoor Unit",
        )

    @property
    def available(self):
        return super().available and self.key in self.coordinator.data

    @property
    def unit(self):
        return self.coordinator.data.get(self.key)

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

    def _mode(self, mode):
        if mode == HVACMode.OFF:
            return {"on": 0}
        if mode not in MODES:
            raise ServiceValidationError("Unsupported mode")
        return {"on": 1, "mode": MODES[mode]}

    async def async_set_temperature(self, **kwargs):
        value = float(kwargs[ATTR_TEMPERATURE])
        if not math.isfinite(value) or not 18 <= value <= 30:
            raise ServiceValidationError("Expected 18–30 °C")
        patch = {"tempSet": math.floor(value + 0.5)}
        if kwargs.get("hvac_mode") is not None:
            patch.update(self._mode(kwargs["hvac_mode"]))
        await self.coordinator.command(self.key, patch)

    async def async_set_hvac_mode(self, hvac_mode):
        await self.coordinator.command(self.key, self._mode(hvac_mode))

    async def async_set_fan_mode(self, fan_mode):
        if fan_mode not in FANS:
            raise ServiceValidationError("Unsupported fan mode")
        await self.coordinator.command(self.key, {"fan": FANS[fan_mode]})

    async def async_turn_on(self):
        await self.coordinator.command(self.key, {"on": 1})

    async def async_turn_off(self):
        await self.coordinator.command(self.key, {"on": 0})
