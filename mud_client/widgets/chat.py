from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Label, TabbedContent, TabPane

from mud_client.widgets.game_log import MudLog
from mud_client.widgets.toolbar import CloseButton, SettingsButton


class ChatPanel(Widget):
    DEFAULT_CSS = """
    ChatPanel { border: round $success; height: 1fr; layout: vertical; }
    ChatPanel > .panel-header { height: 1; background: $panel; padding: 0 1; }
    ChatPanel > .panel-header > Label { width: 1fr; }
    ChatPanel MudLog { height: 1fr; }
    """

    def compose(self) -> ComposeResult:
        with Horizontal(classes="panel-header"):
            yield Label("Chat")
            yield SettingsButton("chat-area")
            yield CloseButton("chat-area")
        with TabbedContent("Global", "Local", "Tell", "Auction"):
            with TabPane("Global"):
                yield MudLog(id="chat-global")
            with TabPane("Local"):
                yield MudLog(id="chat-local")
            with TabPane("Tell"):
                yield MudLog(id="chat-tell")
            with TabPane("Auction"):
                yield MudLog(id="chat-auction")

    def append(self, tab_id: str, text: str) -> None:
        try:
            self.query_one(f"#{tab_id}", MudLog).write(text)
        except NoMatches:
            pass

    def append_ansi(self, tab_id: str, raw: str) -> None:
        try:
            self.query_one(f"#{tab_id}", MudLog).write_ansi(raw)
        except NoMatches:
            pass
