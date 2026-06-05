from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

_BASE = Path.home() / ".mud_client" / "profiles"
_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")


@dataclass
class Profile:
    name: str
    display_name: str = ""
    host: str = ""
    port: int = 23
    auto_connect: bool = False

    def is_valid_name(name: str) -> bool:
        return bool(_NAME_RE.match(name))


class ProfileStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        self._base = base_dir or _BASE
        self._base.mkdir(parents=True, exist_ok=True)
        if not (self._base / "default" / "profile.json").exists():
            self._write_profile(Profile(name="default"))

    # ------------------------------------------------------------------
    # Profile CRUD
    # ------------------------------------------------------------------

    def list_names(self) -> list[str]:
        names = sorted(
            d.name for d in self._base.iterdir()
            if d.is_dir() and (d / "profile.json").exists()
        )
        return names or ["default"]

    def load(self, name: str) -> Profile:
        path = self._base / name / "profile.json"
        if not path.exists():
            return Profile(name=name)
        with open(path) as f:
            d = json.load(f)
        return Profile(
            name=d.get("name", name),
            display_name=d.get("display_name", ""),
            host=d.get("host", ""),
            port=int(d.get("port", 23)),
            auto_connect=bool(d.get("auto_connect", False)),
        )

    def save(self, profile: Profile) -> None:
        self._write_profile(profile)

    def create(self, name: str) -> Profile:
        profile = Profile(name=name)
        self._write_profile(profile)
        return profile

    def delete(self, name: str) -> None:
        if name == "default":
            return
        d = self._base / name
        if d.exists():
            shutil.rmtree(d)

    def _write_profile(self, profile: Profile) -> None:
        d = self._base / profile.name
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "profile.json", "w") as f:
            json.dump(asdict(profile), f, indent=2)

    # ------------------------------------------------------------------
    # Per-profile data files
    # ------------------------------------------------------------------

    def _path(self, name: str, filename: str) -> Path:
        return self._base / name / filename

    def _read_json(self, name: str, filename: str, default):
        p = self._path(name, filename)
        if not p.exists():
            return default
        with open(p) as f:
            return json.load(f)

    def _write_json(self, name: str, filename: str, data) -> None:
        p = self._path(name, filename)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w") as f:
            json.dump(data, f, indent=2)

    def load_aliases(self, name: str) -> list[dict]:
        return self._read_json(name, "aliases.json", [])

    def save_aliases(self, name: str, data: list[dict]) -> None:
        self._write_json(name, "aliases.json", data)

    def load_triggers(self, name: str) -> list[dict]:
        return self._read_json(name, "triggers.json", [])

    def save_triggers(self, name: str, data: list[dict]) -> None:
        self._write_json(name, "triggers.json", data)

    def load_variables(self, name: str) -> dict[str, str]:
        return self._read_json(name, "variables.json", {})

    def save_variables(self, name: str, data: dict[str, str]) -> None:
        self._write_json(name, "variables.json", data)

    def load_map(self, name: str) -> list[dict]:
        return self._read_json(name, "map.json", [])

    def save_map(self, name: str, data: list[dict]) -> None:
        self._write_json(name, "map.json", data)

    def load_notes(self, name: str) -> str:
        p = self._path(name, "notes.txt")
        return p.read_text() if p.exists() else ""

    def save_notes(self, name: str, text: str) -> None:
        p = self._path(name, "notes.txt")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
