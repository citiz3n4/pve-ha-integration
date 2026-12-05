"""Constants for the Proxmox VE Dashboard integration."""

import re

DOMAIN = "proxmoxve_dashboard"
PROXMOX_DOMAIN = "proxmoxve"

CONF_PROXMOX_ENTRY = "proxmox_entry"
CONF_TITLE = "title"
CONF_FILENAME = "filename"
CONF_URL_PATH = "url_path"

OPT_SETTINGS = "settings"
OPT_OVERRIDES = "overrides"

SET_INCLUDE_VMS = "include_vms"
SET_INCLUDE_STORAGES = "include_storages"
SET_HOURS = "hours_to_show"
SET_USERS = "visible_users"

DEFAULT_SETTINGS = {
    SET_INCLUDE_VMS: False,
    SET_INCLUDE_STORAGES: True,
    SET_HOURS: 24,
    SET_USERS: [],
}

DEFAULT_TITLE = "Proxmox"
DEFAULT_FILENAME = "proxmox.yaml"
DEFAULT_URL_PATH = "proxmox-dashboard"
DASHBOARD_ICON = "mdi:server"
# lovelace requires a dash in the URL path
URL_PATH_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)+$")
FILENAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.ya?ml$")
DEBOUNCE_SECONDS = 5
