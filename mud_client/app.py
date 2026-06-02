from __future__ import annotations

import asyncio
import platform
import re
import shutil
import subprocess
from collections import deque
from pathlib import Path
from typing import ClassVar

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import ContentSwitcher, Footer, Input, Label, TextArea

from mud_client.aliases import AliasStore
from mud_client.config import Config
from mud_client.connection import TelnetConnection, expand_speedwalk, strip_ansi
from mud_client.connection import _HP_MP_RE
from mud_client.profile import Profile, ProfileStore
from mud_client.state import GameState
from mud_client.triggers import Trigger, TriggerEngine
from mud_client.layout import (
    PANEL_REGISTRY, PRESET_ORDER, Preset,
    build_presets, container_children,
)
from mud_client.session import SessionLog
from mud_client.widgets.chat import ChatPanel
from mud_client.widgets.command import CommandInput
from mud_client.widgets.game_log import MudLog
from mud_client.widgets.handles import HorizontalResizeHandle, VerticalResizeHandle
from mud_client.widgets.map_panel import MapPanel
from mud_client.widgets.manage.panel import ManagePanel
from mud_client.widgets.manage.notes import NotesPane
from mud_client.widgets.messages import ConnectRequest, DisconnectRequest, PanelClose, SwitchMode, TogglePanel
from mud_client.widgets.sidebar import StatusPanel
from mud_client.widgets.status_strip import StatusStrip
from mud_client.widgets.toolbar import HeaderBar, ModeButton, ProfileButton, ProfileScreen, ViewBar, ViewButton


class MudApp(App):
    TITLE = "MUD Client"
    CSS = """
    Screen { layout: vertical; }

    #body       { height: 1fr; layout: horizontal; }
    #left-pane  { width: 1fr; layout: vertical; }

    #right-pane     { width: 80; layout: horizontal; }
    #right-switcher { width: 1fr; height: 100%; }
    #game-view      { height: 100%; layout: vertical; }

    #game-log  { height: 1fr; border: round $primary; }
    #cmd-input { height: 3;   border: round $primary-darken-2; }

    #top-right  { height: 30; layout: horizontal; }
    MapPanel    { width: 40;  height: 1fr; }
    StatusPanel { width: 1fr; height: 1fr; }

    #chat-area       { height: 1fr; layout: vertical; }
    ChatPanel        { height: 1fr; }
    ChatPanel MudLog { height: 1fr; }

    #notes-view { height: 100%; border: round $primary-darken-2; layout: vertical; }

    Button, HeaderButton, ModeButton, ViewButton,
    CloseButton, SettingsButton, ProfileButton { pointer: pointer; }
    """

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("ctrl+c",  "quit",           "Quit"),
        Binding("escape",  "focus_input",    "Focus input"),
        Binding("ctrl+y",  "copy_selection", "Copy"),
        Binding("ctrl+s",  "save_profile",   "Save profile"),
        Binding("ctrl+m",  "toggle_manage",  "Manage"),
        Binding("f1",      "toggle_top",     "Map+Status"),
        Binding("f2",      "toggle_map",     "Map"),
        Binding("f3",      "toggle_status",  "Status"),
        Binding("f4",      "toggle_chat",    "Chat"),
        Binding("f5",      "next_preset",    "Next layout"),
        Binding("f10",     "toggle_sidebar", "Sidebar"),
        Binding("ctrl+p",  "switch_profile", "Profiles"),
    ]

    def __init__(self, host: str | None = None, port: int = 23,
                 config: Config | None = None, demo: bool = False,
                 profile_name: str = "default") -> None:
        super().__init__()
        self._cfg           = config or Config()
        self.mud_host       = host or (self._cfg.connection.host or None)
        self.mud_port       = port or self._cfg.connection.port
        self._demo          = demo
        self._session: TelnetConnection | None = None
        self._state         = GameState()
        self._aliases       = AliasStore()
        self._triggers      = TriggerEngine()
        self._profile_store = ProfileStore()
        self._profile_name  = profile_name
        self._view_mode     = "game"
        self._cmd_history: deque[str] = deque(maxlen=200)
        self._session_log: SessionLog | None = None
        self._presets = build_presets(self._cfg.layout.presets)
        self._preset_keys = (
            [k for k in PRESET_ORDER if k in self._presets]
            + [k for k in self._presets if k not in PRESET_ORDER]
        )
        self._active_preset = self._cfg.layout.active_preset

    # ------------------------------------------------------------------
    # Compose
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield HeaderBar(id="header-bar")
        with Horizontal(id="body"):
            with Vertical(id="left-pane"):
                yield MudLog(id="game-log")
                yield StatusStrip(id="status-strip")
                yield CommandInput(self._cmd_history,
                                   placeholder="Enter command…", id="cmd-input")
            yield VerticalResizeHandle("right-pane", fix_right=True, id="main-handle")
            with Horizontal(id="right-pane"):
                with ContentSwitcher(initial="game-view", id="right-switcher"):
                    with Vertical(id="game-view"):
                        yield ViewBar(id="view-bar")
                        with Horizontal(id="top-right"):
                            yield MapPanel(id="map-panel")
                            yield VerticalResizeHandle(
                                "map-panel", fix_right=False,
                                container_id="top-right", id="map-status-handle",
                            )
                            yield StatusPanel(id="status-panel")
                        yield HorizontalResizeHandle("top-right", "right-pane",
                                                     id="top-chat-handle")
                        with Vertical(id="chat-area"):
                            yield ChatPanel(id="chat-panel")
                    yield ManagePanel(id="manage-view")
                    with Vertical(id="notes-view"):
                        yield NotesPane()
        yield Footer()

    def on_mount(self) -> None:
        layout = self._cfg.layout
        self.query_one("#right-pane").styles.width = layout.sidebar_width
        self.query_one("#top-right").styles.height = layout.top_height
        self.query_one("#map-panel").styles.width  = layout.map_width
        self.query_one("#cmd-input", CommandInput).focus()
        self._session_log = SessionLog(Path(__file__).parent.parent / "logs")
        self._setup_triggers()
        self._load_profile_data()
        if self.mud_host:
            self.query_one("#host-input", Input).value = self.mud_host
        self.query_one("#port-input", Input).value = str(self.mud_port)
        if self._active_preset in self._presets:
            self._apply_preset(self._presets[self._active_preset], notify=False)
        if self._demo:
            self._start_demo_session()
        elif self.mud_host:
            self._start_connection(self.mud_host, self.mud_port)

    # ------------------------------------------------------------------
    # Profile management
    # ------------------------------------------------------------------

    def _load_profile_data(self) -> None:
        name = self._profile_name
        profile = self._profile_store.load(name)

        self._aliases.load_from_dict_list(self._profile_store.load_aliases(name))
        self._triggers.load_from_dict_list(self._profile_store.load_triggers(name))
        self._state.load_vars(self._profile_store.load_variables(name))

        notes_text = self._profile_store.load_notes(name)
        try:
            self.query_one("NotesPane TextArea", TextArea).load_text(notes_text)
        except NoMatches:
            pass

        if profile.host and not self.mud_host:
            self.mud_host = profile.host
            self.mud_port = profile.port

        self._update_profile_indicator()

        try:
            from mud_client.widgets.manage.aliases import AliasManager
            self.query_one(AliasManager)._reload_table()
        except (NoMatches, Exception):
            pass

    def _save_profile_data(self) -> None:
        name = self._profile_name
        self._profile_store.save_aliases(name, self._aliases.to_dict_list())
        self._profile_store.save_triggers(name, self._triggers.to_dict_list())
        self._profile_store.save_variables(name, self._state.persistent_vars())
        try:
            text = self.query_one("NotesPane TextArea", TextArea).text
            self._profile_store.save_notes(name, text)
        except NoMatches:
            pass
        profile = self._profile_store.load(name)
        if self.mud_host:
            profile.host = self.mud_host
            profile.port = self.mud_port
        self._profile_store.save(profile)

    def _save_notes(self, text: str) -> None:
        self._profile_store.save_notes(self._profile_name, text)
        self.notify("Notes saved.", timeout=2)

    def _switch_profile(self, name: str) -> None:
        if name == self._profile_name:
            return
        self._save_profile_data()
        self._profile_name = name
        self._profile_store.create(name) if not (
            self._profile_store._base / name / "profile.json"
        ).exists() else None
        self._load_profile_data()
        profile = self._profile_store.load(name)
        if profile.host:
            self.mud_host = profile.host
            self.mud_port = profile.port
            try:
                self.query_one("#host-input", Input).value = profile.host
                self.query_one("#port-input", Input).value = str(profile.port)
            except NoMatches:
                pass
        self.notify(f"Switched to profile '{name}'", timeout=2)
        if profile.auto_connect and profile.host and not self._session:
            self._start_connection(profile.host, profile.port)

    def _update_profile_indicator(self) -> None:
        try:
            self.query_one("#profile-indicator", Label).update(f"◈ {self._profile_name}")
        except NoMatches:
            pass

    def action_switch_profile(self) -> None:
        profiles = self._profile_store.list_names()
        self.push_screen(ProfileScreen(self._profile_name, profiles),
                         self._handle_profile_action)

    def _handle_profile_action(self, result: "tuple[str, str] | None") -> None:
        if result is None:
            return
        action, name = result
        if action == "switch":
            self._switch_profile(name)
        elif action == "create":
            self._profile_store.create(name)
            self._switch_profile(name)
        elif action == "delete":
            self._profile_store.delete(name)
            self.notify(f"Profile '{name}' deleted.", timeout=2)

    def action_save_profile(self) -> None:
        self._save_profile_data()
        self.notify(f"Profile '{self._profile_name}' saved.", timeout=2)

    def on_unmount(self) -> None:
        if self._session_log:
            self._session_log.close()
        self._save_profile_data()

    def on_resize(self) -> None:
        if not isinstance(self._session, TelnetConnection):
            return
        try:
            log = self.query_one("#game-log", MudLog)
            w = log.size.width
            h = log.size.height
            if w > 0 and h > 0:
                self._session.update_naws(w, h)
        except NoMatches:
            pass

    # ------------------------------------------------------------------
    # Mode switching
    # ------------------------------------------------------------------

    def _set_mode(self, mode: str) -> None:
        if mode == self._view_mode:
            return
        self._view_mode = mode
        self.query_one("#right-switcher", ContentSwitcher).current = f"{mode}-view"
        for btn in self.query(ModeButton):
            (btn.add_class if btn._mode == mode else btn.remove_class)("-active")

    @on(SwitchMode)
    def on_switch_mode(self, event: SwitchMode) -> None:
        self._set_mode(event.mode)

    def action_toggle_manage(self) -> None:
        self._set_mode("manage" if self._view_mode == "game" else "game")

    # ------------------------------------------------------------------
    # Panel visibility
    # ------------------------------------------------------------------

    def _widget_visible(self, widget_id: str) -> bool:
        try:
            return bool(self.query_one(f"#{widget_id}").display)
        except NoMatches:
            return False

    def _set_panel_visible(self, panel_id: str, visible: bool) -> None:
        entry = PANEL_REGISTRY.get(panel_id)
        if entry is None:
            return
        try:
            self.query_one(f"#{panel_id}").display = visible
        except NoMatches:
            return
        if entry.handle_id:
            try:
                self.query_one(f"#{entry.handle_id}").display = visible
            except NoMatches:
                pass
        if entry.viewbar_id:
            try:
                btn = self.query_one(f"#{entry.viewbar_id}", ViewButton)
                (btn.remove_class if visible else btn.add_class)("-hidden")
            except NoMatches:
                pass
        if entry.container_id:
            self._sync_container(entry.container_id)

    def _sync_container(self, container_id: str) -> None:
        children = container_children(container_id)
        any_visible = any(self._widget_visible(cid) for cid in children)
        container_entry = PANEL_REGISTRY.get(container_id)
        if not container_entry:
            return
        try:
            self.query_one(f"#{container_id}").display = any_visible
        except NoMatches:
            return
        if container_entry.handle_id:
            try:
                self.query_one(f"#{container_entry.handle_id}").display = any_visible
            except NoMatches:
                pass
        if container_entry.viewbar_id:
            try:
                btn = self.query_one(f"#{container_entry.viewbar_id}", ViewButton)
                (btn.remove_class if any_visible else btn.add_class)("-hidden")
            except NoMatches:
                pass

    def _apply_preset(self, preset: Preset, *, notify: bool = True) -> None:
        from mud_client.layout import PRESET_PANELS
        active = set(preset.visible_panels)
        for panel_id in PRESET_PANELS:
            self._set_panel_visible(panel_id, panel_id in active)
        self._active_preset = preset.name
        if notify:
            self.notify(f"Layout: {preset.label}", timeout=2)

    @on(PanelClose)
    def on_panel_close(self, event: PanelClose) -> None:
        self._set_panel_visible(event.panel_id, False)

    @on(TogglePanel)
    def on_toggle_panel(self, event: TogglePanel) -> None:
        try:
            panel = self.query_one(f"#{event.panel_id}")
            self._set_panel_visible(event.panel_id, not panel.display)
        except NoMatches:
            pass

    def action_toggle_top(self) -> None:
        self._set_panel_visible("top-right", not self._widget_visible("top-right"))

    def action_toggle_map(self) -> None:
        self._set_panel_visible("map-panel", not self._widget_visible("map-panel"))

    def action_toggle_status(self) -> None:
        self._set_panel_visible("status-panel", not self._widget_visible("status-panel"))

    def action_toggle_chat(self) -> None:
        self._set_panel_visible("chat-area", not self._widget_visible("chat-area"))

    def action_toggle_sidebar(self) -> None:
        self._set_panel_visible("right-pane", not self._widget_visible("right-pane"))

    def action_next_preset(self) -> None:
        if not self._preset_keys:
            return
        try:
            idx = self._preset_keys.index(self._active_preset)
            next_key = self._preset_keys[(idx + 1) % len(self._preset_keys)]
        except ValueError:
            next_key = self._preset_keys[0]
        self._apply_preset(self._presets[next_key])

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------

    def _start_demo_session(self) -> None:
        from mud_client.demo_session import DemoSession
        self._session = DemoSession(
            on_text=self._on_mud_text,
            on_connect=self._on_connected,
            on_disconnect=self._on_disconnected,
        )
        asyncio.create_task(self._session.connect())

    def _start_connection(self, host: str, port: int) -> None:
        self._write_game(f"[dim]Connecting to [bold]{host}:{port}[/]…[/]")
        self._session = TelnetConnection(
            host=host, port=port,
            on_text=self._on_mud_text,
            on_connect=self._on_connected,
            on_disconnect=self._on_disconnected,
            on_error=self._on_connection_error,
        )
        asyncio.create_task(self._session.connect())

    def _disconnect(self) -> None:
        if self._session:
            self._session.close()
            self._session = None
            self._write_game("[yellow]Disconnected.[/]")
        else:
            self.notify("Not connected.", timeout=2)

    @on(ConnectRequest)
    def on_connect_request(self, event: ConnectRequest) -> None:
        if not event.host:
            self.notify("Please enter a host to connect to.", severity="warning", timeout=3)
            return
        self.mud_host = event.host
        self.mud_port = event.port
        if self._session:
            self._session.close()
            self._session = None
        self.workers.cancel_all()
        profile = self._profile_store.load(self._profile_name)
        profile.host = event.host
        profile.port = event.port
        self._profile_store.save(profile)
        self._start_connection(self.mud_host, self.mud_port)

    @on(DisconnectRequest)
    def on_disconnect_request(self, event: DisconnectRequest) -> None:
        self._disconnect()

    def _on_connected(self) -> None:
        if self._demo:
            return  # DemoSession handles its own welcome message
        self.call_from_thread(
            self._write_game, f"[green]Connected to {self.mud_host}:{self.mud_port}[/]")

    def _on_disconnected(self) -> None:
        self.call_from_thread(self._write_game, "[red]Disconnected.[/]")

    def _on_connection_error(self, exc: Exception) -> None:
        self.call_from_thread(
            self._write_game, f"[red]Connection error: {exc}[/]")

    def _on_mud_text(self, raw: str) -> None:
        for line in raw.split("\n"):
            stripped = strip_ansi(line)
            if self._session_log:
                self._session_log.write(stripped)
            m = _HP_MP_RE.search(stripped)
            if m:
                status = self.query_one("#status-strip", StatusStrip)
                self.call_from_thread(status.update_hp, int(m.group(1)), int(m.group(2)))
                self.call_from_thread(status.update_mp, int(m.group(3)), int(m.group(4)))
                if m.group(5) is not None:
                    self.call_from_thread(status.update_mv, int(m.group(5)), int(m.group(6)))
                self._state.hp = int(m.group(1)); self._state.hp_max = int(m.group(2))
                self._state.mp = int(m.group(3)); self._state.mp_max = int(m.group(4))
                if m.group(5) is not None:
                    self._state.mv = int(m.group(5)); self._state.mv_max = int(m.group(6))

            gagged, modified, sends = self._triggers.process(stripped, self._state)
            for cmd in sends:
                if self._session:
                    asyncio.create_task(self._session.send(cmd))
            if not gagged:
                display_line = modified if modified is not None else line
                self.call_from_thread(
                    self.query_one("#game-log", MudLog).write_ansi, display_line)

    # ------------------------------------------------------------------
    # Triggers
    # ------------------------------------------------------------------

    def _setup_triggers(self) -> None:
        chat  = self.query_one("#chat-panel", ChatPanel)
        strip = self.query_one("#status-strip", StatusStrip)

        def to_global(m: re.Match, line: str) -> None:
            self.call_from_thread(chat.append_ansi, "chat-global", line)

        def to_local(m: re.Match, line: str) -> None:
            self.call_from_thread(chat.append_ansi, "chat-local", line)

        def to_tell(m: re.Match, line: str) -> None:
            self.call_from_thread(chat.append_ansi, "chat-tell", line)

        def to_auction(m: re.Match, line: str) -> None:
            self.call_from_thread(chat.append_ansi, "chat-auction", line)

        def on_regen(m: re.Match, line: str) -> None:
            self.call_from_thread(strip.reset_tick)

        trig = self._cfg.triggers
        for pat in trig.global_:
            self._triggers.add_simple(pat, to_global)
        for pat in trig.local:
            self._triggers.add_simple(pat, to_local, flags=re.IGNORECASE)
        for pat in trig.tells:
            self._triggers.add_simple(pat, to_tell)
        for pat in trig.auction:
            self._triggers.add_simple(pat, to_auction)
        self._triggers.add_simple(r"(?i)(?:regen|feel.*better|your body.*heal)", on_regen)

    # ------------------------------------------------------------------
    # Command input
    # ------------------------------------------------------------------

    def action_focus_input(self) -> None:
        self.query_one("#cmd-input", CommandInput).focus()

    @on(Input.Submitted, "#cmd-input")
    def handle_command(self, event: Input.Submitted) -> None:
        cmd = event.value.strip()
        event.input.clear()
        if not cmd:
            return

        self.query_one("#cmd-input", CommandInput).push(cmd)

        commands = self._aliases.expand(cmd, self._state)
        for command in commands:
            expanded = expand_speedwalk(command)
            if expanded:
                self._write_game(f"[dim]> {command}  → {' '.join(expanded)}[/]")
                if self._session:
                    for direction in expanded:
                        asyncio.create_task(self._session.send(direction))
                continue

            self._write_game(f"[dim]> {command}[/]")
            if self._session_log:
                self._session_log.write(f"> {command}")
            if self._session:
                asyncio.create_task(self._session.send(command))

    # ------------------------------------------------------------------
    # Clipboard
    # ------------------------------------------------------------------

    def action_copy_selection(self) -> None:
        source: MudLog | None = None
        for log in self.query(MudLog):
            if log.has_selection():
                source = log
                break
        if source is None:
            source = self.query_one("#game-log", MudLog)
        text = source.get_selected_text()
        self._copy(text)
        self.notify(f"Copied {len(text.splitlines())} line(s)", timeout=2)

    def _copy(self, text: str) -> None:
        try:
            self.copy_to_clipboard(text)
        except Exception:
            pass
        encoded = text.encode("utf-8")
        system = platform.system()
        try:
            if system == "Darwin":
                subprocess.run(["pbcopy"], input=encoded, check=False)
            elif system == "Windows":
                subprocess.run(["clip"], input=text.encode("utf-16-le"), check=False)
            else:
                if shutil.which("wl-copy"):
                    subprocess.run(["wl-copy"], input=encoded, check=False)
                elif shutil.which("xclip"):
                    subprocess.run(["xclip", "-selection", "clipboard"], input=encoded, check=False)
                elif shutil.which("xsel"):
                    subprocess.run(["xsel", "--clipboard", "--input"], input=encoded, check=False)
        except Exception:
            pass

    def _write_game(self, markup: str) -> None:
        self.query_one("#game-log", MudLog).write(markup)
