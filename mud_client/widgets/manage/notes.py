from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Button, Label, TextArea


class NotesPane(Widget):
    DEFAULT_CSS = """
    NotesPane { height: 1fr; layout: vertical; padding: 1 1 0 1; }
    NotesPane > Label    { color: $text-muted; height: 1; margin-bottom: 1; }
    NotesPane > TextArea { height: 1fr; }
    NotesPane > .btn-row { height: 3; padding: 0 0; }
    NotesPane Button     { margin: 0 1; min-width: 10; }
    """

    def compose(self) -> ComposeResult:
        yield Label("Jot down quests, maps, important NPCs, tips…")
        yield TextArea(id="notes-area")
        with Horizontal(classes="btn-row"):
            yield Button("Save",  id="notes-save",  variant="success")
            yield Button("Clear", id="notes-clear", variant="warning")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "notes-save":
            text = self.query_one("#notes-area", TextArea).text
            self.app._save_notes(text)  # type: ignore[attr-defined]
        elif event.button.id == "notes-clear":
            self.query_one("#notes-area", TextArea).clear()
