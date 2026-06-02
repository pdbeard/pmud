# mud.py — Design Document

## Overview

A MUD client built entirely in Python using the Textual TUI framework. Direct asyncio
TCP connection with Telnet IAC negotiation. No external MUD client (tintin, blightmud)
required. Layout and triggers are configurable via `config.toml`.

---

## Architecture

```
MudApp (Textual App)
├── Left pane (game log + status strip + command input)
│   ├── MudLog          — scrollable ANSI log with drag-to-select
│   ├── StatusStrip     — inline HP/MP bars + tick countdown
│   └── CommandInput    — history-aware command entry
│
├── VerticalResizeHandle — drag to resize sidebar width
│
└── Right pane (sidebar)
    ├── ContentSwitcher
    │   ├── game-view
    │   │   ├── ViewBar     — show/hide individual panels
    │   │   ├── MapPanel    — ASCII map, close button
    │   │   ├── StatusPanel — Affects / Party tabs, close button
    │   │   └── ChatPanel   — Global / Local / Tell / Auction tabs, close button
    │   └── manage-view
    │       └── ManagePanel — Aliases / Triggers / Notes tabs
    └── ModeStrip       — vertical ⚔/⚙ switcher, docked right edge
```

Data flow:
- MUD server → TelnetConnection → TriggerEngine → MudLog / ChatPanel / StatusStrip
- Command input → speedwalk expansion → TelnetConnection / demo handler
- All MUD output also tee'd to a timestamped session log file

---

## Implemented Features

### Input History
Up/Down arrow keys cycle through the last 200 commands sent.  
Implemented in `CommandInput` (subclass of `Input`).

### HP/MP Status Strip
A persistent 1-line widget between the game log and command input showing:
- `HP ▓▓▓▓▓░░░ 210/300` — coloured progress bar + raw numbers
- `MP ▓▓▓▓░░░░ 120/150` — blue bar
- `⏱  42s` — tick countdown (turns red below 10s)

Populated by a regex trigger that parses common prompt formats.  
Demo mode fluctuates values to show the widget alive.

### Tick Timer
Built into `StatusStrip`. Counts down from 60s, resets when a regen/regeneration
message is detected. Turns red when < 10s remaining. Can be reset manually or by
trigger in `_setup_triggers`.

### Session Log
Every line of MUD output is written to `logs/session_YYYYMMDD_HHMMSS.log` with a
`[HH:MM:SS]` timestamp prefix. ANSI codes are stripped. File is opened on mount and
closed on unmount. Directory is created automatically.

### Speedwalk
Sending a command that matches `^(\d*[nsewudNSEWUD])+$` expands it before sending.  
Examples:
- `3n` → `north north north`
- `2ne2s` → `north east north east south south` (no, actually: north north east east south south)
- `nese2d` → `north east south east down down`

Numbers multiply the *immediately following* direction. Mixed-case accepted.

### Vertical ModeStrip
Replaces the horizontal ModeBar. A narrow (4-col) vertical strip docked to the right
edge of the sidebar, with `⚔` (Game) and `⚙` (Manage) icon buttons. Tooltips show
full labels on hover. Active mode highlighted in `$primary`.

### Panel Close & ViewBar
Each of MapPanel, StatusPanel, ChatPanel has an `×` close button in its header.
ViewBar shows Top / Map / Status / Chat toggle buttons; closed panels show as dimmed.

---

## Planned / Future Features

### GMCP / MSDP Support
Modern MUDs send structured JSON/key-value data over Telnet sub-negotiation (option
85 for MSDP, option 201 for GMCP). This would allow:
- Auto-populating the map from `Room.Info` packets
- Populating HP/MP/XP bars from `Char.Vitals` without regex hacks
- Party member data without screen-scraping

Implementation sketch:
1. Detect `WILL GMCP` (201) / `WILL MSDP` (85) in `_process_telnet`
2. Respond `DO GMCP`, send `Core.Hello` with client name/version
3. Request modules: `Core.Supports.Add ["Char 1", "Room 1", "Group 1"]`
4. Parse `SB GMCP <json> IAC SE` payloads and dispatch to handlers

### Add/Edit Forms for Aliases & Triggers
The Manage panel's Add and Edit buttons currently show a "not wired up" toast.
Next step: a `Screen` (modal overlay) with Input fields and validation:
- Alias: name field, expansion field, category dropdown
- Trigger: pattern field (with live regex test), routes-to dropdown, gag checkbox
Persistence: write back to `config.toml` or a separate `aliases.toml`.

### Macro Keys (F5–F9)
Configurable hotkeys that send a preset command or run a script.  
Could be stored in `config.toml` as `[macros]` and displayed in the Footer.

### Speedwalk Map Builder
Parse room name + exits from MUD output and maintain an in-memory graph.  
Render a live ASCII map from graph topology rather than a static placeholder.  
Would require MUD-specific parsing or GMCP Room data.

### Multiple MUD Sessions / Tabs
Run connections to multiple MUDs in parallel, switching between them in the left pane.
Each session gets its own MudLog and CommandInput; ChatPanels could be per-session.

### Search / Filter (Ctrl+F)
Incremental backward search through the main game log, highlighting matches inline.
Similar to less(1) / / searching.

---

## Configuration (config.toml)

```toml
[connection]
host = ""        # auto-connect on launch; blank = demo mode
port = 4000

[layout]
sidebar_width = 80
top_height    = 30
map_width     = 40

[triggers]
global  = ['\[Global\]', '\[Gossip\]']
local   = ['says?', 'shouts?']
tells   = ['tells you:', 'tell you:']
auction = ['\[Auction\]', '\[aauction\]']

# [macros]        (planned)
# f5 = "score"
# f6 = "inventory"
```

---

## Key Bindings

| Key       | Action                          |
|-----------|---------------------------------|
| Escape    | Focus command input             |
| Ctrl+Y    | Copy selected text              |
| Ctrl+M    | Toggle Game / Manage view       |
| ↑ / ↓     | Cycle command history (in input)|
| F1        | Toggle Map+Status area          |
| F2        | Toggle Map panel                |
| F3        | Toggle Status panel             |
| F4        | Toggle Chat area                |
| F10       | Toggle entire sidebar           |

---

## File Layout

```
textual/
├── mud.py          — main application
├── config.toml     — user configuration
├── DESIGN.md       — this file
└── logs/           — auto-created; one file per session
    └── session_YYYYMMDD_HHMMSS.log
```
