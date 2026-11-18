"""Build the Proxmox dashboard (pure Python, no Home Assistant import).

Everything the dashboard looks like is in this file. Edit the ``_*_section``
functions to change the cards.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any


@dataclass
class Item:
    """One Proxmox device: node, container, VM or storage."""

    kind: str  # "node" | "container" | "vm" | "storage"
    key: str  # stable key, e.g. "container_105" or "storage_local-lvm"
    default_name: str
    default_icon: str
    # (domain, entity key) -> entity_id, e.g. ("sensor", "container_cpu")
    entities: dict[tuple[str, str], str] = field(default_factory=dict)


LABELS: dict[str, dict[str, str]] = {
    "en": {
        "nodes": "Server", "containers": "Containers", "vms": "Virtual machines",
        "disks": "Disks", "cpu": "CPU", "memory": "Memory",
        "cpu_history": "CPU usage", "memory_history": "Memory usage",
        "start": "Start", "stop": "Stop", "restart": "Restart",
        "shutdown": "Shut down", "snapshot_create": "Snapshot", "pause": "Pause",
        "resume": "Resume", "reset": "Reset", "reboot": "Reboot",
        "start_all": "Start all", "stop_all": "Stop all",
        "suspend_all": "Suspend all", "available": "Available", "used": "Used",
        "total": "Total", "updates": "Updates", "confirm": "Are you sure?",
    },
    "fr": {
        "nodes": "Serveur", "containers": "Conteneurs",
        "vms": "Machines virtuelles", "disks": "Disques", "cpu": "Processeur",
        "memory": "Mémoire", "cpu_history": "Utilisation du processeur",
        "memory_history": "Utilisation de la mémoire", "start": "Démarrer",
        "stop": "Arrêter", "restart": "Redémarrer", "shutdown": "Éteindre",
        "snapshot_create": "Instantané", "pause": "Pause", "resume": "Reprendre",
        "reset": "Réinitialiser", "reboot": "Redémarrer",
        "start_all": "Tout démarrer", "stop_all": "Tout arrêter",
        "suspend_all": "Tout suspendre", "available": "Disponible",
        "used": "Utilisé", "total": "Total", "updates": "Mises à jour",
        "confirm": "Confirmer ?",
    },
}

# (button key, needs confirmation)
NODE_ACTIONS = [
    ("reboot", True), ("shutdown", True), ("start_all", False),
    ("stop_all", True), ("suspend_all", True),
]
CONTAINER_ACTIONS = [
    ("start", False), ("stop", True), ("restart", True), ("snapshot_create", False),
]
VM_ACTIONS = [
    ("start", False), ("shutdown", True), ("restart", True), ("stop", True),
    ("pause", False), ("resume", False), ("reset", True),
    ("snapshot_create", False),
]


def slugify(text: str) -> str:
    """Return a lowercase, dash-separated slug."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


def _gauge(entity: str | None, name: str) -> dict[str, Any] | None:
    if not entity:
        return None
    return {
        "type": "gauge", "entity": entity, "name": name, "min": 0, "max": 100,
        "severity": {"green": 0, "yellow": 60, "red": 85},
    }


def _press(entity: str, confirm: str | None) -> dict[str, Any]:
    action: dict[str, Any] = {
        "action": "perform-action",
        "perform_action": "button.press",
        "target": {"entity_id": entity},
    }
    if confirm:
        action["confirmation"] = {"text": confirm}
    return action


def _action_tiles(
    item: Item, actions: list[tuple[str, bool]], labels: dict[str, str]
) -> list[dict[str, Any]]:
    tiles = []
    for key, confirm in actions:
        entity = item.entities.get(("button", key))
        if not entity:
            continue
        act = _press(entity, labels["confirm"] if confirm else None)
        tiles.append({
            "type": "tile", "entity": entity, "name": labels[key],
            "hide_state": True, "vertical": False,
            "tap_action": act, "icon_tap_action": act,
        })
    return tiles


def _heading(text: str, icon: str, span: int | None = None) -> dict[str, Any]:
    section: dict[str, Any] = {"type": "grid", "cards": [{
        "type": "heading", "heading": text, "heading_style": "title", "icon": icon,
    }]}
    if span:
        section["column_span"] = span
    return section


def _node_section(item: Item, name: str, icon: str, labels: dict[str, str]):
    heading: dict[str, Any] = {
        "type": "heading", "heading": name, "heading_style": "title", "icon": icon,
    }
    if status := item.entities.get(("binary_sensor", "status")):
        heading["badges"] = [{"type": "entity", "entity": status, "show_state": True}]
    cards: list[dict[str, Any]] = [heading]
    gauges = [g for g in (
        _gauge(item.entities.get(("sensor", "node_cpu")), labels["cpu"]),
        _gauge(item.entities.get(("sensor", "node_memory_percentage")), labels["memory"]),
    ) if g]
    if gauges:
        cards.append({"type": "horizontal-stack", "cards": gauges})
    if update := item.entities.get(("update", "node_update")):
        cards.append({"type": "tile", "entity": update, "name": labels["updates"]})
    if tiles := _action_tiles(item, NODE_ACTIONS, labels):
        cards.append({"type": "grid", "columns": 2, "square": False, "cards": tiles})
    return {"type": "grid", "column_span": 2, "cards": cards}


def _guest_section(
    item: Item, name: str, icon: str, hash_: str, labels: dict[str, str]
):
    """One container/VM: a Bubble Card button + its pop-up."""
    prefix = item.kind  # "container" or "vm"
    status = item.entities.get(("binary_sensor", "status"))
    cpu = item.entities.get(("sensor", f"{prefix}_cpu"))
    mem = item.entities.get(("sensor", f"{prefix}_memory_percentage"))

    button: dict[str, Any] = {
        "type": "custom:bubble-card",
        "card_type": "button",
        "button_type": "state" if status else "name",
        "name": name,
        "icon": icon,
        "show_state": True,
        "tap_action": {"action": "navigate", "navigation_path": hash_},
    }
    if status:
        button["entity"] = status
    subs = [
        {"entity": ent, "show_background": False, "show_icon": False,
         "show_state": True}
        for ent in (cpu, mem) if ent
    ]
    if subs:
        button["sub_button"] = subs

    popup: dict[str, Any] = {
        "type": "custom:bubble-card", "card_type": "pop-up",
        "hash": hash_, "name": name, "icon": icon,
    }
    if status:
        popup["entity"] = status
    stack: list[dict[str, Any]] = [popup]
    gauges = [g for g in (_gauge(cpu, labels["cpu"]), _gauge(mem, labels["memory"])) if g]
    if gauges:
        stack.append({"type": "horizontal-stack", "cards": gauges})
    actions = CONTAINER_ACTIONS if item.kind == "container" else VM_ACTIONS
    if tiles := _action_tiles(item, actions, labels):
        stack.append({"type": "grid", "columns": 2, "square": False, "cards": tiles})

    return {"type": "grid", "cards": [
        button, {"type": "vertical-stack", "cards": stack},
    ]}


def _storage_section(item: Item, name: str, icon: str, labels: dict[str, str]):
    heading: dict[str, Any] = {
        "type": "heading", "heading": name, "heading_style": "title", "icon": icon,
    }
    badges = [
        {"type": "entity", "entity": ent, "show_state": True}
        for key in ("storage_active", "storage_enabled", "storage_shared")
        if (ent := item.entities.get(("binary_sensor", key)))
    ]
    if badges:
        heading["badges"] = badges
    cards: list[dict[str, Any]] = [heading]
    if gauge := _gauge(
        item.entities.get(("sensor", "storage_used_percentage")), name
    ):
        cards.append(gauge)
    tiles = [
        {"type": "tile", "entity": ent, "name": labels[label], "vertical": True}
        for key, label in (
            ("storage_available", "available"), ("storage_used", "used"),
            ("storage_total", "total"),
        )
        if (ent := item.entities.get(("sensor", key)))
    ]
    if tiles:
        cards.append({"type": "grid", "columns": len(tiles), "square": False,
                      "cards": tiles})
    return {"type": "grid", "cards": cards}


def build_dashboard(
    items: list[Item],
    settings: dict[str, Any],
    overrides: dict[str, dict[str, str]],
    language: str = "en",
    title: str = "Proxmox",
) -> dict[str, Any]:
    """Return the full dashboard config as a dict."""
    labels = LABELS.get(language[:2].lower(), LABELS["en"])

    def name_of(item: Item) -> str:
        return overrides.get(item.key, {}).get("name") or item.default_name

    def icon_of(item: Item) -> str:
        return overrides.get(item.key, {}).get("icon") or item.default_icon

    def by_name(kind: str) -> list[Item]:
        return sorted(
            (i for i in items if i.kind == kind), key=lambda i: name_of(i).casefold()
        )

    nodes = by_name("node")
    containers = by_name("container")
    vms = by_name("vm") if settings.get("include_vms") else []
    storages = by_name("storage") if settings.get("include_storages", True) else []
    hours = int(settings.get("hours_to_show", 24))

    sections: list[dict[str, Any]] = []
    sections += [_node_section(n, name_of(n), icon_of(n), labels) for n in nodes]

    def history(heading: str, metric: str) -> dict[str, Any] | None:
        entities = []
        for item in (*nodes, *containers, *vms):
            prefix = "node" if item.kind == "node" else item.kind
            key = f"{prefix}_cpu" if metric == "cpu" else f"{prefix}_memory_percentage"
            if ent := item.entities.get(("sensor", key)):
                entities.append({"entity": ent, "name": name_of(item)})
        if not entities:
            return None
        return {"type": "history-graph", "title": heading,
                "hours_to_show": hours, "entities": entities}

    for heading, metric in ((labels["cpu_history"], "cpu"),
                            (labels["memory_history"], "memory")):
        if graph := history(heading, metric):
            sections.append({"type": "grid", "column_span": 2, "cards": [graph]})

    used_hashes: set[str] = set()

    def unique_hash(item: Item) -> str:
        base = f"#proxmox-{slugify(item.key)}"
        candidate, n = base, 2
        while candidate in used_hashes:
            candidate, n = f"{base}-{n}", n + 1
        used_hashes.add(candidate)
        return candidate

    if containers:
        sections.append(_heading(labels["containers"], "mdi:cube-outline", 4))
        sections += [
            _guest_section(c, name_of(c), icon_of(c), unique_hash(c), labels)
            for c in containers
        ]
    if vms:
        sections.append(_heading(labels["vms"], "mdi:monitor", 4))
        sections += [
            _guest_section(v, name_of(v), icon_of(v), unique_hash(v), labels)
            for v in vms
        ]
    if storages:
        sections.append(_heading(labels["disks"], "mdi:harddisk", 4))
        sections += [
            _storage_section(s, name_of(s), icon_of(s), labels) for s in storages
        ]

    view: dict[str, Any] = {
        "title": title, "path": "proxmox", "icon": "mdi:server",
        "type": "sections", "max_columns": 4, "sections": sections,
    }
    if users := settings.get("visible_users"):
        view["visible"] = [{"user": u} for u in users]
    return {"title": title, "views": [view]}
