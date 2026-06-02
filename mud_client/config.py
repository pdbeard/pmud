from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LayoutConfig:
    sidebar_width: int = 80
    top_height: int = 30
    map_width: int = 40
    active_preset: str = "full"
    presets: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class ConnectionConfig:
    host: str = ""
    port: int = 4000


@dataclass
class TriggersConfig:
    global_: list[str] = field(default_factory=lambda: [r"\[?[Gg]lobal\]?", r"\[?[Gg]ossip\]?"])
    local: list[str] = field(default_factory=lambda: [r"^(Someone|.*) (?:says?|shouts?|exclaims?)"])
    tells: list[str] = field(default_factory=lambda: [r"tells you:", r"tell you:"])
    auction: list[str] = field(default_factory=lambda: [r"\[?[Aa]uction\]?"])


@dataclass
class Config:
    connection: ConnectionConfig = field(default_factory=ConnectionConfig)
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    triggers: TriggersConfig = field(default_factory=TriggersConfig)

    @classmethod
    def from_dict(cls, raw: dict) -> "Config":
        conn_raw = raw.get("connection", {})
        layout_raw = raw.get("layout", {})
        trig_raw = raw.get("triggers", {})

        triggers = TriggersConfig(
            global_=trig_raw.get("global", TriggersConfig.__dataclass_fields__["global_"].default_factory()),
            local=trig_raw.get("local", TriggersConfig.__dataclass_fields__["local"].default_factory()),
            tells=trig_raw.get("tells", TriggersConfig.__dataclass_fields__["tells"].default_factory()),
            auction=trig_raw.get("auction", TriggersConfig.__dataclass_fields__["auction"].default_factory()),
        )
        return cls(
            connection=ConnectionConfig(
                host=conn_raw.get("host", ""),
                port=int(conn_raw.get("port", 4000)),
            ),
            layout=LayoutConfig(
                sidebar_width=int(layout_raw.get("sidebar_width", 80)),
                top_height=int(layout_raw.get("top_height", 30)),
                map_width=int(layout_raw.get("map_width", 40)),
                active_preset=layout_raw.get("active_preset", "full"),
                presets=layout_raw.get("presets", {}),
            ),
            triggers=triggers,
        )


def load_config(path: Path | None = None) -> Config:
    if path is None:
        path = Path(__file__).parent.parent / "config.toml"
    if not path.exists():
        return Config()
    with open(path, "rb") as f:
        return Config.from_dict(tomllib.load(f))
