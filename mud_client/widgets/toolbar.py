from __future__ import annotations

import re

from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Button, DataTable, Input, Label

from mud_client.widgets.messages import ConnectRequest, DisconnectRequest, PanelClose, SwitchMode, TogglePanel

_PROFILE_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")


class CloseButton(Label):
    DEFAULT_CSS = """
    CloseButton {
        width: 3; height: 1;
        color: $error; background: transparent;
        dock: right;
    }
    CloseButton:hover { background: $error; color: $text; }
    """

    def __init__(self, panel_id: str, **kwargs) -> None:
        super().__init__("×", **kwargs)
        self._panel_id = panel_id

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(PanelClose(self._panel_id))


class SettingsButton(Label):
    DEFAULT_CSS = """
    SettingsButton {
        width: 3; height: 1;
        color: $text-muted; background: transparent;
        dock: right;
    }
    SettingsButton:hover { background: $panel-lighten-2; color: $text; }
    """

    def __init__(self, panel_id: str, **kwargs) -> None:
        super().__init__("⚙", **kwargs)
        self._panel_id = panel_id

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.app.notify(f"Settings for '{self._panel_id}' — not yet implemented", timeout=2)


class ViewButton(Label):
    DEFAULT_CSS = """
    ViewButton { padding: 0 1; color: $text; background: $panel; }
    ViewButton:hover   { background: $accent; color: $text; }
    ViewButton.-hidden { color: $text-muted; }
    """

    def __init__(self, label: str, panel_id: str, **kwargs) -> None:
        super().__init__(label, **kwargs)
        self._panel_id = panel_id

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(TogglePanel(self._panel_id))


class ViewBar(Horizontal):
    DEFAULT_CSS = """
    ViewBar { height: 1; background: $panel; width: 100%; padding: 0 1; }
    ViewBar > Label { color: $text-muted; padding: 0 1; }
    """

    def compose(self) -> ComposeResult:
        yield Label("View:")
        yield ViewButton("Top",    "top-right",    id="vb-top")
        yield ViewButton("Map",    "map-panel",    id="vb-map")
        yield ViewButton("Status", "status-panel", id="vb-status")
        yield ViewButton("Chat",   "chat-area",    id="vb-chat")


class ModeButton(Label):
    """Icon button for the vertical ModeStrip."""

    DEFAULT_CSS = """
    ModeButton {
        width: 4; height: 3;
        content-align: center middle;
        background: $panel; color: $text-muted;
    }
    ModeButton:hover   { background: $accent-darken-1; color: $text; }
    ModeButton.-active { background: $primary; color: $text; text-style: bold; }
    """

    def __init__(self, icon: str, mode: str, **kwargs) -> None:
        super().__init__(icon, **kwargs)
        self._mode = mode

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(SwitchMode(self._mode))


class ModeStrip(Vertical):
    """Narrow vertical icon strip on the right edge of the sidebar."""

    DEFAULT_CSS = """
    ModeStrip {
        width: 4; height: 100%;
        background: $panel;
        align: center top;
        padding: 1 0;
    }
    """

    def compose(self) -> ComposeResult:
        yield ModeButton("⚔",  "game",   id="mode-game",   classes="-active")
        yield ModeButton("⚙",  "manage", id="mode-manage")

    def on_mount(self) -> None:
        self.query_one("#mode-game").tooltip   = "Game view"
        self.query_one("#mode-manage").tooltip = "Manage — aliases, triggers, notes"


class ConfirmQuitModal(ModalScreen[bool]):
    DEFAULT_CSS = """
    ConfirmQuitModal {
        align: center middle;
    }
    ConfirmQuitModal > Vertical {
        width: 36;
        height: 7;
        background: $surface;
        border: round $primary;
        padding: 1 2;
        align: center middle;
    }
    ConfirmQuitModal Label {
        width: 100%;
        content-align: center middle;
        color: $text;
        margin-bottom: 1;
    }
    ConfirmQuitModal Horizontal {
        width: 100%;
        height: 1;
        align: center middle;
    }
    ConfirmQuitModal .confirm-btn {
        height: 1;
        padding: 0 3;
        margin: 0 1;
        content-align: center middle;
    }
    ConfirmQuitModal .btn-yes { background: $error-darken-1; color: $text; }
    ConfirmQuitModal .btn-no  { background: $panel;          color: $text; }
    ConfirmQuitModal .btn-yes:hover { background: $error; }
    ConfirmQuitModal .btn-no:hover  { background: $accent; }
    """

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label("Quit MUD Client?")
            with Horizontal():
                yield Label("Yes", classes="confirm-btn btn-yes", id="quit-yes")
                yield Label("No",  classes="confirm-btn btn-no",  id="quit-no")

    def on_click(self, event: events.Click) -> None:
        widget = event.control
        if widget and widget.id == "quit-yes":
            self.dismiss(True)
        else:
            self.dismiss(False)


class HeaderButton(Label):
    """Compact inline button for the header bar."""

    DEFAULT_CSS = """
    HeaderButton {
        height: 1;
        padding: 0 2;
        content-align: center middle;
        color: $text;
    }
    HeaderButton.-connect    { background: $success-darken-1; }
    HeaderButton.-disconnect { background: $error-darken-1;   }
    HeaderButton.-exit       { background: $error-darken-3; color: $text-muted; }
    HeaderButton.-connect:hover    { background: $success; }
    HeaderButton.-disconnect:hover { background: $error;   }
    HeaderButton.-exit:hover       { background: $error; color: $text; }
    """

    def __init__(self, label: str, action: str, **kwargs) -> None:
        super().__init__(label, **kwargs)
        self._action = action

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(_HeaderAction(self._action))


class _HeaderAction(Message):
    def __init__(self, action: str) -> None:
        super().__init__()
        self.action = action


class ProfileButton(Label):
    """Clickable profile indicator in the header bar."""

    DEFAULT_CSS = """
    ProfileButton {
        height: 1;
        padding: 0 2;
        color: $text-muted;
        background: $panel-darken-1;
    }
    ProfileButton:hover { background: $accent-darken-1; color: $text; }
    """

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.app.action_switch_profile()  # type: ignore[attr-defined]


class ProfileScreen(ModalScreen["tuple[str, str] | None"]):
    """Modal for listing, creating, switching, and deleting profiles."""

    DEFAULT_CSS = """
    ProfileScreen { align: center middle; }
    ProfileScreen > Vertical {
        width: 50; height: auto;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    ProfileScreen #profile-title {
        width: 100%; text-align: center;
        color: $text; text-style: bold;
        margin-bottom: 1;
    }
    ProfileScreen #profile-table { height: 10; margin-bottom: 1; }
    ProfileScreen .new-row { height: 3; }
    ProfileScreen .new-row Input  { width: 1fr; }
    ProfileScreen .new-row Button { width: auto; min-width: 10; margin-left: 1; }
    ProfileScreen .btn-row { height: 3; align: right middle; margin-top: 1; }
    ProfileScreen .btn-row Button { margin-left: 1; min-width: 10; }
    """

    def __init__(self, current: str, profiles: list[str]) -> None:
        super().__init__()
        self._current = current
        self._profiles = list(profiles)

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label("Profiles", id="profile-title")
            yield DataTable(id="profile-table", cursor_type="row",
                            show_header=False, zebra_stripes=True)
            with Horizontal(classes="new-row"):
                yield Input(placeholder="new profile name…", id="new-name")
                yield Button("Create", id="prof-create", variant="success")
            with Horizontal(classes="btn-row"):
                yield Button("Switch", id="prof-switch",  variant="primary")
                yield Button("Delete", id="prof-delete",  variant="error")
                yield Button("Cancel", id="prof-cancel")

    def on_mount(self) -> None:
        t = self.query_one("#profile-table", DataTable)
        t.add_column("Name", key="name")
        for name in self._profiles:
            marker = "●" if name == self._current else " "
            t.add_row(f"  {marker}  {name}", key=name)
        if self._current in self._profiles:
            t.move_cursor(row=self._profiles.index(self._current))

    def _selected(self) -> str | None:
        t = self.query_one("#profile-table", DataTable)
        if t.cursor_row is None or t.row_count == 0:
            return None
        try:
            return self._profiles[t.cursor_row]
        except IndexError:
            return None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        bid = event.button.id

        if bid == "prof-cancel":
            self.dismiss(None)

        elif bid == "prof-switch":
            name = self._selected()
            if name and name != self._current:
                self.dismiss(("switch", name))
            else:
                self.dismiss(None)

        elif bid == "prof-create":
            raw = self.query_one("#new-name", Input).value.strip()
            name = raw.replace(" ", "-")
            if not name:
                return
            if not _PROFILE_NAME_RE.match(name):
                self.app.notify(
                    "Name must start with a letter or digit; "
                    "only letters, digits, hyphens, underscores allowed.",
                    severity="warning", timeout=3,
                )
                return
            self.dismiss(("create", name))

        elif bid == "prof-delete":
            name = self._selected()
            if not name:
                return
            if name == "default":
                self.app.notify("Cannot delete the default profile.",
                                severity="warning", timeout=2)
                return
            if name == self._current:
                self.app.notify("Switch to a different profile before deleting this one.",
                                severity="warning", timeout=2)
                return
            self.dismiss(("delete", name))


class HeaderBar(Horizontal):
    """Full-width top header: connection controls on the left, view-mode buttons on the right."""

    DEFAULT_CSS = """
    HeaderBar {
        height: 2;
        background: $panel;
        border-bottom: solid $primary-darken-2;
        padding: 0 1;
    }
    HeaderBar > Label {
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    HeaderBar Input {
        height: 1;
        border: none;
        background: $surface;
        padding: 0 1;
    }
    HeaderBar #host-input { width: 24; }
    HeaderBar #port-input { width: 7; }
    HeaderBar HeaderButton { margin: 0 1; height: 1; }
    HeaderBar ProfileButton { margin: 0 1; }
    #header-views {
        dock: right;
        width: auto;
        height: 1;
        margin-top: 0;
        background: transparent;
        padding: 0 1;
    }
    #header-views ModeButton {
        width: auto;
        min-width: 10;
        height: 1;
        padding: 0 2;
    }
    """

    def compose(self) -> ComposeResult:
        yield Label("Host:")
        yield Input(placeholder="hostname or IP", id="host-input")
        yield Label("Port:")
        yield Input(placeholder="23", id="port-input")
        yield HeaderButton("Connect",    "connect",    classes="-connect")
        yield HeaderButton("Disconnect", "disconnect", classes="-disconnect")
        yield ProfileButton("◈ default", id="profile-indicator")
        with Horizontal(id="header-views"):
            yield ModeButton("⚔  Game",   "game",   id="hdr-game",   classes="-active")
            yield ModeButton("⚙  Manage", "manage", id="hdr-manage")
            yield ModeButton("📝 Notes",  "notes",  id="hdr-notes")
            yield HeaderButton("✕", "exit", classes="-exit")

    def on__header_action(self, event: _HeaderAction) -> None:
        event.stop()
        if event.action == "connect":
            host = self.query_one("#host-input", Input).value.strip()
            port_str = self.query_one("#port-input", Input).value.strip()
            try:
                port = int(port_str) if port_str else 23
            except ValueError:
                port = 23
            self.post_message(ConnectRequest(host, port))
        elif event.action == "disconnect":
            self.post_message(DisconnectRequest())
        elif event.action == "exit":
            def _on_confirm(confirmed: bool) -> None:
                if confirmed:
                    self.app.exit()
            self.app.push_screen(ConfirmQuitModal(), _on_confirm)
