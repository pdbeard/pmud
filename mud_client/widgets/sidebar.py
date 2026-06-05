from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label, TabbedContent, TabPane

from mud_client.demo import PARTY
from mud_client.widgets.toolbar import SettingsButton


class AffectsPane(Widget):
    DEFAULT_CSS = "AffectsPane { height: 1fr; overflow-y: auto; }"

    def compose(self) -> ComposeResult:
        yield Label("  [dim]Waiting for data…[/]", markup=True, id="affects-placeholder")

    def update_affects(self, affects: list[tuple[str, str, str]]) -> None:
        self.remove_children()
        if not affects:
            self.mount(Label("  [dim]No active affects.[/]", markup=True))
            return
        for name, duration, modifier in affects:
            color = "green" if duration == "perm" else "yellow"
            line = f"  [bold]{name}[/]  [{color}]{duration}[/]"
            if modifier:
                line += f"  [dim]{modifier}[/]"
            self.mount(Label(line, markup=True))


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
        with TabbedContent("Affects", "Party"):
            with TabPane("Affects"):
                yield AffectsPane(id="affects-pane")
            with TabPane("Party"):
                yield PartyPane()
