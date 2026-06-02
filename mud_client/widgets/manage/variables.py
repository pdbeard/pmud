from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Button, DataTable


class VariableManager(Widget):
    DEFAULT_CSS = """
    VariableManager { height: 1fr; layout: vertical; }
    VariableManager > DataTable { height: 1fr; }
    VariableManager > .btn-row  { height: 3; padding: 0 1; }
    VariableManager Button      { margin: 0 1; min-width: 10; }
    """

    def compose(self) -> ComposeResult:
        yield DataTable(id="var-table", cursor_type="row", zebra_stripes=True)
        with Horizontal(classes="btn-row"):
            yield Button("Add",    id="var-add", variant="success")
            yield Button("Edit",   id="var-edit")
            yield Button("Delete", id="var-del", variant="error")

    def on_mount(self) -> None:
        t = self.query_one("#var-table", DataTable)
        t.add_columns("Variable", "Value", "Description")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#var-table", DataTable)
        if event.button.id == "var-add":
            self.app.notify("Add variable — not yet wired up", timeout=2)
        elif event.button.id == "var-edit":
            if t.cursor_row is not None:
                self.app.notify(f"Edit row {t.cursor_row} — not yet wired up", timeout=2)
        elif event.button.id == "var-del":
            if t.row_count > 0 and t.cursor_row is not None:
                t.remove_row(t.get_row_at(t.cursor_row))
