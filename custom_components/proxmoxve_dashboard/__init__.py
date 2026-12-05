"""Auto-generated Proxmox VE dashboard."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .manager import DashboardManager

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BUTTON]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DashboardConfigEntry = ConfigEntry[DashboardManager]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the regenerate service."""

    async def _regenerate(call: ServiceCall) -> dict:
        """Rebuild now and return what was found (handy to debug)."""
        return {
            "dashboards": [
                await entry.runtime_data.async_generate()
                for entry in hass.config_entries.async_loaded_entries(DOMAIN)
            ]
        }

    hass.services.async_register(
        DOMAIN, "regenerate", _regenerate, supports_response=SupportsResponse.OPTIONAL
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DashboardConfigEntry) -> bool:
    """Set up the dashboard generator for one Proxmox VE entry."""
    manager = DashboardManager(hass, entry)
    entry.runtime_data = manager

    entry.async_on_unload(manager.async_start())
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    # Generate once Home Assistant (and the Proxmox integration) is up.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if cancel_start := async_at_started(hass, manager.async_schedule):
        entry.async_on_unload(cancel_start)
    return True


async def _options_updated(hass: HomeAssistant, entry: DashboardConfigEntry) -> None:
    entry.runtime_data.async_schedule()


async def async_unload_entry(hass: HomeAssistant, entry: DashboardConfigEntry) -> bool:
    """Unload a config entry."""
    entry.runtime_data.async_unregister()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: DashboardConfigEntry) -> None:
    """Remove the repair issues of a deleted entry."""
    DashboardManager(hass, entry).async_remove_issues()
