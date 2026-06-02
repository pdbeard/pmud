from __future__ import annotations

from rich.text import Text
from textual import events
from textual.geometry import Size
from textual.scroll_view import ScrollView
from textual.strip import Strip


class MudLog(ScrollView):
    can_focus = False
    DEFAULT_CSS = "MudLog { height: 1fr; background: transparent; }"

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._lines: list[Text] = []
        self._sel_anchor: int | None = None
        self._sel_end: int | None = None
        self._auto_scroll = True

    def write(self, markup: str) -> None:
        for part in markup.split("\n"):
            try:
                self._lines.append(Text.from_markup(part))
            except Exception:
                self._lines.append(Text(part))
        self._trim_and_update()

    def write_ansi(self, raw: str) -> None:
        rich_text = Text.from_ansi(raw)
        plain = rich_text.plain
        start = 0
        for i, ch in enumerate(plain):
            if ch == "\n":
                self._lines.append(rich_text[start:i])
                start = i + 1
        tail = rich_text[start:]
        if tail.plain:
            self._lines.append(tail)
        self._trim_and_update()

    def _trim_and_update(self) -> None:
        if len(self._lines) > 2000:
            self._lines = self._lines[-2000:]
        self.virtual_size = Size(self.size.width or 80, len(self._lines))
        if self._auto_scroll:
            self.scroll_end(animate=False)
        self.refresh()

    def has_selection(self) -> bool:
        return self._sel_range is not None

    def get_selected_text(self) -> str:
        sel = self._sel_range
        lines = self._lines[sel[0]:sel[1] + 1] if sel else self._lines
        return "\n".join(ln.plain for ln in lines)

    def clear_selection(self) -> None:
        self._sel_anchor = None
        self._sel_end = None
        self._auto_scroll = True
        self.refresh()

    @property
    def _sel_range(self) -> tuple[int, int] | None:
        if self._sel_anchor is None or self._sel_end is None:
            return None
        return min(self._sel_anchor, self._sel_end), max(self._sel_anchor, self._sel_end)

    def _line_at(self, screen_y: int) -> int:
        idx = screen_y + self.scroll_offset.y
        return max(0, min(idx, len(self._lines) - 1))

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._sel_anchor = self._line_at(event.y)
        self._sel_end = self._sel_anchor
        self._auto_scroll = False
        self.refresh()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if event.button != 0:
            self._sel_end = self._line_at(event.y)
            self.refresh()

    def on_resize(self) -> None:
        self.virtual_size = Size(self.size.width or 80, len(self._lines))

    def render_line(self, y: int) -> Strip:
        from rich.console import Console
        width = self.size.width
        line_idx = y + self.scroll_offset.y
        if line_idx < 0 or line_idx >= len(self._lines) or width <= 0:
            return Strip.blank(width)
        rich_text = self._lines[line_idx].copy()
        sel = self._sel_range
        if sel is not None and sel[0] <= line_idx <= sel[1]:
            rich_text.stylize("on #264f78")
        rich_text.truncate(width, overflow="fold")
        console = Console(width=width, highlight=False)
        return Strip(list(rich_text.render(console, end=""))).crop_extend(0, width, None)
