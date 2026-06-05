from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, DataTable, Input, Label, Select

from rich.text import Text

from mud_client.aliases import Alias, AliasStore
from textual.widgets._data_table import RowDoesNotExist

_CATEGORIES = ["general", "combat", "movement", "social", "admin"]


class AliasEditScreen(ModalScreen[Alias | None]):
    """Modal form for adding or editing a single alias."""

    DEFAULT_CSS = """
    AliasEditScreen {
        align: center middle;
    }
    AliasEditScreen > Grid {
        grid-size: 2;
        grid-rows: auto auto auto auto auto;
        grid-gutter: 1 2;
        padding: 1 2;
        width: 60;
        height: auto;
        border: thick $primary;
        background: $surface;
    }
    AliasEditScreen Label  { height: 1; padding: 0 1; }
    AliasEditScreen Input  { column-span: 1; }
    AliasEditScreen Select { column-span: 1; }
    AliasEditScreen .btn-row {
        column-span: 2;
        height: 3;
        align: right middle;
    }
    AliasEditScreen Button { margin: 0 1; min-width: 10; }
    """

    def __init__(self, alias: Alias | None = None) -> None:
        super().__init__()
        self._alias = alias

    def compose(self) -> ComposeResult:
        existing = self._alias
        with Grid():
            yield Label("Alias")
            yield Input(
                value=existing.name if existing else "",
                placeholder="e.g. k",
                id="edit-name",
            )
            yield Label("Expands To")
            yield Input(
                value=existing.expansion if existing else "",
                placeholder="e.g. kill @target",
                id="edit-expansion",
            )
            yield Label("Category")
            yield Select(
                [(c, c) for c in _CATEGORIES],
                value=(existing.category if existing else "general"),
                id="edit-category",
            )
            with Horizontal(classes="btn-row"):
                yield Button("Save",   id="edit-save",   variant="success")
                yield Button("Cancel", id="edit-cancel", variant="default")

    def on_mount(self) -> None:
        self.query_one("#edit-name", Input).focus()

    @on(Button.Pressed, "#edit-save")
    def _save(self) -> None:
        name      = self.query_one("#edit-name", Input).value.strip()
        expansion = self.query_one("#edit-expansion", Input).value.strip()
        category  = str(self.query_one("#edit-category", Select).value)
        if not name or not expansion:
            self.app.notify("Name and expansion are required.", severity="warning", timeout=2)
            return
        self.dismiss(Alias(name=name, expansion=expansion, category=category))

    @on(Button.Pressed, "#edit-cancel")
    def _cancel(self) -> None:
        self.dismiss(None)


class AliasManager(Widget):
    DEFAULT_CSS = """
    AliasManager { height: 1fr; layout: vertical; }
    AliasManager > DataTable { height: 1fr; }
    AliasManager > .btn-row  { height: 3; padding: 0 1; }
    AliasManager Button      { margin: 0 1; min-width: 10; }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._sort_column: str = "name"
        self._sort_reverse: bool = False

    def _store(self) -> AliasStore:
        return self.app._aliases  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield DataTable(id="alias-table", cursor_type="row", zebra_stripes=True)
        with Horizontal(classes="btn-row"):
            yield Button("Add",    id="alias-add",  variant="success")
            yield Button("Edit",   id="alias-edit")
            yield Button("Delete", id="alias-del",  variant="error")

    def on_mount(self) -> None:
        t = self.query_one("#alias-table", DataTable)
        t.add_column("Alias ▲",    key="name")
        t.add_column("Expands To", key="expansion")
        t.add_column("Category",   key="category")
        self._reload_table()

    @on(DataTable.HeaderSelected, "#alias-table")
    def _on_header_selected(self, event: DataTable.HeaderSelected) -> None:
        col = event.column_key.value
        if col == self._sort_column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_column = col
            self._sort_reverse = False
        t = self.query_one("#alias-table", DataTable)
        t.sort(col, reverse=self._sort_reverse)
        self._update_header_labels(t)

    _COLUMN_LABELS = {"name": "Alias", "expansion": "Expands To", "category": "Category"}

    def _update_header_labels(self, t: DataTable) -> None:
        arrow = "▼" if self._sort_reverse else "▲"
        for key, base in self._COLUMN_LABELS.items():
            label = f"{base} {arrow}" if key == self._sort_column else base
            t.columns[key].label = Text(label)
        t.refresh()

    def _reload_table(self) -> None:
        t = self.query_one("#alias-table", DataTable)
        t.clear()
        for alias in self._store().get_all():
            t.add_row(alias.name, alias.expansion, alias.category, key=alias.name)
        t.sort(self._sort_column, reverse=self._sort_reverse)

    @on(Button.Pressed, "#alias-add")
    def _on_add(self, event: Button.Pressed) -> None:
        event.stop()
        self.app.push_screen(AliasEditScreen(), self._handle_add_result)

    def _handle_add_result(self, alias: Alias | None) -> None:
        if alias is None:
            return
        self._store().add(alias)
        t = self.query_one("#alias-table", DataTable)
        try:
            t.get_row(alias.name)  # raises if missing
            t.update_cell(alias.name, "name",      alias.name)
            t.update_cell(alias.name, "expansion", alias.expansion)
            t.update_cell(alias.name, "category",  alias.category)
        except RowDoesNotExist:
            t.add_row(alias.name, alias.expansion, alias.category, key=alias.name)

    @on(Button.Pressed, "#alias-edit")
    def _on_edit(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#alias-table", DataTable)
        if t.cursor_row is None or t.row_count == 0:
            return
        row_key = t.coordinate_to_cell_key(t.cursor_coordinate).row_key
        existing = Alias(
            name=str(t.get_cell(row_key, "name")),
            expansion=str(t.get_cell(row_key, "expansion")),
            category=str(t.get_cell(row_key, "category")),
        )
        self.app.push_screen(AliasEditScreen(existing), self._handle_edit_result)

    def _handle_edit_result(self, alias: Alias | None) -> None:
        if alias is None:
            return
        self._store().add(alias)  # add() overwrites by name
        t = self.query_one("#alias-table", DataTable)
        try:
            t.update_cell(alias.name, "name",      alias.name)
            t.update_cell(alias.name, "expansion", alias.expansion)
            t.update_cell(alias.name, "category",  alias.category)
        except Exception:
            self._reload_table()

    @on(Button.Pressed, "#alias-del")
    def _on_delete(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#alias-table", DataTable)
        if t.row_count == 0 or t.cursor_row is None:
            return
        row_key = t.coordinate_to_cell_key(t.cursor_coordinate).row_key
        alias_name = str(t.get_cell(row_key, "name"))
        self._store().remove(alias_name)
        t.remove_row(row_key)
