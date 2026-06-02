# Aliases

Aliases let you type a short command that expands into something longer before it is sent to the MUD. They save keystrokes for things you type constantly, and can chain multiple commands together in a single keystroke.

---

## Creating an Alias

Open the **Manage** view (header button or `Ctrl+M`), select the **Aliases** tab, and press **Add**. Fill in three fields:

| Field | Description |
|-------|-------------|
| **Alias** | The short command you will type — e.g. `k` |
| **Expands To** | What gets sent instead — e.g. `kill` |
| **Category** | Optional grouping label for your own reference |

Press **Save**. The alias is active immediately and is saved to your current profile.

---

## Basic Shortcuts

The simplest use: a short word that expands to a longer one.

| You type | Gets sent |
|----------|-----------|
| `k goblin` | `kill goblin` |
| `h` | `heal` |
| `inv` | `inventory` |
| `qs` | `quaff sanctuary` |

When the expansion contains no argument placeholders, anything you type after the alias is automatically passed through.

```
alias:  h  →  heal
type:   h              sends: heal
type:   h self         sends: heal self
```

---

## Arguments

Use `%0`, `%1`, `%2`, … to refer to specific words you type after the alias.

| Placeholder | Refers to |
|-------------|-----------|
| `%0` | First word after the alias |
| `%1` | Second word after the alias |
| `%2` | Third word, and so on |

**Example — cast a spell at a target:**

```
alias:  cs  →  cast '%0' %1
type:   cs fireball dragon
sends:  cast 'fireball' dragon
```

**Example — two-target skill:**

```
alias:  rescue  →  rescue %0 from %1
type:   rescue frodo orc
sends:  rescue frodo from orc
```

If a placeholder refers to a word that wasn't provided, it is replaced with nothing (no error).

> **Note:** If your expansion contains *any* `%N` placeholder, the automatic passthrough of trailing arguments is disabled. Only the explicitly referenced words are used.

---

## Variables

Use `@name` to insert the current value of a game variable into a command.

The client automatically tracks some variables from the game:

| Variable | Value |
|----------|-------|
| `@hp` | Current hit points |
| `@hp_max` | Maximum hit points |
| `@mp` | Current mana |
| `@mp_max` | Maximum mana |
| `@mv` | Current movement |
| `@mv_max` | Maximum movement |
| `@room_name` | Current room name |
| `@target` | Current target (if set by a trigger) |

You can also set your own variables from the Variables panel in Manage view.

**Example — attack the current target:**

```
alias:  att  →  kill @target
type:   att
sends:  kill goblin        (if @target is "goblin")
```

**Example — check your stats:**

```
alias:  mystat  →  say I have @hp/@hp_max HP and @mp/@mp_max MP
type:   mystat
sends:  say I have 210/300 HP and 85/150 MP
```

Variables and argument placeholders can be combined:

```
alias:  healto  →  cast 'cure' @target;say Healing @target to %0
type:   healto full
sends:  cast 'cure' goblin
        say Healing goblin to full
```

---

## Multiple Commands

Put a semicolon (`;`) between commands in the expansion to send them one after another.

```
alias:  buff  →  cast 'shield';cast 'haste';cast 'bless'
type:   buff
sends:  cast 'shield'
        cast 'haste'
        cast 'bless'
```

Semicolons and arguments work together:

```
alias:  kc  →  kill %0;cast 'fireball' %0
type:   kc orc
sends:  kill orc
        cast 'fireball' orc
```

---

## Chaining Aliases

An alias can expand into another alias. The client resolves these recursively, up to **5 levels deep** to prevent infinite loops.

```
alias:  k    →  kill @target
alias:  kq   →  k;quaff healing

type:   kq
sends:  kill goblin     (k resolved to kill @target)
        quaff healing
```

---

## Enabling and Disabling

Each alias has an **enabled** flag. Disabling an alias leaves it in the list without deleting it — useful for situational setups (e.g. a dungeon-specific combat routine you don't need in town).

You can enable/disable aliases from the Aliases tab in Manage view.

---

## Categories

Categories are labels for your own organisation — they have no effect on how aliases work. Suggested uses:

| Category | Examples |
|----------|---------|
| `combat` | `k`, `kq`, `fl` (flee), `rescue` |
| `movement` | `goto`, `run`, custom speedwalk macros |
| `social` | `greet`, `wave`, common emotes |
| `admin` | `save`, `score`, `inv`, `eq` |
| `general` | Everything else |

Click the **Category** column header in the Aliases table to sort by category and see related aliases together. Click **Alias** to sort alphabetically.

---

## Profiles

Aliases are stored per profile. Switching profiles (header `◈ profile-name` button or `Ctrl+P`) loads that profile's aliases. This means you can have completely separate alias sets for different characters or MUDs.

Aliases are saved automatically when you switch profiles or quit. Press `Ctrl+S` at any time to save manually.

---

## Quick Reference

| Feature | Syntax | Example |
|---------|--------|---------|
| Simple shortcut | `word` | `k` → `kill` |
| Auto passthrough | *(no placeholders)* | `k goblin` → `kill goblin` |
| First argument | `%0` | `k %0` → `kill goblin` |
| Second argument | `%1` | `give %0 to %1` |
| Variable | `@name` | `kill @target` |
| Multi-command | `cmd1;cmd2` | `cast 'haste';cast 'bless'` |
| Alias chain | *(just call another alias)* | `buff;k` |
