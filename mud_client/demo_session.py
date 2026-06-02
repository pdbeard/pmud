"""
DemoSession — simulated MUD server for offline testing.

Implements the same interface as TelnetConnection so MudApp never needs to
know which one it holds.  All output is emitted as ANSI-encoded text through
the on_text callback, passing through the app's normal trigger engine and
status-strip parser.

Activate with:  python3 mud.py demo
"""

from __future__ import annotations

import asyncio
import random
from io import StringIO
from itertools import cycle
from typing import Callable

from rich.console import Console


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ansi(markup: str) -> str:
    """Convert Rich markup to an ANSI-escaped string."""
    buf = StringIO()
    console = Console(file=buf, highlight=False, force_terminal=True,
                      width=200, no_color=False)
    console.print(markup, end="")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Demo world data (private to this module)
# ---------------------------------------------------------------------------

_ROOM_DESCS = [
    "[bold cyan]The Crossroads[/]",
    "[bold cyan]Darkwood Forest[/]",
    "[bold cyan]The Ruined Keep[/]",
    "[bold cyan]Muddy River Bank[/]",
    "[bold cyan]Dragon's Lair[/]",
]
_ROOM_EXITS = [
    "[dim]Exits: north south east[/]",
    "[dim]Exits: east west[/]",
    "[dim]Exits: north down[/]",
]
_ROOM_DESCS_PLAIN = [
    "The Crossroads", "Darkwood Forest", "The Ruined Keep",
    "Muddy River Bank", "Dragon's Lair",
]
_DESCRIPTIONS = [
    "  A dusty path leads into shadow.",
    "  The smell of damp earth fills the air.",
    "  Torchlight flickers on stone walls.",
]

_GAME_EVENTS = [
    "[yellow]A goblin scurries past you.[/]",
    "[red]You are attacked by a cave troll![/]",
    "[green]You gain 50 experience.[/]",
    "[white]Someone says 'Have you tried the inn?'[/]",
    "[magenta]The ground trembles beneath your feet.[/]",
    "[cyan]A cool breeze drifts through the trees.[/]",
    "[red]The troll hits you for 12 damage![/]",
    "[green]You hit the troll for 18 damage![/]",
    "[yellow]You find a gold coin on the ground.[/]",
    "[blue]It begins to rain softly.[/]",
]

# Chat messages include the channel marker so the trigger engine routes them.
# [[Global]] in Rich markup renders as the literal text [Global].
_CHAT_GLOBAL = [
    "[dim][[Global]][/] [cyan]Kira[/]: anyone need a healer for the keep?",
    "[dim][[Global]][/] [cyan]Brond[/]: just hit level 20!",
    "[dim][[Gossip]][/] [cyan]Zael[/]: selling enchanted sword, 500g",
    "[dim][[Gossip]][/] [cyan]Mira[/]: where is the dragon quest giver?",
]
_CHAT_LOCAL = [
    "The guard [dim]says[/] '[white]Move along, citizen.[/]'",
    "A merchant [dim]shouts[/] '[white]Fresh goods for sale![/]'",
]
_CHAT_TELLS = [
    "[magenta]Kira[/] [dim]tells you:[/] hey, want to party?",
    "[magenta]Zael[/] [dim]tells you:[/] that sword has +5 fire damage",
]
_CHAT_AUCTION = [
    "[dim][[Auction]][/] [yellow]Brond[/] auctions: [bold]Vorpal Blade[/] — opening bid 1000g",
    "[dim][[Auction]][/] [yellow]Mira[/] bids 1100g on Vorpal Blade",
]


# ---------------------------------------------------------------------------
# DemoSession
# ---------------------------------------------------------------------------

class DemoSession:
    """
    Simulates a MUD server.  Drop-in replacement for TelnetConnection:
    same constructor signature, same connect/send/close interface.
    """

    def __init__(
        self,
        on_text: Callable[[str], None],
        on_connect: Callable[[], None] | None = None,
        on_disconnect: Callable[[], None] | None = None,
    ) -> None:
        self._on_text       = on_text
        self._on_connect    = on_connect
        self._on_disconnect = on_disconnect
        self._running       = False
        self._task: asyncio.Task | None = None

        # Simulated character stats
        self._hp     = 210;  self._hp_max = 300
        self._mp     = 120;  self._mp_max = 150
        self._mv     = 80;   self._mv_max = 100

    # ------------------------------------------------------------------
    # Public interface (matches TelnetConnection)
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        self._running = True
        if self._on_connect:
            self._on_connect()
        self._emit(_ansi("[bold yellow]Demo mode[/] — run [dim]python3 mud.py <host> <port>[/] to connect for real."))
        self._emit(_ansi("[bold green]Connected to NukeFire MUD (simulated)[/]"))
        self._emit(_ansi("[dim]Type [bold]help[/] for available commands.[/]\n"))
        self._emit_prompt()
        self._task = asyncio.create_task(self._event_loop())

    async def send(self, text: str) -> None:
        cmd = text.strip()
        if cmd:
            self._process_command(cmd)

    def close(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        if self._on_disconnect:
            self._on_disconnect()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _emit(self, text: str) -> None:
        self._on_text(text + "\n")

    def _emit_prompt(self) -> None:
        """Emit a plain-text prompt that _HP_MP_RE will parse into the status strip."""
        self._on_text(
            f"HP: {self._hp}/{self._hp_max} "
            f"MP: {self._mp}/{self._mp_max} "
            f"MV: {self._mv}/{self._mv_max}\n"
        )

    def _process_command(self, cmd: str) -> None:
        lower = cmd.lower()

        if lower in ("n", "north", "s", "south", "e", "east",
                     "w", "west",  "u", "up",    "d", "down"):
            room_markup = random.choice(_ROOM_DESCS)
            self._emit(_ansi(f"\n{room_markup}"))
            self._emit(random.choice(_DESCRIPTIONS))
            self._emit(_ansi(random.choice(_ROOM_EXITS) + "\n"))
            self._mv = max(0, self._mv - random.randint(3, 8))

        elif lower == "look":
            self._emit(_ansi(f"\n{random.choice(_ROOM_DESCS)}"))
            self._emit(_ansi(random.choice(_ROOM_EXITS) + "\n"))

        elif lower == "help":
            self._emit(_ansi(
                "\n[bold]Commands:[/]  n/s/e/w/u/d  look  score  quit\n"
                "[dim]Speedwalk: 3n2es → north×3, east×2, south[/]\n"
            ))

        elif lower in ("score", "sc"):
            self._emit(_ansi(
                f"\n[bold]Name:[/] Adventurer    [bold]Level:[/] 12\n"
                f"[green]HP:[/]  {self._hp}/{self._hp_max}   "
                f"[blue]MP:[/]  {self._mp}/{self._mp_max}   "
                f"[cyan]MV:[/]  {self._mv}/{self._mv_max}\n"
                "[yellow]Gold:[/] 430       [bold]XP:[/] 8400/10000\n"
            ))

        elif lower in ("quit", "exit"):
            self._emit(_ansi("[bold red]Disconnecting from demo...[/]"))
            self.close()
            return

        else:
            self._emit(_ansi("[red]Huh?[/]  (demo — type [bold]help[/])"))

        self._emit_prompt()

    async def _event_loop(self) -> None:
        game_cycle  = cycle(_GAME_EVENTS)
        chat_cycle  = cycle([_CHAT_GLOBAL, _CHAT_LOCAL, _CHAT_TELLS, _CHAT_AUCTION])

        while self._running:
            try:
                await asyncio.sleep(random.uniform(2.5, 5.0))

                msg = next(game_cycle)
                self._emit(_ansi(msg))

                if "damage" in msg or "attacked" in msg:
                    self._hp = max(1,  self._hp - random.randint(8, 25))
                    self._mv = max(0,  self._mv - random.randint(2,  8))
                elif "gain" in msg and "experience" in msg:
                    self._mp = max(0,  self._mp - random.randint(5, 15))

                if random.random() < 0.15:
                    self._hp = min(self._hp_max, self._hp + random.randint(10, 30))
                    self._mp = min(self._mp_max, self._mp + random.randint(5,  20))
                    self._mv = min(self._mv_max, self._mv + random.randint(10, 25))
                    self._emit(_ansi("[dim green]You feel your body regenerate.[/]"))

                self._emit_prompt()

                await asyncio.sleep(random.uniform(1.0, 3.0))

                # Emit a chat line — the trigger engine routes it to the right tab
                pool = next(chat_cycle)
                self._emit(_ansi(random.choice(pool)))

            except asyncio.CancelledError:
                break
