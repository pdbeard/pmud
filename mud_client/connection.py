from __future__ import annotations

import asyncio
import json
import re
from typing import Callable

_IAC  = 255
_WILL = 251
_WONT = 252
_DO   = 253
_DONT = 254
_SB   = 250
_SE   = 240
_NAWS = 31
_GMCP = 201
_NOP  = 241

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mGKHF]")
_HP_MP_RE = re.compile(
    r"[Hh][Pp][\s:]+(\d+)\s*/\s*(\d+)"
    r".*?[Mm][Pp][\s:]+(\d+)\s*/\s*(\d+)"
    r"(?:.*?[Mm][Vv][\s:]+(\d+)\s*/\s*(\d+))?"
)

_SPEEDWALK_RE = re.compile(r"^(\d*[nsewudNSEWUD])+$")
_DIR_MAP = {"n": "north", "s": "south", "e": "east",
            "w": "west",  "u": "up",    "d": "down"}


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def expand_speedwalk(cmd: str) -> list[str] | None:
    """Return expanded direction list, or None if not a speedwalk string."""
    if not _SPEEDWALK_RE.match(cmd):
        return None
    result: list[str] = []
    i = 0
    while i < len(cmd):
        count = 0
        while i < len(cmd) and cmd[i].isdigit():
            count = count * 10 + int(cmd[i])
            i += 1
        if i < len(cmd) and cmd[i].lower() in _DIR_MAP:
            result.extend([_DIR_MAP[cmd[i].lower()]] * max(1, count))
            i += 1
        else:
            return None
    return result or None


class TelnetConnection:
    def __init__(
        self,
        host: str,
        port: int,
        on_text: Callable[[str], None],
        on_connect: Callable[[], None] | None = None,
        on_disconnect: Callable[[], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_gmcp: Callable[[str, dict], None] | None = None,
        auto_reconnect: bool = False,
    ) -> None:
        self.host = host
        self.port = port
        self._on_text = on_text
        self._on_connect = on_connect
        self._on_disconnect = on_disconnect
        self._on_error = on_error
        self._on_gmcp = on_gmcp
        self.auto_reconnect = auto_reconnect
        self._writer: asyncio.StreamWriter | None = None
        self._buf = b""
        self._naws_w = 220
        self._naws_h = 50
        self._closed = False
        self._keepalive_task: asyncio.Task | None = None
        self._reconnect_attempt = 0

    def update_naws(self, w: int, h: int) -> None:
        self._naws_w = w
        self._naws_h = h
        if self._writer:
            self._writer.write(self._naws_payload(w, h))

    async def connect(self) -> None:
        self._closed = False
        delay = 1.0
        while not self._closed:
            try:
                reader, self._writer = await asyncio.open_connection(self.host, self.port)
                self._reconnect_attempt = 0
                if self._on_connect:
                    self._on_connect()
                self._keepalive_task = asyncio.create_task(self._keepalive_loop())
                await self._read_loop(reader)
            except Exception as exc:
                if self._on_error:
                    self._on_error(exc)
            finally:
                if self._keepalive_task:
                    self._keepalive_task.cancel()
                    self._keepalive_task = None

            if self._closed or not self.auto_reconnect:
                break

            self._reconnect_attempt += 1
            delay = min(30.0, delay * (2 ** min(self._reconnect_attempt - 1, 4)))
            await asyncio.sleep(delay)

        if self._on_disconnect:
            self._on_disconnect()

    async def send(self, text: str) -> None:
        if self._writer:
            self._writer.write((text + "\r\n").encode("utf-8", errors="replace"))
            await self._writer.drain()

    def close(self) -> None:
        self._closed = True
        if self._writer:
            self._writer.close()
            self._writer = None

    async def _keepalive_loop(self) -> None:
        while True:
            await asyncio.sleep(60)
            if self._writer:
                try:
                    self._writer.write(bytes([_IAC, _NOP]))
                    await self._writer.drain()
                except Exception:
                    break

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        try:
            while True:
                chunk = await reader.read(4096)
                if not chunk:
                    break
                self._buf += chunk
                self._buf, text = self._process_telnet(self._buf)
                if text:
                    self._on_text(text.replace("\r\n", "\n").replace("\r", "\n"))
        except Exception as exc:
            if self._on_error:
                self._on_error(exc)

    def _process_telnet(self, data: bytes) -> tuple[bytes, str]:
        out = bytearray()
        responses: list[bytes] = []
        i = 0
        while i < len(data):
            b = data[i]
            if b != _IAC:
                out.append(b)
                i += 1
                continue
            if i + 1 >= len(data):
                break
            cmd = data[i + 1]
            if cmd == _IAC:
                out.append(255)
                i += 2
            elif cmd in (_WILL, _WONT, _DO, _DONT):
                if i + 2 >= len(data):
                    break
                opt = data[i + 2]
                responses.extend(self._handle_option(cmd, opt))
                i += 3
            elif cmd == _SB:
                end = data.find(bytes([_IAC, _SE]), i + 2)
                if end == -1:
                    break
                subneg = data[i + 2: end]
                self._handle_subneg(subneg)
                i = end + 2
            else:
                i += 2
        if responses and self._writer:
            self._writer.write(b"".join(responses))
        return data[i:], out.decode("latin-1")

    def _handle_option(self, cmd: int, opt: int) -> list[bytes]:
        if cmd == _WILL:
            if opt == _NAWS:
                return [bytes([_IAC, _DO, opt]), self._naws_payload(self._naws_w, self._naws_h)]
            if opt == _GMCP:
                return [bytes([_IAC, _DO, opt])]
            return [bytes([_IAC, _DONT, opt])]
        if cmd == _DO:
            if opt == _NAWS:
                return [bytes([_IAC, _WILL, opt]), self._naws_payload(self._naws_w, self._naws_h)]
            if opt == _GMCP:
                return [bytes([_IAC, _WILL, opt])]
            return [bytes([_IAC, _WONT, opt])]
        return []

    def _handle_subneg(self, data: bytes) -> None:
        if not data or self._on_gmcp is None:
            return
        if data[0] != _GMCP:
            return
        payload = data[1:].decode("utf-8", errors="replace").strip()
        space = payload.find(" ")
        if space == -1:
            module, raw = payload, ""
        else:
            module, raw = payload[:space], payload[space + 1:]
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        try:
            self._on_gmcp(module, parsed)
        except Exception:
            pass

    @staticmethod
    def _naws_payload(w: int, h: int) -> bytes:
        def esc(n: int) -> bytes:
            return n.to_bytes(2, "big").replace(b"\xff", b"\xff\xff")
        return bytes([_IAC, _SB, _NAWS]) + esc(w) + esc(h) + bytes([_IAC, _SE])
