"""Auto-generated Proxmox VE dashboard."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .manager import DashboardManager

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DashboardConfigEntry = ConfigEntry[DashboardManager]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the regenerate service."""

    async def _regenerate(call: ServiceCall) -> None:
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            await entry.runtime_data.async_generate()

    hass.services.async_register(DOMAIN, "regenerate", _regenerate)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DashboardConfigEntry) -> bool:
    """Set up the dashboard generator for one Proxmox VE entry."""
    manager = DashboardManager(hass, entry)
    entry.runtime_data = manager

    entry.async_on_unload(manager.async_start())
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    # Generate once Home Assistant (and the Proxmox integration) is up.
    entry.async_on_unload(async_at_started(hass, manager.async_schedule))
    return True


async def _options_updated(hass: HomeAssistant, entry: DashboardConfigEntry) -> None:
    entry.runtime_data.async_schedule()


async def async_unload_entry(hass: HomeAssistant, entry: DashboardConfigEntry) -> bool:
    """Unload a config entry."""
    return True
