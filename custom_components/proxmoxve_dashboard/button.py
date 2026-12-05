"""Button to rebuild the dashboard from the UI."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .manager import DashboardManager


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the regenerate button."""
    async_add_entities([RegenerateButton(entry, entry.runtime_data)])


class RegenerateButton(ButtonEntity):
    """Rebuilds the dashboard file right now."""

    _attr_has_entity_name = True
    _attr_translation_key = "regenerate"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry, manager: DashboardManager) -> None:
        self._manager = manager
        self._attr_unique_id = f"{entry.entry_id}_regenerate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_press(self) -> None:
        await self._manager.async_generate()
