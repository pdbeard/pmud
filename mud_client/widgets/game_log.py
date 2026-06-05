from __future__ import annotations

from rich.text import Text
from textual import events
from textual.strip import Strip
from textual.widget import Widget


class MudLog(Widget):
    can_focus = False
    DEFAULT_CSS = "MudLog { height: 1fr; background: transparent; }"

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._lines: list[Text] = []
        self._display: list[Text] = []
        self._wrap: bool = True
        self._auto_scroll: bool = True
        self._scroll_y: float = 0.0
        self._sel_anchor: int | None = None
        self._sel_end: int | None = None

    # ------------------------------------------------------------------
    # Write API
    # ------------------------------------------------------------------

    def write(self, markup: str) -> None:
        for part in markup.split("\n"):
            try:
                self._append(Text.from_markup(part))
            except Exception:
                self._append(Text(part))
        self._after_write()

    def write_ansi(self, raw: str) -> None:
        rich_text = Text.from_ansi(raw)
        plain = rich_text.plain
        start = 0
        for i, ch in enumerate(plain):
            if ch == "\n":
                self._append(rich_text[start:i])
                start = i + 1
        tail = rich_text[start:]
        if tail.plain:
            self._append(tail)
        self._after_write()

    # ------------------------------------------------------------------
    # Public controls
    # ------------------------------------------------------------------

    def toggle_wrap(self) -> bool:
        self._wrap = not self._wrap
        self._rebuild_display()
        self.refresh()
        return self._wrap

    @property
    def auto_scroll(self) -> bool:
        return self._auto_scroll

    @auto_scroll.setter
    def auto_scroll(self, value: bool) -> None:
        if value and not self._auto_scroll:
            self._scroll_y = self._bottom_y()
        self._auto_scroll = value
        self.refresh()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _cw(self) -> int:
        return self.content_size.width or self.size.width or 80

    def _ch(self) -> int:
        return self.content_size.height or self.size.height or 24

    def _wrap_line(self, text: Text, width: int) -> list[Text]:
        from rich.console import Console
        if width <= 0:
            return [text]
        console = Console(width=width, highlight=False)
        try:
            result = list(text.wrap(console, width))
            return result if result else [text]
        except Exception:
            return [text]

    def _append(self, text: Text) -> None:
        self._lines.append(text)
        if self._wrap:
            self._display.extend(self._wrap_line(text, self._cw()))
        else:
            self._display.append(text)

    def _rebuild_display(self) -> None:
        if self._wrap:
            w = self._cw()
            self._display = []
            for line in self._lines:
                self._display.extend(self._wrap_line(line, w))
        else:
            self._display = list(self._lines)

    def _bottom_y(self) -> float:
        return float(max(0, len(self._display) - self._ch()))

    def _after_write(self) -> None:
        if len(self._lines) > 2000:
            self._lines = self._lines[-2000:]
            self._rebuild_display()
        self.refresh()

    # ------------------------------------------------------------------
    # Textual hooks
    # ------------------------------------------------------------------

    def on_resize(self) -> None:
        if self._wrap:
            self._rebuild_display()
        self.refresh()

    def render_line(self, y: int) -> Strip:
        from rich.console import Console
        w = self._cw()
        lines = self._display

        if self._auto_scroll:
            start = max(0, len(lines) - self._ch())
        else:
            start = round(self._scroll_y)

        line_idx = y + start
        if not (0 <= line_idx < len(lines)) or w <= 0:
            return Strip.blank(w)

        rich_text = lines[line_idx].copy()

        sel = self._sel_range
        if sel is not None and sel[0] <= line_idx <= sel[1]:
            rich_text.stylize("on #264f78")

        console = Console(width=w, highlight=False)
        return Strip(list(rich_text.render(console, end=""))).crop_extend(0, w, None)

    # ------------------------------------------------------------------
    # Scroll handling
    # ------------------------------------------------------------------

    def on_mouse_scroll_up(self, event: events.MouseScrollUp) -> None:
        if self._auto_scroll:
            self._auto_scroll = False
            self._scroll_y = self._bottom_y()
        self._scroll_y = max(0.0, self._scroll_y - 3)
        event.stop()
        self.refresh()

    def on_mouse_scroll_down(self, event: events.MouseScrollDown) -> None:
        if not self._auto_scroll:
            new_y = min(self._bottom_y(), self._scroll_y + 3)
            self._scroll_y = new_y
            if round(new_y) >= round(self._bottom_y()):
                self._auto_scroll = True
            self.refresh()
        event.stop()

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------

    def _line_at(self, screen_y: int) -> int:
        if self._auto_scroll:
            start = max(0, len(self._display) - self._ch())
        else:
            start = round(self._scroll_y)
        return max(0, min(screen_y + start, len(self._display) - 1))

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._sel_anchor = self._line_at(event.y)
        self._sel_end = self._sel_anchor
        self.refresh()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if event.button != 0:
            if self._auto_scroll:
                self._auto_scroll = False
                self._scroll_y = self._bottom_y()
            self._sel_end = self._line_at(event.y)
            self.refresh()

    def clear_selection(self) -> None:
        self._sel_anchor = None
        self._sel_end = None
        self._auto_scroll = True
        self.refresh()

    def has_selection(self) -> bool:
        return self._sel_range is not None

    def get_selected_text(self) -> str:
        sel = self._sel_range
        lines = self._display[sel[0]:sel[1] + 1] if sel else self._display
        return "\n".join(ln.plain for ln in lines)

    @property
    def _sel_range(self) -> tuple[int, int] | None:
        if self._sel_anchor is None or self._sel_end is None:
            return None
        return min(self._sel_anchor, self._sel_end), max(self._sel_anchor, self._sel_end)
