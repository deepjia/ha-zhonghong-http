"""Common device identity, discovery and control mappings."""

import math

from homeassistant.components.climate import HVACMode
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN

PARALLEL_UPDATES = 0
MODES = {HVACMode.COOL: 1, HVACMode.DRY: 2, HVACMode.FAN_ONLY: 4, HVACMode.HEAT: 8}
MODE_NAMES = {v: k for k, v in MODES.items()} | {5: HVACMode.DRY}
FANS = {"auto": 0, "high": 1, "medium": 2, "low": 4, "silent": 6}
FAN_NAMES = {v: k for k, v in FANS.items()}


def setup_units(entry, async_add_entities, *kinds):
    coordinator = entry.runtime_data
    known = set()

    def discover():
        new = coordinator.data.keys() - known
        if new:
            known.update(new)
            async_add_entities(
                [
                    kind(coordinator, entry, coordinator.data[key])
                    for key in sorted(new)
                    for kind in kinds
                ]
            )

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


class UnitEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    suffix = ""

    def __init__(self, coordinator, entry, unit):
        super().__init__(coordinator)
        self.key = unit.key
        identifier = f"{entry.entry_id}_{unit.key}"
        self._attr_unique_id = identifier + self.suffix
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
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

    def _mode(self, mode):
        if mode == HVACMode.OFF:
            return {"on": 0}
        if mode not in MODES:
            raise ServiceValidationError("Unsupported mode")
        return {"on": 1, "mode": MODES[mode]}

    def _temperature(self, value):
        value = float(value)
        if not math.isfinite(value) or not 18 <= value <= 30:
            raise ServiceValidationError("Expected 18–30 °C")
        return {"tempSet": math.floor(value + 0.5)}

    async def _set_fan(self, fan_mode):
        if fan_mode not in FANS:
            raise ServiceValidationError("Unsupported fan mode")
        await self.coordinator.command(self.key, {"fan": FANS[fan_mode]})
