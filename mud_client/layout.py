"""
Panel registry and layout preset system.

A PanelEntry describes a toggleable panel and the UI elements that travel
with it (resize handle, ViewBar button).  The container_id field links a
panel to the container that should auto-hide when all its children are gone.

A Preset names a set of leaf panels that should be visible.  Container
visibility is always derived automatically — never put container IDs in a
preset's visible_panels list.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PanelEntry:
    """All metadata the app needs to show/hide a panel correctly."""
    panel_id: str
    handle_id: str | None = None      # resize handle shown/hidden with the panel
    viewbar_id: str | None = None     # ViewBar button to dim when panel is hidden
    container_id: str | None = None   # parent container to auto-hide when empty


@dataclass
class Preset:
    name: str
    label: str
    visible_panels: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

# All panels the app knows about, keyed by widget DOM id.
# Containers (top-right) are also in the registry so they can have their
# handle and viewbar button updated when auto-hidden.
PANEL_REGISTRY: dict[str, PanelEntry] = {
    "map-panel": PanelEntry(
        panel_id="map-panel",
        handle_id="map-status-handle",
        viewbar_id="vb-map",
        container_id="top-right",
    ),
    "status-panel": PanelEntry(
        panel_id="status-panel",
        viewbar_id="vb-status",
        container_id="top-right",
    ),
    "top-right": PanelEntry(
        panel_id="top-right",
        handle_id="top-chat-handle",
        viewbar_id="vb-top",
        # top-right is a container; its children are derived by scanning
        # entries whose container_id == "top-right"
    ),
    "chat-area": PanelEntry(
        panel_id="chat-area",
        viewbar_id="vb-chat",
    ),
    "right-pane": PanelEntry(
        panel_id="right-pane",
        handle_id="main-handle",
    ),
}

# Panels that presets control directly.  Container visibility is always derived.
PRESET_PANELS = ["map-panel", "status-panel", "chat-area"]


def container_children(container_id: str) -> list[str]:
    """Return the panel_ids of all direct children of a container."""
    return [e.panel_id for e in PANEL_REGISTRY.values()
            if e.container_id == container_id]


# ---------------------------------------------------------------------------
# Built-in presets
# ---------------------------------------------------------------------------

DEFAULT_PRESETS: dict[str, Preset] = {
    "full": Preset(
        name="full",
        label="Full",
        visible_panels=["map-panel", "status-panel", "chat-area"],
    ),
    "no-map": Preset(
        name="no-map",
        label="No Map",
        visible_panels=["status-panel", "chat-area"],
    ),
    "chat-focus": Preset(
        name="chat-focus",
        label="Chat Focus",
        visible_panels=["chat-area"],
    ),
    "focus": Preset(
        name="focus",
        label="Focus",
        visible_panels=[],
    ),
}

PRESET_ORDER = ["full", "no-map", "chat-focus", "focus"]


def build_presets(user_presets: dict[str, list[str]] | None = None) -> dict[str, Preset]:
    """Merge user-defined presets over the built-in defaults."""
    presets = dict(DEFAULT_PRESETS)
    for name, panels in (user_presets or {}).items():
        presets[name] = Preset(name=name, label=name.replace("-", " ").title(),
                               visible_panels=panels)
    return presets
