from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label, TabbedContent, TabPane

from mud_client.demo import AFFECTS, PARTY
from mud_client.widgets.toolbar import CloseButton, SettingsButton


class AffectsPane(Widget):
    DEFAULT_CSS = "AffectsPane { height: 1fr; }"

    def compose(self) -> ComposeResult:
        for name, timer in AFFECTS:
            yield Label(f"  [bold]{name:<10}[/] {timer}", markup=True)


class PartyPane(Widget):
    DEFAULT_CSS = "PartyPane { height: 1fr; }"

    def compose(self) -> ComposeResult:
        for name, stats in PARTY:
            yield Label(f"  [bold]{name:<6}[/]  {stats}", markup=True)


class StatusPanel(Widget):
    DEFAULT_CSS = """
    StatusPanel { border: round $warning; height: 1fr; layout: vertical; }
    StatusPanel > .panel-header { height: 1; background: $panel; padding: 0 1; }
    StatusPanel > .panel-header > Label { width: 1fr; }
    """

    def compose(self) -> ComposeResult:
        with Horizontal(classes="panel-header"):
            yield Label("Status")
            yield SettingsButton("status-panel")
            yield CloseButton("status-panel")
        with TabbedContent("Affects", "Party"):
            with TabPane("Affects"):
                yield AffectsPane()
            with TabPane("Party"):
                yield PartyPane()
