from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from mud_client.state import GameState


@dataclass
class Trigger:
    pattern: str
    flags: int = 0
    group: str = "default"
    priority: int = 50
    enabled: bool = True
    one_shot: bool = False
    gag: bool = False
    send: str | None = None
    capture: dict[str, str] = field(default_factory=dict)
    rewrite: str | None = None
    highlight: str | None = None
    call: Callable[[re.Match, str], None] | None = None
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    _compiled: re.Pattern = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._compiled = re.compile(self.pattern, self.flags)


class TriggerEngine:
    def __init__(self) -> None:
        self._triggers: list[Trigger] = []
        self._disabled_groups: set[str] = set()

    def add(self, trigger: Trigger) -> None:
        self._triggers.append(trigger)
        self._triggers.sort(key=lambda t: t.priority)

    def add_simple(self, pattern: str,
                   handler: Callable[[re.Match, str], None],
                   *, gag: bool = False, flags: int = 0) -> None:
        self.add(Trigger(pattern=pattern, flags=flags, gag=gag, call=handler))

    def get(self, trigger_id: str) -> Trigger | None:
        for t in self._triggers:
            if t.id == trigger_id:
                return t
        return None

    def remove(self, trigger_id: str) -> bool:
        for t in self._triggers:
            if t.id == trigger_id:
                self._triggers.remove(t)
                return True
        return False

    def user_triggers(self) -> list[Trigger]:
        return [t for t in self._triggers if t.call is None]

    def enable_group(self, group: str) -> None:
        self._disabled_groups.discard(group)

    def disable_group(self, group: str) -> None:
        self._disabled_groups.add(group)

    def to_dict_list(self) -> list[dict]:
        """Serialize user-defined triggers (skips programmatic call= triggers)."""
        result = []
        for t in self._triggers:
            if t.call is not None:
                continue
            result.append({
                "id": t.id,
                "pattern": t.pattern,
                "flags": t.flags,
                "group": t.group,
                "priority": t.priority,
                "enabled": t.enabled,
                "one_shot": t.one_shot,
                "gag": t.gag,
                "send": t.send,
                "capture": t.capture,
                "rewrite": t.rewrite,
                "highlight": t.highlight,
            })
        return result

    def load_from_dict_list(self, data: list[dict]) -> None:
        self._triggers = [t for t in self._triggers if t.call is not None]
        for d in data:
            try:
                self.add(Trigger(
                    pattern=d["pattern"],
                    flags=d.get("flags", 0),
                    group=d.get("group", "default"),
                    priority=d.get("priority", 50),
                    enabled=d.get("enabled", True),
                    one_shot=d.get("one_shot", False),
                    gag=d.get("gag", False),
                    send=d.get("send"),
                    capture=d.get("capture", {}),
                    rewrite=d.get("rewrite"),
                    highlight=d.get("highlight"),
                    id=d.get("id", str(uuid.uuid4())),
                ))
            except (KeyError, re.error):
                pass

    def process(self, line: str, state: GameState | None = None,
                raw_line: str | None = None,
                ) -> tuple[bool, str | None, list[str]]:
        """Return (gagged, modified_line_or_None, commands_to_send).

        line     — ANSI-stripped text used for matching
        raw_line — original line with ANSI codes, passed to call= callbacks
        """
        gagged = False
        modified: str | None = None
        sends: list[str] = []
        to_remove: list[Trigger] = []
        display = raw_line if raw_line is not None else line

        for trigger in self._triggers:
            if not trigger.enabled:
                continue
            if trigger.group in self._disabled_groups:
                continue
            m = trigger._compiled.search(line)
            if not m:
                continue

            if trigger.capture and state:
                for var_name, group_ref in trigger.capture.items():
                    try:
                        state.set(var_name, m.group(group_ref))
                    except (IndexError, re.error):
                        pass

            if trigger.call:
                try:
                    trigger.call(m, display)
                except Exception:
                    pass

            if trigger.gag:
                gagged = True

            if trigger.rewrite is not None:
                try:
                    modified = trigger._compiled.sub(trigger.rewrite, line)
                except Exception:
                    pass

            if trigger.highlight is not None:
                color = trigger.highlight
                modified = trigger._compiled.sub(
                    lambda mo: f"[{color}]{mo.group(0)}[/]", line
                )

            if trigger.send:
                cmd = trigger.send
                if state:
                    cmd = state.substitute(cmd)
                sends.append(cmd)

            if trigger.one_shot:
                to_remove.append(trigger)

        for t in to_remove:
            self._triggers.remove(t)

        return gagged, modified, sends
