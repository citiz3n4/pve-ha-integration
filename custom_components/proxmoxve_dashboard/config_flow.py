"""Config and options flow for the Proxmox VE Dashboard."""

from __future__ import annotations

from typing import Any

try:  # Home Assistant versions that replaced voluptuous
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    IconSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_FILENAME,
    CONF_PROXMOX_ENTRY,
    CONF_TITLE,
    CONF_URL_PATH,
    DEFAULT_FILENAME,
    DEFAULT_URL_PATH,
    DEFAULT_SETTINGS,
    DEFAULT_TITLE,
    DOMAIN,
    FILENAME_RE,
    URL_PATH_RE,
    OPT_OVERRIDES,
    OPT_SETTINGS,
    PROXMOX_DOMAIN,
    SET_HOURS,
    SET_INCLUDE_STORAGES,
    SET_INCLUDE_VMS,
    SET_USERS,
)
from .manager import collect_items


class ProxmoxDashboardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick the Proxmox VE entry to build a dashboard for."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entries = self.hass.config_entries.async_entries(PROXMOX_DOMAIN)
        if not entries:
            return self.async_abort(reason="no_proxmox")

        errors: dict[str, str] = {}
        if user_input is not None:
            if not FILENAME_RE.match(user_input[CONF_FILENAME]):
                errors[CONF_FILENAME] = "invalid_filename"
            elif not URL_PATH_RE.match(user_input[CONF_URL_PATH]):
                errors[CONF_URL_PATH] = "invalid_url_path"
            else:
                await self.async_set_unique_id(user_input[CONF_PROXMOX_ENTRY])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{user_input[CONF_TITLE]} dashboard", data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_PROXMOX_ENTRY): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=e.entry_id, label=e.title)
                            for e in entries
                        ]
                    )
                ),
                vol.Required(CONF_TITLE, default=DEFAULT_TITLE): TextSelector(),
                vol.Required(CONF_FILENAME, default=DEFAULT_FILENAME): TextSelector(),
                vol.Required(CONF_URL_PATH, default=DEFAULT_URL_PATH): TextSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ProxmoxDashboardOptionsFlow()


class ProxmoxDashboardOptionsFlow(OptionsFlow):
    """Edit names/icons of containers, VMs, storages and dashboard settings."""

    _item_key: str

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["items", "settings"])

    def _items(self):
        return collect_items(self.hass, self.config_entry.data[CONF_PROXMOX_ENTRY])

    async def async_step_items(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose which device to rename."""
        if user_input is not None:
            self._item_key = user_input["item"]
            return await self.async_step_edit()

        overrides = self.config_entry.options.get(OPT_OVERRIDES, {})
        options = [
            SelectOptionDict(
                value=i.key,
                label=f"{i.kind}: {overrides.get(i.key, {}).get('name') or i.default_name}",
            )
            for i in sorted(self._items(), key=lambda i: (i.kind, i.default_name.casefold()))
            if i.kind != "node"
        ]
        if not options:
            return self.async_abort(reason="no_items")
        schema = vol.Schema(
            {vol.Required("item"): SelectSelector(SelectSelectorConfig(options=options))}
        )
        return self.async_show_form(step_id="items", data_schema=schema)

    async def async_step_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit name and icon. Empty fields mean 'use the default'."""
        item = next((i for i in self._items() if i.key == self._item_key), None)
        if item is None:
            return self.async_abort(reason="no_items")

        overrides = dict(self.config_entry.options.get(OPT_OVERRIDES, {}))
        if user_input is not None:
            override = {
                k: v.strip()
                for k in ("name", "icon")
                if (v := user_input.get(k)) and v.strip()
            }
            if override:
                overrides[self._item_key] = override
            else:
                overrides.pop(self._item_key, None)
            return self.async_create_entry(
                data={**self.config_entry.options, OPT_OVERRIDES: overrides}
            )

        current = overrides.get(self._item_key, {})
        schema = vol.Schema(
            {
                vol.Optional("name"): TextSelector(),
                vol.Optional("icon"): IconSelector(),
            }
        )
        return self.async_show_form(
            step_id="edit",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            description_placeholders={
                "default_name": item.default_name,
                "default_icon": item.default_icon,
            },
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """General dashboard settings."""
        current = {**DEFAULT_SETTINGS, **self.config_entry.options.get(OPT_SETTINGS, {})}
        if user_input is not None:
            settings = {
                SET_INCLUDE_VMS: user_input[SET_INCLUDE_VMS],
                SET_INCLUDE_STORAGES: user_input[SET_INCLUDE_STORAGES],
                SET_HOURS: int(user_input[SET_HOURS]),
                SET_USERS: [u.strip() for u in user_input.get(SET_USERS, []) if u.strip()],
            }
            return self.async_create_entry(
                data={**self.config_entry.options, OPT_SETTINGS: settings}
            )

        schema = vol.Schema(
            {
                vol.Required(SET_INCLUDE_STORAGES, default=current[SET_INCLUDE_STORAGES]): bool,
                vol.Required(SET_INCLUDE_VMS, default=current[SET_INCLUDE_VMS]): bool,
                vol.Required(SET_HOURS, default=current[SET_HOURS]): NumberSelector(
                    NumberSelectorConfig(
                        min=1, max=720, step=1, mode=NumberSelectorMode.BOX
                    )
                ),
                vol.Optional(
                    SET_USERS, description={"suggested_value": current[SET_USERS]}
                ): TextSelector(TextSelectorConfig(multiple=True)),
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)
