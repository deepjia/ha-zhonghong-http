"""Validate LAN access using read-only requests."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import DOMAIN
from .gateway import AuthError, Gateway, GatewayError, validate_host
from .settings import LIMITS


class ZhongHongFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return PollOptions()

    async def async_step_user(self, user_input=None):
        return await self._form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._form("reauth_confirm", user_input)

    async def _form(self, step, data):
        entry = None
        if step == "reconfigure":
            entry = self._get_reconfigure_entry()
        if step == "reauth_confirm":
            entry = self._get_reauth_entry()
        defaults = entry.data if entry else {}
        errors = {}
        if data is not None:
            data = dict(data)
            data.setdefault(CONF_PASSWORD, "")
            try:
                host = validate_host(data[CONF_HOST].strip())
                data[CONF_HOST] = host
                await self.async_set_unique_id(host)
                if not entry:
                    self._abort_if_unique_id_configured()
                elif any(
                    e.entry_id != entry.entry_id and e.unique_id == host
                    for e in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
                await Gateway(**data).read()
            except AuthError:
                errors["base"] = "invalid_auth"
            except GatewayError:
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_host"
            else:
                title = f"ZhongHong HTTP ({host})"
                if entry:
                    return self.async_update_reload_and_abort(
                        entry,
                        data=data,
                        unique_id=host,
                        title=title,
                        reason="reauth_successful"
                        if step == "reauth_confirm"
                        else "reconfigure_successful",
                    )
                return self.async_create_entry(title=title, data=data)
        values = data or defaults
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=values.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=values.get(CONF_PORT, 80)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Required(
                    CONF_USERNAME, default=values.get(CONF_USERNAME, "admin")
                ): str,
                vol.Optional(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)


class PollOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        schema = vol.Schema(
            {
                vol.Required(
                    k, default=self.config_entry.options.get(k, default)
                ): vol.All(vol.Coerce(int), vol.Range(min=low, max=high))
                for k, (default, low, high) in LIMITS.items()
            }
        )
        schema = schema.extend(
            {
                vol.Required(
                    "sync_modes",
                    default=self.config_entry.options.get("sync_modes", True),
                ): bool
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
