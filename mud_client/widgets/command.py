from __future__ import annotations

from collections import deque

from textual import events
from textual.widgets import Input


class CommandInput(Input):
    """Single-line command input with up/down arrow history navigation."""

    def __init__(self, history: deque[str], **kwargs) -> None:
        super().__init__(**kwargs)
        self._history = history
        self._history_idx = -1

    def on_key(self, event: events.Key) -> None:
        if event.key == "up":
            if self._history:
                self._history_idx = min(self._history_idx + 1, len(self._history) - 1)
                self.value = self._history[self._history_idx]
                self.cursor_position = len(self.value)
                event.prevent_default()
                event.stop()
        elif event.key == "down":
            if self._history_idx > 0:
                self._history_idx -= 1
                self.value = self._history[self._history_idx]
                self.cursor_position = len(self.value)
                event.prevent_default()
                event.stop()
            elif self._history_idx == 0:
                self._history_idx = -1
                self.value = ""
                event.prevent_default()
                event.stop()

    def push(self, cmd: str) -> None:
        if cmd:
            self._history.appendleft(cmd)
            self._history_idx = -1
