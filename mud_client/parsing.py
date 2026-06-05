from __future__ import annotations

import re

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mGKHF]")

HP_MP_RE = re.compile(
    r"[Hh][Pp][\s:]+(\d+)\s*/\s*(\d+)"
    r".*?[Mm][Pp][\s:]+(\d+)\s*/\s*(\d+)"
    r"(?:.*?[Mm][Vv][\s:]+(\d+)\s*/\s*(\d+))?"
)


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)
