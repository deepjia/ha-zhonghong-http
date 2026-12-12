"""ZhongHong HTTP for Home Assistant."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .gateway import AuthError, Gateway, GatewayError

DOMAIN = "zhonghong_http"
PLATFORMS = [Platform.CLIMATE]


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=5),
            always_update=False,
        )
        self.gateway = Gateway(**entry.data)
        self.pending = {}

    async def _async_update_data(self):
        try:
            return await self.gateway.read()
        except AuthError as exc:
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except GatewayError as exc:
            raise UpdateFailed(str(exc)) from exc

    async def command(self, key, patch):
        if key not in self.pending:
            task = self.config_entry.async_create_task(
                self.hass, self._flush(key), name="ZhongHong batch", eager_start=False
            )
            self.pending[key] = ({}, task)
        changes, task = self.pending[key]
        changes.update(patch)
        await asyncio.shield(task)

    async def _flush(self, key):
        deadline = asyncio.get_running_loop().time() + 18
        await asyncio.sleep(0.32)
        changes, _ = self.pending.pop(key)
        try:
            state = await self.gateway.apply(key, changes, deadline)
        except GatewayError as exc:
            await self.async_request_refresh()
            raise HomeAssistantError(str(exc)) from exc
        self.async_set_updated_data(state)


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
