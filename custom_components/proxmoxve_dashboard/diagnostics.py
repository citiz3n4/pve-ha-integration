"""Diagnostics: what the generator found and what it did."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .manager import collect_items


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry) -> dict[str, Any]:
    """Return the entry settings, the last run and the devices it can see."""
    manager = entry.runtime_data
    items = collect_items(hass, manager.proxmox_entry_id)
    return {
        "entry": {"data": dict(entry.data), "options": dict(entry.options)},
        "last_result": manager.last_result,
        "devices": [
            {
                "kind": i.kind,
                "key": i.key,
                "name": i.default_name,
                "entities": {f"{dom}:{key}": ent for (dom, key), ent in i.entities.items()},
            }
            for i in items
        ],
    }
