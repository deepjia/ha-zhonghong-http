"""ZhongHong HTTP for Home Assistant."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .gateway import AuthError, Gateway, GatewayError
from .interlock import ModeConflict
from .settings import LIMITS

DOMAIN = "zhonghong_http"
PLATFORMS = [Platform.CLIMATE, Platform.SENSOR, Platform.SELECT, Platform.NUMBER]


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=5),
            always_update=True,
        )
        self.options = {k: entry.options.get(k, v[0]) for k, v in LIMITS.items()}
        self.options["sync_modes"] = entry.options.get("sync_modes", True)
        self.gateway = Gateway(
            sync_modes=self.options["sync_modes"],
            **entry.data,
            gap_ms=self.options["gap_ms"],
            discovery_minutes=self.options["discovery_minutes"],
        )
        self.consecutive_failures = 0
        self._commands = 0
        self._idle = asyncio.Event()
        self._idle.set()
        self.pending = {}
        self._fast_until = 0.0

    def _accept(self, state):
        self.consecutive_failures = 0
        # Only confirmed commands extend the window, never background reads.
        if self.hass.loop.time() < self._fast_until:
            self.update_interval = timedelta(seconds=1)
            return state
        active = any(u.on for u in state.values())
        self.update_interval = timedelta(
            seconds=self.options["active_seconds" if active else "idle_seconds"]
        )
        return state

    async def _async_update_data(self):
        # Don't start a background snapshot ahead of waiting commands.
        while self._commands:
            await self._idle.wait()
        try:
            return self._accept(await self.gateway.read())
        except AuthError as exc:
            self._fast_until = 0.0
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except GatewayError as exc:
            self._fast_until = 0.0
            self.consecutive_failures += 1
            delay = min(60, 5 * 2 ** min(4, self.consecutive_failures - 1))
            self.update_interval = timedelta(seconds=delay)
            if not self.last_update_success:
                self.async_update_listeners()
            raise UpdateFailed(str(exc), retry_after=delay) from exc

    async def command(self, key, patch):
        if key not in self.pending:
            self._commands += 1
            self._idle.clear()
            task = self.config_entry.async_create_task(
                self.hass, self._flush(key), name="ZhongHong batch", eager_start=False
            )
            self.pending[key] = ({}, task)
        changes, task = self.pending[key]
        changes.update(patch)
        await asyncio.shield(task)

    async def _flush(self, key):
        try:
            await self._execute(key)
        finally:
            self._commands -= 1
            if not self._commands:
                self._idle.set()

    async def _execute(self, key):
        deadline = asyncio.get_running_loop().time() + 18
        await asyncio.sleep(0.32)
        changes, _ = self.pending.pop(key)
        try:
            state = await self.gateway.apply(key, changes, deadline)
        except ModeConflict as exc:
            self.hass.async_create_task(self.async_request_refresh())
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="mode_conflict",
                translation_placeholders={"detail": str(exc)},
            ) from exc
        except GatewayError as exc:
            self._fast_until = 0.0
            self.hass.async_create_task(self.async_request_refresh())
            raise HomeAssistantError(str(exc)) from exc
        self._fast_until = self.hass.loop.time() + self.options["fast_seconds"]
        self.async_set_updated_data(self._accept(state))


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
