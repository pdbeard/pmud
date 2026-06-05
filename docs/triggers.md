# Triggers

Triggers watch every line of text arriving from the MUD and react automatically — sending a command, routing a line to a chat tab, rewriting or hiding output, or highlighting a match in color.

---

## Creating a Trigger

Open the **Manage** view (header button or `Ctrl+M`), select the **Triggers** tab, and press **Add**.

| Field | Description |
|-------|-------------|
| **Pattern** | A regular expression matched against incoming lines |
| **Group** | Optional label for bulk enable/disable — default is `default` |
| **Send** | Command sent to the MUD when the pattern matches |
| **Rewrite** | Replace the matched portion with this text (regex substitution) |
| **Highlight** | Wrap the match in a Rich color, e.g. `bold red` or `green` |
| **Priority** | Lower numbers fire first — default is `50` |
| **Gag** | Hide the line entirely instead of displaying it |
| **One-shot** | Delete the trigger automatically after it fires once |
| **Case insensitive** | Match regardless of upper/lower case |
| **Enabled** | Uncheck to disable without deleting |

Press **Save**. The trigger is active immediately and is saved to your current profile.

---

## Patterns

Patterns are Python regular expressions matched against the plain text of each incoming line (ANSI color codes are stripped before matching).

```
\[Global\]          matches lines containing "[Global]"
^You are hungry\.$  matches only that exact line
tells you:          matches any line containing "tells you:"
(\d+)/(\d+) hp      matches a health prompt like "210/300 hp"
```

Metacharacters like `[`, `]`, `(`, `)`, `.` must be escaped with `\` if you want them treated as literal characters. The editor validates the pattern and shows an error if it is not valid before saving.

---

## Routing Lines to Chat Tabs

The chat panel has four tabs — **Global**, **Local**, **Tell**, and **Auction** — populated by triggers defined in `config.toml`. Lines matching those patterns are copied to the appropriate tab while still appearing in the main log.

```toml
[triggers]
global  = ['\[Global\]', '\[Gossip\]']
local   = ['says?', 'shouts?']
tells   = ['tells you:', 'tell you:']
auction = ['\[Auction\]', '\[aauction\]']
```

Edit these patterns in `config.toml` to match your MUD's channel format. Patterns are case-sensitive by default; add `(?i)` at the start of a pattern for case-insensitive matching.

---

## Sending Commands

Set **Send** to a command that will be sent to the MUD whenever the trigger fires.

Use `@variable` to substitute the current value of a game variable into the command:

| Variable | Value |
|----------|-------|
| `@hp` | Current hit points |
| `@hp_max` | Maximum hit points |
| `@mp` | Current mana |
| `@mp_max` | Maximum mana |
| `@mv` | Current movement |
| `@mv_max` | Maximum movement |
| `@target` | Current target (if set by a capture trigger) |

**Example — auto-flee when a specific message appears:**

```
pattern: You are too exhausted to continue
send:    flee
```

**Example — drink a potion when low on mana:**

```
pattern: (?i)you feel your magic fading
send:    quaff mana
```

---

## Capturing Variables

Use named capture groups in the pattern to save values to game variables. In the **Capture** field (set via profile JSON for now), map a variable name to a group name or number.

**Example — capture the target's name from combat output:**

```
pattern: You begin fighting (?P<name>\w+)
capture: target → name
```

After this fires, `@target` holds the captured name and can be used in alias expansions or other trigger sends.

---

## Rewriting Lines

Set **Rewrite** to replace the matched text in the main log. The value is used as the replacement string in a `re.sub()` call, so regex backreferences like `\1` work.

**Example — shorten a verbose prompt:**

```
pattern: Your status: (\d+) hit points, (\d+) mana
rewrite: HP:\1  MP:\2
```

If both **Rewrite** and **Highlight** are set, highlight takes precedence.

---

## Highlighting

Set **Highlight** to a Rich color name to colorize every match on the line. The rest of the line is displayed normally.

Common values:

| Value | Result |
|-------|--------|
| `bold red` | Bold red text |
| `bold yellow` | Bold yellow text |
| `green` | Green text |
| `bold white on red` | White text on a red background |

**Example — highlight your character's name:**

```
pattern: Frodo
highlight: bold yellow
```

---

## Gagging Lines

Enable **Gag** to suppress a line entirely — it will not appear in the main log. Gagged lines still fire other trigger actions (send, capture) before being hidden.

**Example — hide repetitive status spam:**

```
pattern: \[Tick\] Time passes\.
gag: yes
```

---

## One-Shot Triggers

Enable **One-shot** to have the trigger delete itself after firing once. Useful for actions that should only happen at a specific moment, like responding to a login prompt.

```
pattern: Enter your password:
send:    mypassword
one-shot: yes
```

---

## Groups

Every trigger belongs to a group (default: `default`). Groups let you enable or disable a set of related triggers together from an alias or another trigger's send command.

Triggers in the same group share an on/off state — disabling the group suspends all triggers in it without deleting them.

Suggested group names:

| Group | Contents |
|-------|----------|
| `combat` | Auto-flee, healing, combat messages |
| `social` | Chat routing, tells |
| `login` | Login sequence one-shots |
| `default` | Everything else |

---

## Priority

When multiple triggers match the same line, they fire in priority order — lower numbers first. The default is `50`.

Use priority to control which trigger acts first when patterns overlap. For example, a gag trigger at priority `10` will suppress a line before a highlight trigger at priority `50` gets a chance to colorize it.

---

## Profiles

Triggers are stored per profile. Switching profiles (header `◈ profile-name` button or `Ctrl+P`) loads that profile's triggers. You can maintain completely separate trigger sets for different characters or MUDs.

Triggers are saved automatically when you switch profiles or quit. Press `Ctrl+S` at any time to save manually.

---

## Quick Reference

| Feature | Field | Notes |
|---------|-------|-------|
| Route to chat tab | `config.toml [triggers]` | Global, Local, Tell, Auction |
| Send a command | **Send** | Supports `@variable` substitution |
| Hide a line | **Gag** | Line still captures and sends |
| Colorize a match | **Highlight** | Rich color name |
| Replace text | **Rewrite** | `re.sub` replacement string |
| Save a value | **Capture** | Named group → variable |
| Fire once | **One-shot** | Auto-deletes after first match |
| Suspend a set | **Group** | Enable/disable by group name |
| Ordering | **Priority** | Lower fires first; default 50 |
