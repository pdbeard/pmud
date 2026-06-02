from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Button, DataTable

from mud_client.demo import MOCK_TRIGGERS


class TriggerManager(Widget):
    DEFAULT_CSS = """
    TriggerManager { height: 1fr; layout: vertical; }
    TriggerManager > DataTable { height: 1fr; }
    TriggerManager > .btn-row  { height: 3; padding: 0 1; }
    TriggerManager Button      { margin: 0 1; min-width: 10; }
    """

    def compose(self) -> ComposeResult:
        yield DataTable(id="trigger-table", cursor_type="row", zebra_stripes=True)
        with Horizontal(classes="btn-row"):
            yield Button("Add",    id="trigger-add",  variant="success")
            yield Button("Edit",   id="trigger-edit")
            yield Button("Delete", id="trigger-del",  variant="error")

    def on_mount(self) -> None:
        t = self.query_one("#trigger-table", DataTable)
        t.add_columns("Pattern", "Routes To", "Description", "Gag")
        for pattern, routes_to, desc, gag in MOCK_TRIGGERS:
            t.add_row(pattern, routes_to, desc, "yes" if gag else "")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#trigger-table", DataTable)
        if event.button.id == "trigger-add":
            self.app.notify("Add trigger — not yet wired up", timeout=2)
        elif event.button.id == "trigger-edit":
            if t.cursor_row is not None:
                self.app.notify(f"Edit row {t.cursor_row} — not yet wired up", timeout=2)
        elif event.button.id == "trigger-del":
            if t.row_count > 0 and t.cursor_row is not None:
                t.remove_row(t.get_row_at(t.cursor_row))
