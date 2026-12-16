"""Gateway diagnostics remain readable during an outage."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [Diagnostic(entry, key) for key in ("latency_ms", "failures", "last_success")]
    )


class Diagnostic(CoordinatorEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_translation_key = key
        # The timestamp and duration can change on every poll.
        self._attr_entity_registry_enabled_default = key not in (
            "last_success",
            "latency_ms",
        )
        self._attr_unique_id = f"{entry.entry_id}_gateway_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="ZhongHong",
            model="HTTP",
        )
        if key == "latency_ms":
            self._attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
            self._attr_device_class = SensorDeviceClass.DURATION
        if key == "last_success":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return getattr(self.coordinator.gateway, self._attr_translation_key)
