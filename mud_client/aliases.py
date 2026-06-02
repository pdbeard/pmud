from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mud_client.state import GameState

_ARG_RE = re.compile(r"%(\d+)")
MAX_DEPTH = 5


@dataclass
class Alias:
    name: str
    expansion: str
    category: str = "general"
    enabled: bool = True


class AliasStore:
    def __init__(self) -> None:
        self._aliases: dict[str, Alias] = {}

    def add(self, alias: Alias) -> None:
        self._aliases[alias.name] = alias

    def remove(self, name: str) -> bool:
        return self._aliases.pop(name, None) is not None

    def get_all(self) -> list[Alias]:
        return list(self._aliases.values())

    def to_dict_list(self) -> list[dict]:
        return [
            {"name": a.name, "expansion": a.expansion,
             "category": a.category, "enabled": a.enabled}
            for a in self._aliases.values()
        ]

    def load_from_dict_list(self, data: list[dict]) -> None:
        self._aliases.clear()
        for d in data:
            try:
                self.add(Alias(
                    name=d["name"],
                    expansion=d["expansion"],
                    category=d.get("category", "general"),
                    enabled=d.get("enabled", True),
                ))
            except (KeyError, TypeError):
                pass

    def expand(self, command: str, state: GameState | None = None,
               _depth: int = 0) -> list[str]:
        if _depth >= MAX_DEPTH:
            return [command]

        parts = command.split(None, 1)
        if not parts:
            return [command]
        word, rest = parts[0], parts[1] if len(parts) > 1 else ""

        alias = self._aliases.get(word)
        if alias is None or not alias.enabled:
            result = command
            if state:
                result = state.substitute(result)
            return [result]

        args = rest.split() if rest else []

        def replace_arg(m: re.Match) -> str:
            idx = int(m.group(1))
            return args[idx] if idx < len(args) else ""

        expanded = _ARG_RE.sub(replace_arg, alias.expansion)
        if rest and "%0" not in alias.expansion and not _ARG_RE.search(alias.expansion):
            expanded = f"{expanded} {rest}".strip()

        if state:
            expanded = state.substitute(expanded)

        result: list[str] = []
        for part in expanded.split(";"):
            part = part.strip()
            if part:
                result.extend(self.expand(part, state, _depth + 1))
        return result or [command]
