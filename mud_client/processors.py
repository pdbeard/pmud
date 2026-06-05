from __future__ import annotations

import re
from typing import Callable

_AFX_START_RE  = re.compile(r'\+[-]+ Character Affects [-]+\+')
_AFX_ACTIVE_RE = re.compile(r'\+[-]+ Active Affects [-]+\+')
_AFX_END_RE    = re.compile(r'^\+-+\+\s*$')
_AFX_LINE_RE   = re.compile(r'^\s+\d+\s*\)\s+(.+)')


class AfxProcessor:
    """Detects and parses the afx command output block.

    Calls on_ready(affects) when a complete Active Affects section has been parsed.
    Set .silent = True before auto-sending afx to gag the output from the game log.
    """

    def __init__(self, on_ready: Callable[[list[tuple[str, str, str]]], None]) -> None:
        self._on_ready = on_ready
        self._state = "idle"      # idle | header | affects
        self._buffer: list[tuple[str, str, str]] = []
        self._lines_seen = 0
        self.silent = False

    def process(self, stripped: str, raw: str) -> bool:
        """Return True if this line should be gagged from the game log."""
        if self._state != "idle":
            self._lines_seen += 1
            if self._lines_seen > 200:
                self._reset()
            elif _AFX_END_RE.match(stripped):
                if self._state == "affects":
                    self._on_ready(self._buffer[:])
                self._reset()
            elif _AFX_ACTIVE_RE.search(stripped):
                self._state = "affects"
            elif self._state == "affects":
                m = _AFX_LINE_RE.match(stripped)
                if m:
                    parts = re.split(r'\s{2,}', m.group(1).rstrip(), maxsplit=2)
                    self._buffer.append((
                        parts[0].strip(),
                        parts[1].strip() if len(parts) > 1 else "",
                        parts[2].strip() if len(parts) > 2 else "",
                    ))
            return self.silent

        if _AFX_START_RE.search(stripped):
            self._state = "header"
            self._lines_seen = 0
            self._buffer.clear()
            return self.silent

        return False

    def _reset(self) -> None:
        self._state = "idle"
        self.silent = False
        self._buffer.clear()
