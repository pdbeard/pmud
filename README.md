# MUD Client

A terminal-based MUD client built with [Textual](https://github.com/Textualize/textual).

## Requirements

- Python 3.10+
- Textual 8.x

```
pip install textual
```

## Running

```bash
# Open the UI and connect manually via the header bar
python3 mud.py

# Auto-connect on launch
python3 mud.py <host> [port]

# Run the built-in demo (no server needed)
python3 mud.py demo
```

## Configuration

Edit `config.toml` to set a default host/port, adjust layout dimensions, and define trigger patterns for routing MUD output to chat tabs.

## Keybindings

| Key | Action |
|-----|--------|
| `Escape` | Focus command input |
| `Ctrl+M` | Toggle manage panel |
| `Ctrl+Y` | Copy selection |
| `F1` | Toggle map + status |
| `F2` | Toggle map |
| `F3` | Toggle status |
| `F4` | Toggle chat |
| `F5` | Cycle layout preset |
| `F10` | Toggle sidebar |

## Layout Presets

Four built-in presets cycle with **F5**: `full`, `no-map`, `chat-focus`, `focus`. Custom presets can be defined in `config.toml`.
