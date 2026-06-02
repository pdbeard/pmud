# MUD Client — Critical Examination: Connection, Triggers, Aliases, Variables, Custom Widgets

## Telnet Layer

**NAWS is hardcoded to 220×50.** The server uses this to decide how wide to format output, so if a player has a narrow terminal they'll get line wrapping that doesn't match the actual window. NAWS should reflect the real width of the game log pane, and be re-sent whenever the user drags the resize handle.

**`_process_telnet` is byte-by-byte and discards all subnegotiations.** The `_SB`…`_SE` block silently skips everything — GMCP, MSDP, MCCP are all thrown away. For now that's fine, but GMCP is exactly how modern MUDs deliver structured HP/MP/room data, making the fragile `_HP_MP_RE` regex unnecessary. This is where the biggest quality-of-life gain would come from.

**`chr(b)` on raw bytes is wrong for non-ASCII.** A MUD character name with a Latin-1 extended character (common on older MUDs) would be decoded as garbage because `chr(b)` maps byte 0xE9 to U+00E9 by accident, not by design. The buffer should be decoded as Latin-1 or UTF-8 explicitly, depending on what the server negotiates.

**`except Exception: pass` in `_read_loop` swallows everything.** A connection error, a cancelled task, a malformed packet — all silent. The user sees the disconnect callback fire but has no way to tell if it was a clean close, a network error, or a crash in `_process_telnet`.

**No reconnect, no keepalive, no connection timeout.** The connection either works or it doesn't and you get a disconnect message. Real clients retry on unexpected disconnects and send a keepalive (IAC NOP or a game-specific ping command) to detect dead connections before the server notices.

---

## Command Pipeline — the main gap

Right now the send path is:

```
user input → expand_speedwalk() → session.send()
```

For aliases, variables, and scripting to work, it needs to be a proper pipeline:

```
user input
  → alias expansion          (look up name, substitute %1 %2 etc.)
  → variable substitution    (@hp, @room, @target)
  → speedwalk expansion
  → script/action evaluation (if the alias body is a script, not a command)
  → send (one or many commands, possibly with delays)
```

None of the first three stages exist in the code. The alias table in the manage panel is display-only — typing `k` in the command input today sends the literal string `k` to the MUD.

---

## TriggerEngine — structurally too thin

The current engine has one data type: `(pattern, handler, gag)`. Every possible trigger action — route to chat, update the status strip, highlight a line, run an alias, set a variable — is crammed into the `handler` callable, and that callable is a closure hardcoded in `app.py`. The trigger is not data, it's code.

What's missing:

**No capture → variable binding.** A trigger can't say "when you see `You have (\d+) gold`, store that in `@gold`." You'd need named groups fed into a variable store. This is the foundation everything else builds on.

**No trigger priority or ordering guarantee.** The list is iterated in insertion order, which is insertion order in `_setup_triggers`. When triggers come from a config file they may interact in ways that depend on order, and there's no way to control it.

**No trigger groups.** Being able to enable/disable a whole set of triggers at once (e.g., a combat group that activates when you enter a fight) is essential for complex scripting.

**No multi-line triggers.** Some MUD output spans several lines — a room description followed by the exits line. Matching across lines requires accumulating a rolling window, which the current line-by-line loop in `_on_mud_text` can't do.

**No trigger that sends a command back.** A trigger that fires when HP drops below 20% and automatically types `cast heal self` is the most basic scripting primitive in any MUD client. Not possible today.

**Gag is all-or-nothing.** You can suppress a line entirely, but you can't rewrite it (strip a channel prefix, reformat a timestamp, change a colour).

---

## Aliases — don't exist at runtime

The manage panel shows aliases as a DataTable populated from `MOCK_ALIASES`. None of it is connected to anything. `AliasManager` edits have no effect; the alias store has no effect on the command pipeline.

For aliases to work you'd need:

- A runtime alias store (a dict or ordered list, not demo data)
- Expansion logic that runs before `send()`: match the first word of the input, replace with the expansion, substitute positional args (`%0` = everything, `%1` = first word, etc.)
- Recursive expansion (an alias can call another alias, with a depth limit to prevent loops)
- A way for triggers to fire aliases (so "when you're stunned, wait 2s then flee" is possible)

---

## Variables — don't exist

There's no variable system. The status strip stores `_hp_cur` as a Python attribute on a widget, not in any queryable store. That means:

- A trigger can't read current HP to decide whether to fire
- An alias can't reference `@target` set by a previous command
- There's no way to persist game state across sessions

A minimal variable store would be a dict held by the app (or a dedicated `GameState` class) that triggers can write and aliases can read. Textual's reactive system could expose key variables as reactive attributes that auto-update widgets when they change.

---

## Widgets — no external/custom panel path

Every panel is hardcoded in `compose()`. There's no mechanism for a user to say "show me a custom gauge that tracks my XP" or "add a second chat tab for a specific channel." For that you'd need:

- A widget registry that maps a name to a widget class
- A slot in the layout that can host any registered widget
- A way to configure which widget goes in which slot from `config.toml` or a manage screen

This connects back to the slot system explored in `LAYOUT.md`.

---

## What the design needs, in rough dependency order

```
1. Variable store         ← everything else reads/writes here
2. Alias pipeline         ← variable substitution + command expansion
3. Enhanced TriggerEngine ← capture groups, priorities, actions, multi-line
4. GMCP/MSDP parsing      ← structured data replaces fragile regex
5. Dynamic NAWS           ← correct terminal-size reporting
6. Widget registry        ← user-defined panels driven by config
7. Reconnect + error log  ← survivable connections
```

The variable store and alias pipeline are the highest-leverage items because they unlock everything above the connection layer without needing server cooperation. GMCP is the highest-leverage server-side item — once you have it, `_HP_MP_RE` and the screen-scraping trigger patterns for HP/MP become optional fallbacks rather than the only source of truth.
