from __future__ import annotations

import asyncio
import logging
import platform
import re
import shutil
import subprocess
from collections import deque
from pathlib import Path
from typing import Callable, ClassVar

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, ContentSwitcher, Footer, Input, Label, TextArea

from mud_client.aliases import AliasStore
from mud_client.config import Config
from mud_client.connection import TelnetConnection, expand_speedwalk
from mud_client.layout import PANEL_REGISTRY, PRESET_ORDER, Preset, build_presets, container_children
from mud_client.mapper import MapGraph
from mud_client.parsing import HP_MP_RE, strip_ansi
from mud_client.processors import AfxProcessor
from mud_client.profile import ProfileStore
from mud_client.session import GmcpLog, SessionLog
from mud_client.state import GameState
from mud_client.triggers import TriggerEngine
from mud_client.widgets.chat import ChatPanel
from mud_client.widgets.command import CommandInput
from mud_client.widgets.game_log import MudLog
from mud_client.widgets.handles import HorizontalResizeHandle, VerticalResizeHandle
from mud_client.widgets.map_panel import MapPanel
from mud_client.widgets.manage.notes import NotesPane
from mud_client.widgets.manage.panel import ManagePanel
from mud_client.widgets.messages import ConnectRequest, DisconnectRequest, PanelClose, SwitchMode, TogglePanel
from mud_client.widgets.sidebar import AffectsPane, StatusPanel
from mud_client.widgets.status_strip import StatusStrip
from mud_client.widgets.toolbar import HeaderBar, ModeButton, ProfileButton, ProfileScreen, ViewBar, ViewButton

_log = logging.getLogger(__name__)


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
    SettingsButton, ProfileButton { pointer: pointer; }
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
        Binding("ctrl+r",  "reset_map",      "Reset map"),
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
        self._mapper        = MapGraph()
        self._profile_store = ProfileStore()
        self._profile_name  = profile_name
        self._view_mode     = "game"
        self._cmd_history: deque[str] = deque(maxlen=200)
        self._session_log: SessionLog | None = None
        self._gmcp_log: GmcpLog | None = None
        self._gmcp_handlers: dict[str, Callable[[dict], None]] = {}
        self._afx = AfxProcessor(on_ready=self._update_affects_pane)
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
        log_dir = Path(__file__).parent.parent / "logs"
        self._session_log = SessionLog(log_dir)
        self._gmcp_log    = GmcpLog(log_dir)
        self._setup_triggers()
        self._setup_gmcp()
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
        name    = self._profile_name
        profile = self._profile_store.load(name)

        self._aliases.load_from_dict_list(self._profile_store.load_aliases(name))
        self._triggers.load_from_dict_list(self._profile_store.load_triggers(name))
        self._state.load_vars(self._profile_store.load_variables(name))
        self._mapper.load_dict_list(self._profile_store.load_map(name))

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
        self._profile_store.save_map(name, self._mapper.to_dict_list())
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
        if not (self._profile_store._base / name / "profile.json").exists():
            self._profile_store.create(name)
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
        if self._gmcp_log:
            self._gmcp_log.close()
        self._save_profile_data()

    def on_resize(self) -> None:
        if not isinstance(self._session, TelnetConnection):
            return
        try:
            log = self.query_one("#game-log", MudLog)
            w, h = log.size.width, log.size.height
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

    def action_reset_map(self) -> None:
        self._mapper.clear()
        try:
            self.query_one("#map-panel", MapPanel).update_from_mapper(self._mapper)
        except NoMatches:
            pass
        self.notify("Map cleared.", timeout=2)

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
        self._create_task(self._session.connect())

    def _start_connection(self, host: str, port: int) -> None:
        self._write_game(f"[dim]Connecting to [bold]{host}:{port}[/]…[/]")
        self._session = TelnetConnection(
            host=host, port=port,
            on_text=self._on_mud_text,
            on_connect=self._on_connected,
            on_disconnect=self._on_disconnected,
            on_error=self._on_connection_error,
            on_gmcp=self._on_gmcp,
        )
        self._create_task(self._session.connect())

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
            return
        self._write_game(f"[green]Connected to {self.mud_host}:{self.mud_port}[/]")

    def _on_disconnected(self) -> None:
        self._write_game("[red]Disconnected.[/]")

    def _on_connection_error(self, exc: Exception) -> None:
        self._write_game(f"[red]Connection error: {exc}[/]")

    # ------------------------------------------------------------------
    # GMCP
    # ------------------------------------------------------------------

    def _setup_gmcp(self) -> None:
        self._gmcp_handlers = {
            "Room.Info":   self._gmcp_room_info,
            "Char.Vitals": self._gmcp_char_vitals,
        }

    def _on_gmcp(self, module: str, data: dict) -> None:
        if self._gmcp_log:
            self._gmcp_log.write(module, data)
        handler = self._gmcp_handlers.get(module)
        if handler:
            handler(data)

    def _gmcp_room_info(self, data: dict) -> None:
        self._mapper.update_room(data)
        try:
            self.query_one("#map-panel", MapPanel).update_from_mapper(self._mapper)
        except NoMatches:
            pass

    def _gmcp_char_vitals(self, data: dict) -> None:
        hp  = data.get("hp");   mhp  = data.get("mhp")
        mp  = data.get("mana"); mmp  = data.get("mmana")
        mv  = data.get("move"); mmv  = data.get("mmove")
        if hp is not None and mhp is not None:
            self._state.hp, self._state.hp_max = hp, mhp
        if mp is not None and mmp is not None:
            self._state.mp, self._state.mp_max = mp, mmp
        if mv is not None and mmv is not None:
            self._state.mv, self._state.mv_max = mv, mmv
        try:
            status = self.query_one("#status-strip", StatusStrip)
            if hp is not None and mhp is not None:
                status.update_hp(hp, mhp)
            if mp is not None and mmp is not None:
                status.update_mp(mp, mmp)
            if mv is not None and mmv is not None:
                status.update_mv(mv, mmv)
        except NoMatches:
            pass

    # ------------------------------------------------------------------
    # Incoming text pipeline
    # ------------------------------------------------------------------

    def _on_mud_text(self, raw: str) -> None:
        for line in raw.split("\n"):
            stripped = strip_ansi(line)
            if self._session_log:
                self._session_log.write(stripped)

            if self._afx.process(stripped, line):
                continue

            self._process_vitals(stripped)

            gagged, modified, sends = self._triggers.process(
                stripped, self._state, raw_line=line
            )
            for cmd in sends:
                if self._session:
                    self._create_task(self._session.send(cmd))
            if not gagged:
                self.query_one("#game-log", MudLog).write_ansi(modified or line)

    def _process_vitals(self, stripped: str) -> None:
        m = HP_MP_RE.search(stripped)
        if not m:
            return
        hp,  mhp = int(m.group(1)), int(m.group(2))
        mp,  mmp = int(m.group(3)), int(m.group(4))
        mv = (int(m.group(5)), int(m.group(6))) if m.group(5) is not None else None
        self._state.hp, self._state.hp_max = hp, mhp
        self._state.mp, self._state.mp_max = mp, mmp
        if mv:
            self._state.mv, self._state.mv_max = mv
        try:
            status = self.query_one("#status-strip", StatusStrip)
            status.update_hp(hp, mhp)
            status.update_mp(mp, mmp)
            if mv:
                status.update_mv(*mv)
        except NoMatches:
            pass

    def _update_affects_pane(self, affects: list[tuple[str, str, str]]) -> None:
        try:
            self.query_one("#affects-pane", AffectsPane).update_affects(affects)
        except NoMatches:
            pass

    # ------------------------------------------------------------------
    # Triggers
    # ------------------------------------------------------------------

    def _setup_triggers(self) -> None:
        def to_global(m: re.Match, line: str) -> None:
            try:
                self.query_one("#chat-panel", ChatPanel).append_ansi("chat-global", line)
            except NoMatches:
                pass

        def to_local(m: re.Match, line: str) -> None:
            try:
                self.query_one("#chat-panel", ChatPanel).append_ansi("chat-local", line)
            except NoMatches:
                pass

        def to_tell(m: re.Match, line: str) -> None:
            try:
                self.query_one("#chat-panel", ChatPanel).append_ansi("chat-tell", line)
            except NoMatches:
                pass

        def to_auction(m: re.Match, line: str) -> None:
            try:
                self.query_one("#chat-panel", ChatPanel).append_ansi("chat-auction", line)
            except NoMatches:
                pass

        def on_regen(m: re.Match, line: str) -> None:
            try:
                self.query_one("#status-strip", StatusStrip).reset_tick()
            except NoMatches:
                pass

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
    # Status strip toggles
    # ------------------------------------------------------------------

    @on(Button.Pressed, "#ss-wrap")
    def _toggle_wrap(self, event: Button.Pressed) -> None:
        event.stop()
        log = self.query_one("#game-log", MudLog)
        wrap_on = log.toggle_wrap()
        btn = self.query_one("#ss-wrap", Button)
        (btn.add_class if wrap_on else btn.remove_class)("-active")

    @on(Button.Pressed, "#ss-lock")
    def _toggle_lock(self, event: Button.Pressed) -> None:
        event.stop()
        log = self.query_one("#game-log", MudLog)
        log.auto_scroll = not log.auto_scroll
        btn = self.query_one("#ss-lock", Button)
        locked = not log.auto_scroll
        (btn.add_class if locked else btn.remove_class)("-active")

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
            if self._session:
                self._create_task(self._session.send(""))
            return

        self.query_one("#cmd-input", CommandInput).push(cmd)

        commands = self._aliases.expand(cmd, self._state)
        for command in commands:
            expanded = expand_speedwalk(command)
            if expanded:
                self._write_game(f"[dim]> {command}  → {' '.join(expanded)}[/]")
                if self._session:
                    for direction in expanded:
                        self._create_task(self._session.send(direction))
                continue

            self._write_game(f"[dim]> {command}[/]")
            if self._session_log:
                self._session_log.write(f"> {command}")
            if self._session:
                self._create_task(self._session.send(command))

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

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _write_game(self, markup: str) -> None:
        self.query_one("#game-log", MudLog).write(markup)

    def _create_task(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        task.add_done_callback(self._on_task_done)
        return task

    @staticmethod
    def _on_task_done(task: asyncio.Task) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            _log.error("Background task failed: %s", exc, exc_info=exc)
