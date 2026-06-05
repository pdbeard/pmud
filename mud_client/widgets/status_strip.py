from __future__ import annotations

from textual.css.query import NoMatches
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Button, Label

# Base colors for each stat at high values (lighter than the stock terminal colors)
_HP_COLOR  = "#87d787"   # light green
_MP_COLOR  = "#87afd7"   # light blue
_MV_COLOR  = "#87d7d7"   # light cyan


def _stat_color(ratio: float, base: str) -> str:
    """Return bar color: base when healthy, yellow when low, red when critical."""
    if ratio > 0.50:
        return base
    elif ratio > 0.25:
        return "yellow"
    else:
        return "red"


class StatusStrip(Widget):
    """Persistent 1-line bar: HP, MP, MV bars and tick countdown."""

    DEFAULT_CSS = """
    StatusStrip {
        height: 1;
        background: $panel;
        width: 100%;
        layout: horizontal;
    }
    StatusStrip > Label {
        height: 1;
        width: 1fr;
        background: transparent;
        padding: 0 1;
    }
    StatusStrip > Button {
        height: 1;
        min-width: 6;
        border: none;
        background: $panel-darken-1;
        padding: 0 1;
        margin: 0;
        color: $text-muted;
    }
    StatusStrip > Button.-active {
        background: $primary-darken-2;
        color: $text;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._hp_cur = 0
        self._hp_max = 300
        self._mp_cur = 0
        self._mp_max = 150
        self._mv_cur = 0
        self._mv_max = 100
        self._tick   = 60

    def compose(self) -> ComposeResult:
        yield Label("", id="ss-label")
        yield Button("WRAP", id="ss-wrap", classes="-active")
        yield Button("LOCK", id="ss-lock")

    def on_mount(self) -> None:
        self.set_interval(1.0, self._countdown)
        self._refresh()

    def _countdown(self) -> None:
        if self._tick > 0:
            self._tick -= 1
        self._refresh()

    def reset_tick(self) -> None:
        self._tick = 60
        self._refresh()

    def update_hp(self, cur: int, max_: int) -> None:
        self._hp_cur = cur
        self._hp_max = max_
        self._refresh()

    def update_mp(self, cur: int, max_: int) -> None:
        self._mp_cur = cur
        self._mp_max = max_
        self._refresh()

    def update_mv(self, cur: int, max_: int) -> None:
        self._mv_cur = cur
        self._mv_max = max_
        self._refresh()

    def _bar(self, cur: int, max_: int, base: str, width: int = 8) -> str:
        ratio = cur / max_ if max_ > 0 else 0
        color = _stat_color(ratio, base)
        n = round(ratio * width)
        return f"[{color}]{'▓' * n}[/][grey30]{'░' * (width - n)}[/]"

    def _refresh(self) -> None:
        hp_ratio = self._hp_cur / self._hp_max if self._hp_max else 0
        mp_ratio = self._mp_cur / self._mp_max if self._mp_max else 0
        mv_ratio = self._mv_cur / self._mv_max if self._mv_max else 0
        hc = _stat_color(hp_ratio, _HP_COLOR)
        mc = _stat_color(mp_ratio, _MP_COLOR)
        vc = _stat_color(mv_ratio, _MV_COLOR)
        tc = "red" if self._tick < 10 else "yellow"

        markup = (
            f"[bold {hc}]HP[/] {self._bar(self._hp_cur, self._hp_max, _HP_COLOR)}"
            f" [dim]{self._hp_cur}/{self._hp_max}[/]  "
            f"[bold {mc}]MP[/] {self._bar(self._mp_cur, self._mp_max, _MP_COLOR)}"
            f" [dim]{self._mp_cur}/{self._mp_max}[/]  "
            f"[bold {vc}]MV[/] {self._bar(self._mv_cur, self._mv_max, _MV_COLOR)}"
            f" [dim]{self._mv_cur}/{self._mv_max}[/]  "
            f"[bold {tc}]Tick[/] [{tc}]{self._tick:>3}s[/]"
        )
        try:
            self.query_one("#ss-label", Label).update(markup)
        except NoMatches:
            pass
