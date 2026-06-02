# mud.py — Architecture Review

## What Works Well

**`TelnetConnection`** is clean and self-contained. IAC handling is correct, NAWS
negotiation works, and the read loop is properly async. This would survive a rewrite
unchanged.

**`MudLog(ScrollView)`** — the custom `render_line` approach with line-level drag
selection is the right call. It's performant and flexible, and the ANSI-to-Rich
conversion is handled correctly.

**`TriggerEngine`** — simple, does one thing, easy to reason about.

**`CommandInput`** — history in a subclass rather than bolted onto the App is the
right structure.

---

## Significant Problems

### 1. `MudApp` is a God Class

At ~400 lines, `MudApp` owns eight unrelated concerns:

- TCP connection lifecycle
- Trigger setup and routing
- Demo mode simulation
- Session file I/O
- Clipboard
- Panel visibility coordination
- Mode switching (game ↔ manage)
- Speedwalk expansion

Adding any feature means touching the same class. Testing any piece requires the
whole app. The right split:

```
mud/
├── __main__.py        entry point, argument parsing
├── app.py             MudApp — compose, bindings, wire-up only
├── connection.py      TelnetConnection, TriggerEngine
├── session.py         SessionLog
├── config.py          Config dataclass, load_config()
└── widgets/
    ├── game_log.py    MudLog
    ├── status.py      StatusStrip
    ├── chat.py        ChatPanel
    ├── map.py         MapPanel
    ├── sidebar.py     StatusPanel, AffectsPane, PartyPane
    ├── handles.py     VerticalResizeHandle, HorizontalResizeHandle
    ├── command.py     CommandInput
    └── manage/
        ├── panel.py   ManagePanel
        ├── aliases.py AliasManager
        ├── triggers.py TriggerManager
        └── notes.py   NotesPane
```

---

### 2. The Layout System is String-ID Driven and Brittle

Panel visibility is coordinated through two module-level dicts:

```python
_HANDLE_MAP  = {"top-right": "top-chat-handle", "map-panel": "map-status-handle", ...}
_VIEWBAR_MAP = {"top-right": "vb-top", "map-panel": "vb-map", ...}
```

`_set_panel_visible` queries the DOM by string ID, hides things, and pokes other
strings into other queries. There is no type safety, no compile-time verification,
and a rename anywhere breaks it silently.

The layout also accumulated structural debt mid-development. `#right-pane` started
as `Vertical` and became `Horizontal` to accommodate the ModeStrip. The
`HorizontalResizeHandle` still passes `container_id="right-pane"` to calculate
vertical position — it works because screen coordinates are absolute, but it is
semantically wrong and will break if the layout shifts again.

A typed panel registry would be more robust:

```python
@dataclass
class PanelEntry:
    panel_id: str
    handle_id: str | None = None
    viewbar_id: str | None = None
    visible: bool = True
```

---

### 3. Three Redundant Panel Control Surfaces

F1–F4 function keys, ViewBar toggle buttons, and per-panel `×` close buttons all
do the same thing. From a UX perspective this is confusing — it is unclear which
one is authoritative. From an implementation perspective it means three mechanisms
that must stay in sync.

**Recommendation:** pick one and commit. F-keys are fine for power users. The
ViewBar and close buttons add visual noise without adding capability.

---

### 4. Demo Mode is Woven Into the App

`_start_demo`, `_run_demo_events`, and `_process_demo_command` are ~80 lines of
`MudApp` methods that exist solely to simulate a MUD server. They close over app
internals, directly access `StatusStrip._hp_cur`, and cause `if self._conn:` branching
throughout the command handler.

A `DemoSession` class implementing the same interface as `TelnetConnection` would
isolate all of this:

```python
class DemoSession:
    async def send(self, text: str) -> None: ...   # respond to commands
    def close(self) -> None: ...

# App only ever holds a session, not a connection:
self._session: TelnetSession | DemoSession
```

---

### 5. The Manage Panel Is Disconnected from Real Data

`TriggerManager` is populated from `_MOCK_TRIGGERS` — hardcoded data with no
relation to the live `TriggerEngine` loaded from `config.toml`. `AliasManager` is
similarly fake. Edits in the UI change nothing at runtime and are lost on exit.

This is fine for a prototype, but the manage panel should be wired to real state:

- `TriggerManager` reads from and writes back to `TriggerEngine`
- `AliasManager` reads from and writes back to a persistent alias store
- Changes take effect immediately without restart

---

### 6. `MudLog` Selection Has No Global Coordination

Dragging in the game log and then dragging in the chat panel leaves both showing a
selection. The copy action finds the "first" widget with a selection, which may not
be the one the user just interacted with. A global selection owner (tracked on the
app or via a message) should clear previous selections when a new drag starts.

---

### 7. `StatusStrip` Required Four Redesigns in One Session

It went through: `Widget` with `render_line` → `Static` with `update()` (crash) →
`Widget` with `render_line` again (import error) → `Widget` wrapping a `Label`.
Each redesign was reactive to a crash. The current design works but the inner
`Label` has no explicit width, relying on default sizing that could break with layout
changes. This is a symptom of fighting Textual's rendering system rather than working
with it.

---

## Layout — The Core Problem

The current approach — individual panels that can be independently shown or hidden,
with a resize handle between each pair — has a combinatorial edge-case problem:

- Close Map *and* Status → `#top-right` container is empty but still occupies
  `height: 30`
- Close both Top and Chat → right pane contains only a ViewBar
- These states are not handled

The more fundamental issue is that dynamic per-panel show/hide is not a good fit for
a terminal layout engine. Textual's CSS gives you `display: none` but has no
flex-shrink equivalent. Hidden panels leave dead space; the remaining panels do not
redistribute automatically.

### Recommended Alternative: Named Layout Presets

Instead of per-panel toggles, define a small set of named layout configurations and
switch between them wholesale. No hidden containers, no empty space, no sync problems.

| Preset | Left pane | Right top | Right bottom |
|--------|-----------|-----------|--------------|
| **Full** | game log | map + status | chat |
| **No map** | game log | status (full width) | chat |
| **Chat focus** | game log | — | chat (full height) |
| **Focus** | game log (full screen) | — | — |

Switching a preset replaces the right-pane content entirely. A small tab bar or the
ModeStrip picks the preset. F-keys can still cycle through presets. This matches what
TinTin's split-window system does and how most real MUD clients behave.

Implementation sketch:

```python
PRESETS = {
    "full":       ["map-panel", "status-panel", "chat-area"],
    "no-map":     ["status-panel", "chat-area"],
    "chat-focus": ["chat-area"],
    "focus":      [],
}

def apply_preset(self, name: str) -> None:
    active = PRESETS[name]
    self.query_one("#map-panel").display    = "map-panel"    in active
    self.query_one("#status-panel").display = "status-panel" in active
    self.query_one("#chat-area").display    = "chat-area"    in active
    self.query_one("#top-right").display    = bool(
        {"map-panel", "status-panel"} & set(active)
    )
```

---

## Recommendations Summary

| Priority | Issue | Recommendation |
|----------|-------|----------------|
| High | God App class | Split into modules; App only does compose + wire-up |
| High | Layout fragility | Replace per-panel show/hide with named layout presets |
| High | Demo mode in App | `DemoSession` class implementing same interface as `TelnetConnection` |
| Medium | String-ID panel system | Typed `PanelEntry` registry instead of two global dicts |
| Medium | Three control surfaces | Pick one; remove ViewBar and close buttons |
| Medium | Manage panel disconnected | Wire to real `TriggerEngine` and a persistent alias store |
| Low | MudLog selection | Global selection owner; clear others when a new drag starts |
| Low | Config as raw dict | `Config` dataclass with typed fields |
| Low | StatusStrip instability | Settle on one rendering approach; add explicit `width: 1fr` |

The single highest-impact change would be splitting the file into modules and
replacing the per-panel show/hide system with layout presets. Everything else
can be done incrementally from there.
