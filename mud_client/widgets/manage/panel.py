from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label, TabbedContent, TabPane

from mud_client.widgets.manage.aliases import AliasManager
from mud_client.widgets.manage.triggers_ui import TriggerManager
from mud_client.widgets.manage.variables import VariableManager


class SectionHeader(Label):
    DEFAULT_CSS = """
    SectionHeader {
        background: $panel; color: $text-muted;
        padding: 0 1; height: 1; width: 100%; text-style: bold;
    }
    """


class ManagePanel(Widget):
    DEFAULT_CSS = """
    ManagePanel { height: 100%; layout: vertical; border: round $primary-darken-2; }
    ManagePanel > SectionHeader { dock: top; }
    """

    def compose(self) -> ComposeResult:
        yield SectionHeader("  Configuration Manager")
        with TabbedContent("Aliases", "Triggers", "Variables", id="manage-tabs"):
            with TabPane("Aliases"):
                yield AliasManager()
            with TabPane("Triggers"):
                yield TriggerManager()
            with TabPane("Variables"):
                yield VariableManager()
