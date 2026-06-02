# Profiles

A profile is a saved set of everything specific to one character or MUD server: connection details, aliases, triggers, variables, and notes. Profiles let you switch between multiple characters or games instantly without reconfiguring anything.

---

## Where Profiles Are Stored

Profiles live in `~/.mud_client/profiles/`, one folder per profile:

```
~/.mud_client/profiles/
├── default/
│   ├── profile.json      ← always present; created on first launch
│   ├── aliases.json      ← created when you first save an alias
│   ├── triggers.json     ← created when you first save a trigger
│   ├── variables.json    ← created when you first save a variable
│   └── notes.txt         ← created when you first save notes
└── mymage/
    └── profile.json
```

Files are created on demand — a brand new profile only has `profile.json` until you add data to it. Each file is plain text (JSON or plain text) so you can back them up, version-control them, or copy them between machines.

---

## The Default Profile

A profile named `default` is created automatically the first time you launch the client. It cannot be deleted. If you only play one character on one MUD, you may never need another profile.

---

## Creating a Profile

Click the **◈ profile-name** button in the header bar (or press `Ctrl+P`) to open the profile switcher.

Type a name in the **new profile name** field and press **Create**. Profile names may contain letters, digits, hyphens, and underscores, and must start with a letter or digit. Examples: `warrior`, `my-mage`, `pkill_alt`.

Creating a profile immediately switches to it. The new profile starts empty — no aliases, triggers, variables, or notes.

---

## Switching Profiles

Open the profile switcher (`Ctrl+P` or click **◈ profile-name**). Your current profile is marked with `●`. Select a different profile from the list and press **Switch**.

What happens when you switch:

1. Your current profile is saved (aliases, triggers, variables, notes, connection info)
2. The new profile's data is loaded
3. The host and port fields in the header update to match the new profile's last-used server
4. If the profile has **auto-connect** enabled and a saved host, the client connects automatically

---

## What Each Profile Stores

| Data | Saved where | Notes |
|------|-------------|-------|
| Host & port | `profile.json` | Updated automatically each time you connect |
| Aliases | `aliases.json` | Full alias list including expansions and categories |
| Triggers | `triggers.json` | User-defined triggers only (built-in chat routing is not saved here) |
| Variables | `variables.json` | Persistent user variables — not live stats like HP/MP |
| Notes | `notes.txt` | Whatever you typed in the Notes panel |

Live game state (current HP, MP, movement, room name) is never saved — it's always populated fresh from the server when you connect.

---

## Saving

Profiles are saved automatically:

- When you switch to a different profile
- When you quit the client

To save manually at any time, press **Ctrl+S**. The header will briefly confirm the save.

It is good practice to save before disconnecting from a long session, in case the client closes unexpectedly.

---

## Connection Info

The host and port you connect to are saved back to your profile each time you press **Connect**. Next time you load that profile, the host and port fields will already be filled in.

This means setting up a new character is as simple as:

1. Create a profile for that character
2. Enter the host and port and connect
3. From then on, loading that profile pre-fills the connection

---

## Auto-Connect

If you want the client to connect immediately when a profile loads, enable **auto-connect** in the profile. This is useful if you only ever use one MUD on that profile.

Auto-connect is currently set by editing `profile.json` directly:

```json
{
  "name": "mywarrior",
  "host": "mymud.example.com",
  "port": 4000,
  "auto_connect": true
}
```

---

## Deleting a Profile

Open the profile switcher (`Ctrl+P`), select the profile you want to remove, and press **Delete**. Two restrictions apply:

- The `default` profile cannot be deleted
- You cannot delete the profile you are currently on — switch away first

Deletion is permanent. There is no undo. Back up `~/.mud_client/profiles/profilename/` first if you want to keep the data.

---

## Sharing and Backing Up

Because each profile is a plain folder of text files, you can:

- **Back up** a profile by copying its folder
- **Restore** by copying it back
- **Share** aliases or triggers with another player by sending them the relevant JSON file
- **Sync** across machines with a tool like rsync or by putting `~/.mud_client/` in a cloud-synced folder

To import aliases from another player, copy their `aliases.json` into your profile folder and reload the client (or switch profiles and switch back).

---

## Multiple Characters on the Same MUD

Create one profile per character. Each gets its own alias set and trigger configuration, which is useful when characters have different class abilities, different combat routines, or different chat channel preferences.

```
profiles/
├── tank_warrior/     ← rescue macros, defensive triggers
├── fire_mage/        ← spell aliases, mana-watch triggers
└── healer/           ← heal aliases, party HP triggers
```

---

## Quick Reference

| Action | How |
|--------|-----|
| Open profile switcher | `Ctrl+P` or click **◈ name** in header |
| Create profile | Type name → **Create** in switcher |
| Switch profile | Select in list → **Switch** |
| Save current profile | `Ctrl+S` |
| Delete a profile | Select in switcher → **Delete** (not default, not active) |
| Profile storage location | `~/.mud_client/profiles/` |
