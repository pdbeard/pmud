from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import IO

from mud_client.parsing import strip_ansi


class SessionLog:
    """Timestamped session log that strips ANSI codes.

    The log file is created lazily on first write.  Old session files are
    pruned so that at most ``keep`` logs are retained (default 1).
    """

    def __init__(self, log_dir: Path, keep: int = 1) -> None:
        log_dir.mkdir(exist_ok=True)
        self._log_dir = log_dir
        self._keep = keep
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._path = log_dir / f"session_{ts}.log"
        self._file: IO[str] | None = None

    def _open(self) -> None:
        """Open the log file and prune old sessions."""
        try:
            self._file = open(self._path, "w", encoding="utf-8")
        except OSError:
            return
        # Prune: keep only the `_keep` most-recent session files (excluding current)
        existing = sorted(
            (p for p in self._log_dir.glob("session_*.log") if p != self._path),
            key=lambda p: p.stat().st_mtime,
        )
        for old in existing[:max(0, len(existing) - (self._keep - 1))]:
            try:
                old.unlink()
            except OSError:
                pass

    def write(self, line: str) -> None:
        if self._file is None:
            self._open()
        if self._file:
            ts = datetime.now().strftime("%H:%M:%S")
            print(f"[{ts}] {strip_ansi(line)}", file=self._file, flush=True)

    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None


class GmcpLog:
    """Logs every GMCP packet as a JSON line: {time, module, data}.

    Appends to a single rolling file (gmcp.log) so you accumulate packets
    across sessions and can grep for specific modules.
    """

    def __init__(self, log_dir: Path) -> None:
        log_dir.mkdir(exist_ok=True)
        self._path = log_dir / "gmcp.log"
        self._file: IO[str] | None = None

    def _open(self) -> None:
        try:
            self._file = open(self._path, "a", encoding="utf-8")
        except OSError:
            pass

    def write(self, module: str, data: dict) -> None:
        if self._file is None:
            self._open()
        if self._file:
            entry = {"t": datetime.now().strftime("%H:%M:%S"), "module": module, "data": data}
            print(json.dumps(entry), file=self._file, flush=True)

    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None
