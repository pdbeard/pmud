from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Label

from mud_client.demo import ASCII_MAP
from mud_client.widgets.toolbar import CloseButton, SettingsButton


class MapPanel(Widget):
    DEFAULT_CSS = """
    MapPanel { border: round $accent; height: 1fr; layout: vertical; }
    MapPanel > .panel-header { height: 1; background: $panel; padding: 0 1; }
    MapPanel > .panel-header > Label { width: 1fr; }
    MapPanel > #map-content { padding: 0 1; }
    """

    def compose(self) -> ComposeResult:
        with Horizontal(classes="panel-header"):
            yield Label("Map", id="map-title")
            yield SettingsButton("map-panel")
            yield CloseButton("map-panel")
        yield Label(ASCII_MAP, id="map-content", markup=True)

    def update_map(self, room: str) -> None:
        try:
            self.query_one("#map-title", Label).update(room)
        except NoMatches:
            pass
