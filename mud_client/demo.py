"""
Placeholder data for widgets that aren't yet wired to live MUD data.

These are used by the sidebar (AffectsPane, PartyPane), the map panel
(initial ASCII map), and the manage panel (AliasManager, TriggerManager).
None of this is demo-mode specific — it's the default display state for
panels that will eventually receive data from GMCP or screen-scraping.
"""

ASCII_MAP = """\
  ╔═══╗
  ║ N ║
╔═╬═══╬═╗
║W║ @ ║E║
╚═╬═══╬═╝
  ║ S ║
  ╚═══╝

[dim]@ = you[/]"""

AFFECTS: list[tuple[str, str]] = [
    ("Shield", "[green]00:04:30[/]"), ("Haste",  "[yellow]00:01:15[/]"),
    ("Bless",  "[cyan]00:08:00[/]"),  ("Blind",  "[red]00:00:45[/]"),
    ("Fly",    "[blue]00:12:00[/]"),
]

PARTY: list[tuple[str, str]] = [
    ("Kira",  "[green]HP 320/320[/] [blue]MP 180/200[/]  Healer"),
    ("Brond", "[green]HP 450/500[/] [blue]MP  40/40[/]   Warrior"),
    ("You",   "[yellow]HP 210/300[/] [blue]MP 120/150[/]  Mage"),
]

MOCK_ALIASES: list[tuple[str, str, str]] = [
    ("n",   "north",      "Movement"), ("s",   "south",     "Movement"),
    ("e",   "east",       "Movement"), ("w",   "west",      "Movement"),
    ("u",   "up",         "Movement"), ("d",   "down",      "Movement"),
    ("k",   "kill",       "Combat"),   ("fl",  "flee",      "Combat"),
    ("l",   "look",       "Info"),     ("sc",  "score",     "Info"),
    ("inv", "inventory",  "Info"),     ("exa", "examine %1","Info"),
    ("hp",  "consider %1","Combat"),   ("wh",  "who",       "Social"),
    ("gt",  "gtell %0",   "Social"),
]

MOCK_TRIGGERS: list[tuple[str, str, str, bool]] = [
    (r"\[Global\]",        "Global tab",  "Gossip/global channel lines",        False),
    (r"\[Gossip\]",        "Global tab",  "Alternate gossip keyword",           False),
    (r"tells you:",        "Tell tab",    "Private tells to you",               False),
    (r"tell you:",         "Tell tab",    "Alternate tell phrasing",            False),
    (r"\[Auction\]",       "Auction tab", "Auction channel messages",           False),
    (r"\bsays?\b",         "Local tab",   "Local speech",                       False),
    (r"\bshouts?\b",       "Local tab",   "Local shouts",                       False),
    (r"You gain \d+ exp",  "(log only)",  "Experience gain notification",       False),
    (r"^HP:\s*\d",         "(gag)",       "Prompt line — suppress in main log", True),
]
