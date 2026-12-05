"""Register the generated YAML dashboard in Home Assistant at runtime.

Home Assistant only reads YAML dashboards from configuration.yaml at startup.
To avoid that manual step, the dashboard is registered the same way lovelace
does it, using the same objects. This relies on lovelace internals, so every
call is guarded: on failure the caller falls back to a Repairs notice that
shows the configuration.yaml lines.
"""

from __future__ import annotations

import logging
import os
from typing import Literal

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

Status = Literal["created", "existing"]


def _lovelace_data(hass: HomeAssistant):
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
    except ImportError:
        return None
    return hass.data.get(LOVELACE_DATA)


def _declared_in_yaml(data, filename: str) -> bool:
    """True if configuration.yaml already declares a dashboard on this file."""
    yaml_dashboards = getattr(data, "yaml_dashboards", None)
    if not isinstance(yaml_dashboards, dict):
        return False
    wanted = os.path.normpath(os.path.join("dashboards", filename))
    return any(
        os.path.normpath(str(conf.get("filename", ""))) == wanted
        for conf in yaml_dashboards.values()
        if isinstance(conf, dict)
    )


def async_register_dashboard(
    hass: HomeAssistant, url_path: str, title: str, icon: str, filename: str
) -> Status | None:
    """Add the dashboard to the sidebar.

    Returns "created" when registered here, "existing" when it was already
    declared (e.g. by hand in configuration.yaml), None when it failed.
    """
    data = _lovelace_data(hass)
    if data is None:
        _LOGGER.debug("lovelace data not available, cannot register dashboard")
        return None
    if _declared_in_yaml(data, filename) or url_path in data.dashboards:
        return "existing"

    try:
        from homeassistant.components import frontend
        from homeassistant.components.lovelace import dashboard as ll_dashboard

        config = {
            "mode": "yaml",
            "filename": f"dashboards/{filename}",
            "title": title,
            "icon": icon,
            "show_in_sidebar": True,
            "require_admin": False,
        }
        data.dashboards[url_path] = ll_dashboard.LovelaceYAML(hass, url_path, config)
        frontend.async_register_built_in_panel(
            hass,
            "lovelace",
            frontend_url_path=url_path,
            require_admin=False,
            show_in_sidebar=True,
            sidebar_title=title,
            sidebar_icon=icon,
            config={"mode": "yaml"},
            update=False,
        )
    except Exception:  # noqa: BLE001 - internals may change between versions
        _LOGGER.exception("Could not register the dashboard %s automatically", url_path)
        data.dashboards.pop(url_path, None)
        return None
    return "created"


def async_unregister_dashboard(hass: HomeAssistant, url_path: str) -> None:
    """Remove a dashboard registered by async_register_dashboard."""
    data = _lovelace_data(hass)
    if data is not None:
        data.dashboards.pop(url_path, None)
    try:
        from homeassistant.components import frontend

        frontend.async_remove_panel(hass, url_path, warn_if_unknown=False)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Could not remove panel %s", url_path, exc_info=True)
