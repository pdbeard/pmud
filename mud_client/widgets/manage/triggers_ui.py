from __future__ import annotations

import re

from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, DataTable, Input, Label, Switch

from mud_client.triggers import Trigger, TriggerEngine


class TriggerEditScreen(ModalScreen["Trigger | None"]):
    DEFAULT_CSS = """
    TriggerEditScreen { align: center middle; }
    TriggerEditScreen > Grid {
        grid-size: 2;
        grid-rows: auto auto auto auto auto auto auto auto;
        grid-gutter: 1 2;
        padding: 1 2;
        width: 72;
        height: auto;
        border: thick $primary;
        background: $surface;
    }
    TriggerEditScreen Label { height: 1; padding: 0 1; content-align: left middle; }
    TriggerEditScreen Input { column-span: 1; }
    TriggerEditScreen .switches {
        column-span: 2;
        height: 3;
        align: left middle;
    }
    TriggerEditScreen .sw-label { width: auto; padding: 0 1; content-align: left middle; }
    TriggerEditScreen Switch    { margin-right: 2; }
    TriggerEditScreen .btn-row  { column-span: 2; height: 3; align: right middle; }
    TriggerEditScreen Button    { margin: 0 1; min-width: 10; }
    """

    def __init__(self, trigger: Trigger | None = None) -> None:
        super().__init__()
        self._trigger = trigger

    def compose(self) -> ComposeResult:
        t = self._trigger
        with Grid():
            yield Label("Pattern")
            yield Input(
                value=t.pattern if t else "",
                placeholder=r"regex, e.g. \[Global\]",
                id="t-pattern",
            )
            yield Label("Group")
            yield Input(
                value=t.group if t else "default",
                placeholder="default",
                id="t-group",
            )
            yield Label("Send")
            yield Input(
                value=t.send or "" if t else "",
                placeholder="command to send when triggered",
                id="t-send",
            )
            yield Label("Rewrite")
            yield Input(
                value=t.rewrite or "" if t else "",
                placeholder="replacement text (regex substitution)",
                id="t-rewrite",
            )
            yield Label("Highlight")
            yield Input(
                value=t.highlight or "" if t else "",
                placeholder="Rich color name, e.g. bold red",
                id="t-highlight",
            )
            yield Label("Priority")
            yield Input(
                value=str(t.priority) if t else "50",
                placeholder="50",
                id="t-priority",
            )
            with Horizontal(classes="switches"):
                yield Label("Gag",              classes="sw-label")
                yield Switch(value=t.gag       if t else False, id="t-gag")
                yield Label("One-shot",         classes="sw-label")
                yield Switch(value=t.one_shot  if t else False, id="t-oneshot")
                yield Label("Case insensitive", classes="sw-label")
                yield Switch(value=bool(t.flags & re.IGNORECASE) if t else False, id="t-nocase")
                yield Label("Enabled",          classes="sw-label")
                yield Switch(value=t.enabled   if t else True,  id="t-enabled")
            with Horizontal(classes="btn-row"):
                yield Button("Save",   id="t-save",   variant="success")
                yield Button("Cancel", id="t-cancel", variant="default")

    def on_mount(self) -> None:
        self.query_one("#t-pattern", Input).focus()

    @on(Button.Pressed, "#t-save")
    def _save(self) -> None:
        pattern   = self.query_one("#t-pattern",  Input).value.strip()
        group     = self.query_one("#t-group",    Input).value.strip() or "default"
        send_val  = self.query_one("#t-send",     Input).value.strip() or None
        rewrite   = self.query_one("#t-rewrite",  Input).value.strip() or None
        highlight = self.query_one("#t-highlight",Input).value.strip() or None
        try:
            priority = int(self.query_one("#t-priority", Input).value.strip())
        except ValueError:
            priority = 50
        gag      = self.query_one("#t-gag",     Switch).value
        one_shot = self.query_one("#t-oneshot", Switch).value
        nocase   = self.query_one("#t-nocase",  Switch).value
        enabled  = self.query_one("#t-enabled", Switch).value
        flags    = re.IGNORECASE if nocase else 0

        if not pattern:
            self.app.notify("Pattern is required.", severity="warning", timeout=2)
            return
        try:
            re.compile(pattern, flags)
        except re.error as e:
            self.app.notify(f"Invalid pattern: {e}", severity="error", timeout=4)
            return

        extra = {"id": self._trigger.id} if self._trigger else {}
        self.dismiss(Trigger(
            pattern=pattern, flags=flags, group=group, priority=priority,
            enabled=enabled, one_shot=one_shot, gag=gag,
            send=send_val, rewrite=rewrite, highlight=highlight,
            **extra,
        ))

    @on(Button.Pressed, "#t-cancel")
    def _cancel(self) -> None:
        self.dismiss(None)


class TriggerManager(Widget):
    DEFAULT_CSS = """
    TriggerManager { height: 1fr; layout: vertical; }
    TriggerManager > DataTable { height: 1fr; }
    TriggerManager > .btn-row  { height: 3; padding: 0 1; }
    TriggerManager Button      { margin: 0 1; min-width: 10; }
    """

    def _engine(self) -> TriggerEngine:
        return self.app._triggers  # type: ignore[attr-defined]

    def compose(self) -> ComposeResult:
        yield DataTable(id="trigger-table", cursor_type="row", zebra_stripes=True)
        with Horizontal(classes="btn-row"):
            yield Button("Add",    id="trigger-add", variant="success")
            yield Button("Edit",   id="trigger-edit")
            yield Button("Delete", id="trigger-del", variant="error")

    def on_mount(self) -> None:
        t = self.query_one("#trigger-table", DataTable)
        t.add_column("Pattern",  key="pattern")
        t.add_column("Group",    key="group")
        t.add_column("Send",     key="send")
        t.add_column("Gag",      key="gag")
        t.add_column("Enabled",  key="enabled")
        self._reload_table()

    def _reload_table(self) -> None:
        t = self.query_one("#trigger-table", DataTable)
        t.clear()
        for trigger in self._engine().user_triggers():
            self._add_row(t, trigger)

    def _add_row(self, t: DataTable, trigger: Trigger) -> None:
        t.add_row(
            trigger.pattern,
            trigger.group,
            trigger.send or "",
            "yes" if trigger.gag else "",
            "yes" if trigger.enabled else "no",
            key=trigger.id,
        )

    def _update_row(self, t: DataTable, trigger: Trigger) -> None:
        t.update_cell(trigger.id, "pattern", trigger.pattern)
        t.update_cell(trigger.id, "group",   trigger.group)
        t.update_cell(trigger.id, "send",    trigger.send or "")
        t.update_cell(trigger.id, "gag",     "yes" if trigger.gag else "")
        t.update_cell(trigger.id, "enabled", "yes" if trigger.enabled else "no")

    @on(Button.Pressed, "#trigger-add")
    def _on_add(self, event: Button.Pressed) -> None:
        event.stop()
        self.app.push_screen(TriggerEditScreen(), self._handle_add)

    def _handle_add(self, trigger: Trigger | None) -> None:
        if trigger is None:
            return
        self._engine().add(trigger)
        self._add_row(self.query_one("#trigger-table", DataTable), trigger)

    @on(Button.Pressed, "#trigger-edit")
    def _on_edit(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#trigger-table", DataTable)
        if t.row_count == 0 or t.cursor_row is None:
            return
        row_key = t.coordinate_to_cell_key(t.cursor_coordinate).row_key
        trigger = self._engine().get(row_key.value)
        if trigger is None:
            return
        self.app.push_screen(TriggerEditScreen(trigger), self._handle_edit)

    def _handle_edit(self, trigger: Trigger | None) -> None:
        if trigger is None:
            return
        self._engine().remove(trigger.id)
        self._engine().add(trigger)
        try:
            self._update_row(self.query_one("#trigger-table", DataTable), trigger)
        except Exception:
            self._reload_table()

    @on(Button.Pressed, "#trigger-del")
    def _on_delete(self, event: Button.Pressed) -> None:
        event.stop()
        t = self.query_one("#trigger-table", DataTable)
        if t.row_count == 0 or t.cursor_row is None:
            return
        row_key = t.coordinate_to_cell_key(t.cursor_coordinate).row_key
        self._engine().remove(row_key.value)
        t.remove_row(row_key)
