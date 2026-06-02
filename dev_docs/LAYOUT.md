# Layout System — Design Exploration

## What We Fixed (and Why)

### The Original Problem

Panel visibility was tracked through two module-level string dicts:

```python
_HANDLE_MAP  = {"top-right": "top-chat-handle", "map-panel": "map-status-handle", ...}
_VIEWBAR_MAP = {"top-right": "vb-top", "map-panel": "vb-map", ...}
```

`_set_panel_visible` queried the DOM by string ID. No type checking, no
compile-time verification. Renaming a widget ID broke things silently and
you'd only discover it by testing every permutation manually.

There was also a structural bug: hiding Map **and** Status individually left
the `#top-right` container visible at `height: 30` but completely empty. The
remaining `#chat-area` didn't fill that dead space.

### What We Built

`mud_client/layout.py` is the single source of truth for panel topology:

```python
@dataclass
class PanelEntry:
    panel_id: str
    handle_id: str | None = None      # resize handle shown/hidden with the panel
    viewbar_id: str | None = None     # ViewBar button to dim when hidden
    container_id: str | None = None   # parent container to auto-hide when empty
```

Every panel is registered once. When `_set_panel_visible` runs, it:
1. Looks up the `PanelEntry` — if the ID doesn't exist, it fails loudly
2. Updates the panel's `display` state
3. Syncs the handle and ViewBar button (if any)
4. Calls `_sync_container` on the parent container — which auto-hides if all
   its children are hidden, and auto-shows when the first child reappears

No more dead space. No more dual-dict hunting.

### Named Presets

Instead of only allowing per-panel toggles (which cause the dead-space problem),
presets switch a meaningful configuration in one action:

| Preset      | Map | Status | Chat | When useful |
|-------------|-----|--------|------|-------------|
| `full`      | ✓   | ✓      | ✓    | Default; wide terminal |
| `no-map`    |     | ✓      | ✓    | Text-heavy MUDs where the ASCII map adds nothing |
| `chat-focus`|     |        | ✓    | Socialising; log on left, chat fills the right |
| `focus`     |     |        |      | Reading-only; full width game log |

Press **F5** to cycle through presets at runtime.

Presets only name leaf panels (`map-panel`, `status-panel`, `chat-area`).
Container visibility (`top-right`) is always derived automatically — when both
children are hidden the container disappears, when either returns it reappears.

---

## User Customisation — Current State

Users can already:
1. Change the **starting preset** with `active_preset = "no-map"` in `config.toml`
2. **Redefine** any built-in preset by adding it to `[layout.presets]`
3. **Add new presets** with any name, then cycle to them with F5

```toml
[layout]
active_preset = "no-map"   # launch directly into a specific view

[layout.presets]
# override an existing preset
no-map = ["status-panel", "chat-area"]

# add a completely new one
minimal = ["chat-area"]
combat  = ["status-panel"]
```

---

## Open Design Questions

### 1. Preset Key Bindings

Currently F5 cycles through all presets in order. Two alternative approaches:

**Option A — Named key bindings in config**
```toml
[layout.keybindings]
f5 = "full"
f6 = "no-map"
f7 = "focus"
```
Direct jump instead of cycling. Requires reserving F5–F9.

**Option B — Prefix number keys**
`1`–`4` jump to preset by position while focus is on the sidebar.
Familiar from browser tab switching. Doesn't steal global keys.

**Option C — Keep cycling (current)**
Simple, no config needed. Slightly awkward if you have many presets.

---

### 2. Per-Connection Layout Profiles

Different MUDs have different channel sets, map quality, and information
density. A profile system would let you say:

```toml
[connections.aardwolf]
host   = "aardwolf.com"
port   = 23
preset = "full"
triggers = { global = [...], ... }

[connections.batmud]
host   = "batmud.bat.org"
port   = 23
preset = "no-map"
```

On connect, the app automatically loads the matching profile. On disconnect,
it could revert to the default or stay put.

This is a config-shape question more than a layout question, but layout presets
make it cheap to implement once profiles exist.

---

### 3. Panel Slot System (Longer Term)

The current layout is fixed by `compose()`. Panels live in hard-wired DOM
positions. A slot system would let users describe *where* panels appear:

```toml
[layout.slots]
top-right-left   = "map-panel"
top-right-right  = "status-panel"
bottom-right     = "chat-area"
```

Implementation would require `compose()` to read the slot config and yield
widgets in the described order. The widget-ID → slot mapping would replace
the hard-coded `Horizontal(id="top-right")` structure.

**Constraints from Textual:**
- `compose()` runs once at startup; re-composing requires remounting the whole
  widget tree, which is expensive and loses scroll state
- There's no flex-shrink equivalent; hidden panels leave fixed-height dead
  space unless their container is also hidden — which the current `_sync_container`
  handles for the known topology but which becomes more complex with arbitrary slots

A pragmatic middle ground: support swapping which widget fills the map slot vs.
the status slot (so e.g. chat could appear top-right and status bottom-right),
without supporting fully arbitrary slot definitions.

---

### 4. Responsive Presets

Switch to a simpler preset automatically when the terminal is narrow:

```python
def on_resize(self, event: events.Resize) -> None:
    if event.size.width < 120 and self._active_preset == "full":
        self._apply_preset(self._presets["no-map"], notify=False)
```

This is a few lines in `app.py` once presets exist, which they now do.
The open question is whether auto-switching is confusing (layout changes
unexpectedly) vs. helpful (it just works on a small terminal).

A conservative version: only auto-switch on first launch, not mid-session.

---

### 5. Sidebar as a Panel Itself

The entire right pane (`#right-pane`) is already in `PANEL_REGISTRY` and
can be hidden with F10. A natural extension: let presets set `right-pane`
visible/hidden too, turning "focus" into a true full-screen mode without
requiring a separate F10 binding.

```toml
[layout.presets]
focus       = []                 # hides all sidebar panels
fullscreen  = ["right-pane"]     # hide the entire sidebar (F10 equivalent)
```

Currently `right-pane` is excluded from `PRESET_PANELS` deliberately, because
auto-hiding the sidebar when all its child panels are gone would be surprising
(it also contains the ModeStrip). If that's acceptable, `right-pane` could be
added to the preset vocabulary.

---

## Implementation Priority

| Change | Effort | Impact |
|--------|--------|--------|
| Named key bindings for presets (option A above) | Low | Medium — power users |
| Per-connection profiles | Medium | High — multi-MUD workflows |
| Responsive presets (auto-switch on narrow terminal) | Low | Low–medium |
| Panel slot system | High | High — full customisation |
| Sidebar as a preset panel | Low | Low |
