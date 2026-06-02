from __future__ import annotations

from rich.segment import Segment
from rich.style import Style
from textual import events
from textual.strip import Strip
from textual.widget import Widget


class VerticalResizeHandle(Widget):
    DEFAULT_CSS = """
    VerticalResizeHandle { width: 1; height: 100%; background: $panel; }
    """

    def __init__(self, target_id: str, *, fix_right: bool = True,
                 container_id: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._target_id = target_id
        self._fix_right = fix_right
        self._container_id = container_id
        self._dragging = False
        self._hovered = False

    def render_line(self, y: int) -> Strip:
        mid = self.size.height // 2
        char = "↔" if y == mid else "│"
        if self.has_class("-grabbed"):
            color = "bright_white"
        elif self._hovered:
            color = "bright_cyan"
        else:
            color = "white" if y == mid else "grey50"
        return Strip([Segment(char, Style(color=color))])

    def on_mouse_enter(self) -> None:
        self._hovered = True;  self.refresh()

    def on_mouse_leave(self) -> None:
        self._hovered = False; self.refresh()

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._dragging = True
        self.add_class("-grabbed")
        self.capture_mouse()
        event.stop()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if not self._dragging:
            return
        target = self.app.query_one(f"#{self._target_id}")
        if self._fix_right:
            screen_w = self.app.screen.size.width
            new_w = max(10, min(screen_w - 10, screen_w - event.screen_x - 1))
        else:
            container = self.app.query_one(f"#{self._container_id}")
            new_w = max(5, event.screen_x - container.region.x - 1)
        target.styles.width = new_w

    def on_mouse_up(self, event: events.MouseUp) -> None:
        self._dragging = False
        self.remove_class("-grabbed")
        self.capture_mouse(False)


class HorizontalResizeHandle(Widget):
    DEFAULT_CSS = """
    HorizontalResizeHandle { width: 100%; height: 1; background: $panel; }
    """

    def __init__(self, target_id: str, container_id: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._target_id = target_id
        self._container_id = container_id
        self._dragging = False
        self._hovered = False

    def render_line(self, y: int) -> Strip:
        w = self.size.width
        mid = w // 2
        line = "─" * mid + "↕" + "─" * max(0, w - mid - 1)
        if self.has_class("-grabbed"):
            color = "bright_white"
        elif self._hovered:
            color = "bright_cyan"
        else:
            color = "white"
        return Strip([Segment(line, Style(color=color))])

    def on_mouse_enter(self) -> None:
        self._hovered = True;  self.refresh()

    def on_mouse_leave(self) -> None:
        self._hovered = False; self.refresh()

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self._dragging = True
        self.add_class("-grabbed")
        self.capture_mouse()
        event.stop()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if not self._dragging:
            return
        container = self.app.query_one(f"#{self._container_id}")
        new_h = max(3, event.screen_y - container.region.y - 1)
        self.app.query_one(f"#{self._target_id}").styles.height = new_h

    def on_mouse_up(self, event: events.MouseUp) -> None:
        self._dragging = False
        self.remove_class("-grabbed")
        self.capture_mouse(False)
