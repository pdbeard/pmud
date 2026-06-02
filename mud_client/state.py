from __future__ import annotations

import re
from typing import Any

_VAR_RE = re.compile(r"@(\w+)")

_TYPED_INT = frozenset({"hp", "hp_max", "mp", "mp_max", "mv", "mv_max"})
_TYPED_STR = frozenset({"room_name", "target"})


class GameState:
    """Holds live game state (stats, room, target) and user-defined variables."""

    def __init__(self) -> None:
        self.hp: int = 0
        self.hp_max: int = 0
        self.mp: int = 0
        self.mp_max: int = 0
        self.mv: int = 0
        self.mv_max: int = 0
        self.room_name: str = ""
        self.target: str = ""
        self._vars: dict[str, str] = {}

    def set(self, name: str, value: Any) -> None:
        if name in _TYPED_INT:
            object.__setattr__(self, name, int(value))
        elif name in _TYPED_STR:
            object.__setattr__(self, name, str(value))
        else:
            self._vars[name] = str(value)

    def get(self, name: str, default: str = "") -> str:
        if name in _TYPED_INT:
            return str(getattr(self, name, default))
        if name in _TYPED_STR:
            return str(getattr(self, name, default))
        return self._vars.get(name, default)

    def substitute(self, text: str) -> str:
        return _VAR_RE.sub(lambda m: self.get(m.group(1), m.group(0)), text)

    def persistent_vars(self) -> dict[str, str]:
        return dict(self._vars)

    def load_vars(self, data: dict[str, str]) -> None:
        self._vars.update({str(k): str(v) for k, v in data.items()})
