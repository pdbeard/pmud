from __future__ import annotations

from collections import deque

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Label

from mud_client.widgets.toolbar import SettingsButton

# Terrain → Rich color name
_TERRAIN_COLOR: dict[str, str] = {
    "inside":     "white",
    "city":       "bright_white",
    "field":      "green",
    "forest":     "dark_green",
    "hills":      "dark_orange",
    "mountain":   "grey62",
    "water":      "dodger_blue2",
    "underwater": "blue",
    "air":        "bright_cyan",
    "desert":     "gold1",
    "swamp":      "chartreuse4",
    "arctic":     "bright_white",
    "dungeon":    "red3",
    "cave":       "orange_red1",
    "fire":       "bright_red",
    "astral":     "magenta",
}
_DEFAULT_COLOR = "white"

_STRIDE = 4

_COMPASS_LINES = [
    Text(" N ", style=Style(color="bright_white", bold=True)),
    Text("W+E", style=Style(color="bright_white", bold=True)),
    Text(" S ", style=Style(color="bright_white", bold=True)),
]


def _terrain_color(terrain: str) -> str:
    return _TERRAIN_COLOR.get(terrain.lower(), _DEFAULT_COLOR)


def _room_style(color: str, dist: int, is_cur: bool,
                approx: bool, unresolved: bool) -> Style:
    if is_cur:
        return Style(color="cyan", bold=True)
    if unresolved:
        return Style(color="red", bold=(dist <= 1))
    if approx:
        return Style(color="yellow", dim=(dist > 2))
    if dist == 0:
        return Style(color=color, bold=True)
    if dist <= 2:
        return Style(color=color)
    return Style(color=color, dim=True)


def _conn_style(dist: int) -> Style:
    if dist <= 1:
        return Style(color="grey84")
    if dist <= 3:
        return Style(color="grey50")
    return Style(color="grey23")


def _bfs_distances(start_num: int, rooms: dict) -> dict[int, int]:
    dist: dict[int, int] = {start_num: 0}
    q: deque[int] = deque([start_num])
    while q:
        num = q.popleft()
        room = rooms.get(num)
        if room is None:
            continue
        for nb_num in room.exits.values():
            if nb_num not in dist and nb_num in rooms:
                dist[nb_num] = dist[num] + 1
                q.append(nb_num)
    return dist


def _inner(room) -> str:
    if getattr(room, "unresolved", None):
        return "?"
    if getattr(room, "approximate", False):
        return "~"
    has_u = "up"   in room.exits
    has_d = "down" in room.exits
    if has_u and has_d:
        return "±"
    if has_u:
        return "^"
    if has_d:
        return "v"
    return "·"


class MapView(Widget):
    """Custom widget that renders the map using Rich Text character by character."""

    DEFAULT_CSS = "MapView { height: 1fr; }"

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._mapper = None

    def set_mapper(self, mapper) -> None:
        self._mapper = mapper
        self.refresh()

    def render(self) -> Text:
        mapper = self._mapper
        if mapper is None or mapper.current is None:
            return Text("No room data", style="dim")

        cur = mapper.current
        w   = max(8, self.content_size.width  or self.size.width  or 40)
        h   = max(4, self.content_size.height or self.size.height or 20)

        cols = max(1, w // _STRIDE)
        rows = max(1, h // _STRIDE)
        half_c, half_r = cols // 2, rows // 2

        plane: dict[tuple[int, int], object] = {
            (r.x, r.y): r
            for r in mapper._rooms.values()
            if r.positioned and r.floor_id == cur.floor_id
        }

        distances = _bfs_distances(cur.num, mapper._rooms)

        lines: list[Text] = []

        for slot_y in range(rows):
            world_gy = cur.y + (half_r - slot_y)

            for local_y in range(_STRIDE):
                if slot_y == rows - 1 and local_y == 3:
                    continue

                line = Text(no_wrap=True)

                for slot_x in range(cols):
                    world_gx = cur.x - half_c + slot_x
                    room    = plane.get((world_gx, world_gy))
                    east_r  = plane.get((world_gx + 1, world_gy))
                    south_r = plane.get((world_gx, world_gy - 1))

                    is_cur    = room is not None and room.num == cur.num
                    dist      = distances.get(room.num, 99) if room else 99
                    color     = _terrain_color(room.terrain) if room else _DEFAULT_COLOR
                    approx    = getattr(room, "approximate", False) if room else False
                    unres     = bool(getattr(room, "unresolved", set())) if room else False
                    rs        = _room_style(color, dist, is_cur, approx, unres)

                    east_conn  = bool(room and east_r  and east_r.num  in room.exits.values())
                    south_conn = bool(room and south_r and south_r.num in room.exits.values())

                    if local_y == 0:
                        if room:
                            tl, tm, tr = ("╔", "═", "╗") if is_cur else ("┌", "─", "┐")
                            line.append(tl + tm + tr, style=rs)
                        else:
                            line.append("   ")
                        line.append(" ")

                    elif local_y == 1:
                        if room:
                            lw, rw = ("║", "║") if is_cur else ("│", "│")
                            inner = _inner(room)
                            line.append(lw, style=rs)
                            line.append(inner, style=rs)
                            line.append(rw, style=rs)
                        else:
                            line.append("   ")
                        if east_conn:
                            e_dist = min(dist, distances.get(east_r.num, 99))
                            line.append("─", style=_conn_style(e_dist))
                        else:
                            line.append(" ")

                    elif local_y == 2:
                        if room:
                            bl, bm, br = ("╚", "═", "╝") if is_cur else ("└", "─", "┘")
                            line.append(bl + bm + br, style=rs)
                        else:
                            line.append("   ")
                        line.append(" ")

                    else:
                        line.append(" ")
                        if south_conn:
                            s_dist = min(dist, distances.get(south_r.num, 99))
                            line.append("│", style=_conn_style(s_dist))
                        else:
                            line.append(" ")
                        line.append("  ")

                lines.append(line)

        # Overlay compass rose in top-right (3 lines × 3 chars)
        for i, compass in enumerate(_COMPASS_LINES):
            if i >= len(lines):
                break
            line = lines[i]
            current_len = sum(1 for _ in line.plain)  # approximate; ascii map so cell_len ≈ len
            pad = max(0, w - current_len - 3)
            line.append(" " * pad)
            line.append_text(compass)

        result = Text(no_wrap=True)
        for ln in lines:
            result.append_text(ln)
            result.append("\n")
        return result

    def on_mouse_move(self, event: events.MouseMove) -> None:
        mapper = self._mapper
        if mapper is None or mapper.current is None:
            self.tooltip = None
            return

        cur  = mapper.current
        w    = self.size.width or 40
        h    = self.size.height or 20
        cols = max(1, w // _STRIDE)
        rows = max(1, h // _STRIDE)
        half_c, half_r = cols // 2, rows // 2

        # padding: 0 1 → 1-char left padding offset
        slot_x = max(0, event.x - 1) // _STRIDE
        slot_y = event.y // _STRIDE

        if not (0 <= slot_x < cols and 0 <= slot_y < rows):
            self.tooltip = None
            return

        world_gx = cur.x - half_c + slot_x
        world_gy = cur.y + (half_r - slot_y)

        room = next(
            (r for r in mapper._rooms.values()
             if r.positioned and r.floor_id == cur.floor_id
             and r.x == world_gx and r.y == world_gy),
            None,
        )
        self.tooltip = room.name if room else None


class MapPanel(Widget):
    DEFAULT_CSS = """
    MapPanel { border: round $accent; height: 1fr; layout: vertical; }
    MapPanel > .panel-header { height: 1; background: $panel; padding: 0 1; }
    MapPanel > .panel-header > Label { width: 1fr; }
    MapPanel > MapView { height: 1fr; padding: 0 1; }
    """

    def compose(self) -> ComposeResult:
        with Horizontal(classes="panel-header"):
            yield Label("Map", id="map-title")
            yield SettingsButton("map-panel")
        yield MapView(id="map-view")

    def update_from_mapper(self, mapper) -> None:
        try:
            self.query_one("#map-view", MapView).set_mapper(mapper)
            cur = mapper.current
            if cur:
                self.query_one("#map-title", Label).update(
                    f"{cur.name}  [dim]{cur.area}[/]"
                )
        except NoMatches:
            pass
