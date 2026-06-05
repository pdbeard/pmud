from __future__ import annotations

import uuid
from collections import deque
from dataclasses import dataclass, field

# Horizontal directions → (dx, dy)
_H_DELTA: dict[str, tuple[int, int]] = {
    "north":     ( 0,  1),
    "south":     ( 0, -1),
    "east":      ( 1,  0),
    "west":      (-1,  0),
    "northeast": ( 1,  1),
    "northwest": (-1,  1),
    "southeast": ( 1, -1),
    "southwest": (-1, -1),
}
_V_DIRS = {"up", "down"}
_ORTHO  = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def _new_floor() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Room:
    num:       int
    name:      str
    area:      str
    terrain:   str
    exits:     dict[str, int]       # direction → room_num
    x:         int  = 0
    y:         int  = 0
    floor_id:  str  = ""            # unique per contiguous horizontal plane
    positioned:   bool = False
    approximate:  bool = False
    unresolved:   set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {
            "num": self.num, "name": self.name, "area": self.area,
            "terrain": self.terrain, "exits": self.exits,
            "x": self.x, "y": self.y, "floor_id": self.floor_id,
            "positioned": self.positioned,
            "approximate": self.approximate,
            "unresolved": list(self.unresolved),
        }

    @staticmethod
    def from_dict(d: dict) -> "Room":
        floor_id = d.get("floor_id", "")
        positioned = d.get("positioned", False) and bool(floor_id)
        return Room(
            num=d["num"], name=d["name"], area=d.get("area", ""),
            terrain=d.get("terrain", ""), exits=d.get("exits", {}),
            x=d.get("x", 0), y=d.get("y", 0),
            floor_id=floor_id, positioned=positioned,
            approximate=d.get("approximate", False),
            unresolved=set(d.get("unresolved", [])),
        )


# Coord key: (x, y, floor_id)
_Coord = tuple[int, int, str]


class MapGraph:
    def __init__(self) -> None:
        self._rooms:    dict[int, Room]    = {}
        self._by_coord: dict[_Coord, int]  = {}
        self._current:  int | None         = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def current(self) -> Room | None:
        return self._rooms.get(self._current) if self._current is not None else None

    def clear(self) -> None:
        self._rooms.clear()
        self._by_coord.clear()
        self._current = None

    def update_room(self, data: dict) -> None:
        num = data.get("num")
        if num is None:
            return

        exits = {k.lower(): v for k, v in data.get("exits", {}).items()}

        if num not in self._rooms:
            room = Room(num=num, name=data.get("name", f"#{num}"),
                        area=data.get("area", ""), terrain=data.get("terrain", ""),
                        exits=exits)
            self._rooms[num] = room
        else:
            room = self._rooms[num]
            room.name    = data.get("name",    room.name)
            room.area    = data.get("area",    room.area)
            room.terrain = data.get("terrain", room.terrain)
            room.exits   = exits

        # --- Position the room if not yet placed ---
        if not room.positioned:
            if self._current is not None and self._current != num:
                prev = self._rooms.get(self._current)
                if prev and prev.positioned:
                    for d, exit_num in prev.exits.items():
                        if exit_num != num:
                            continue
                        if d in _H_DELTA:
                            dx, dy = _H_DELTA[d]
                            self._place(room, prev.x + dx, prev.y + dy,
                                        prev.floor_id, prev, d)
                        elif d in _V_DIRS:
                            # Vertical transition: new independent floor
                            self._place(room, 0, 0, _new_floor(), prev, d)
                        break

            # Fallback: scan all positioned rooms for an exit leading here
            if not room.positioned:
                for other in self._rooms.values():
                    if not other.positioned or other.num == num:
                        continue
                    for d, exit_num in other.exits.items():
                        if exit_num != num:
                            continue
                        if d in _H_DELTA:
                            dx, dy = _H_DELTA[d]
                            self._place(room, other.x + dx, other.y + dy,
                                        other.floor_id, other, d)
                        elif d in _V_DIRS:
                            self._place(room, 0, 0, _new_floor(), other, d)
                        break
                    if room.positioned:
                        break

            # Absolute first room
            if not room.positioned:
                self._place(room, 0, 0, _new_floor())

        self._current = num

        # Propagate horizontal exits to unpositioned neighbours on the same floor
        for d, exit_num in exits.items():
            if d not in _H_DELTA:
                continue
            nb = self._rooms.get(exit_num)
            if nb is not None and not nb.positioned:
                dx, dy = _H_DELTA[d]
                self._place(nb, room.x + dx, room.y + dy,
                            room.floor_id, room, d)
        # Vertical exits are NOT propagated — they get their own floor when visited

    def to_dict_list(self) -> list[dict]:
        return [r.to_dict() for r in self._rooms.values()]

    def load_dict_list(self, data: list[dict]) -> None:
        self._rooms.clear()
        self._by_coord.clear()
        for d in data:
            try:
                r = Room.from_dict(d)
                self._rooms[r.num] = r
                if r.positioned:
                    self._by_coord[(r.x, r.y, r.floor_id)] = r.num
            except (KeyError, TypeError):
                pass

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _place(self, room: Room, x: int, y: int, floor_id: str,
               source: Room | None = None, direction: str | None = None) -> None:
        if room.positioned:
            return

        key = (x, y, floor_id)
        if key not in self._by_coord:
            room.x, room.y, room.floor_id = x, y, floor_id
            room.positioned = True
            self._by_coord[key] = room.num
            return

        if self._by_coord[key] == room.num:
            return  # loop back to same room

        # Conflict on this floor: find nearest free cell
        free = self._nearest_free(x, y, floor_id)
        if free is not None:
            fx, fy, fid = free
            room.x, room.y, room.floor_id = fx, fy, fid
            room.positioned  = True
            room.approximate = True
            self._by_coord[(fx, fy, fid)] = room.num
        elif source is not None and direction is not None:
            source.unresolved.add(direction)

    def _nearest_free(self, x: int, y: int, floor_id: str,
                      max_dist: int = 3) -> _Coord | None:
        visited: set[tuple[int, int]] = {(x, y)}
        queue:   deque[tuple[int, int, int]] = deque([(x, y, 1)])
        while queue:
            cx, cy, dist = queue.popleft()
            for dx, dy in _ORTHO:
                nx, ny = cx + dx, cy + dy
                if (nx, ny) in visited:
                    continue
                visited.add((nx, ny))
                if (nx, ny, floor_id) not in self._by_coord:
                    return (nx, ny, floor_id)
                if dist < max_dist:
                    queue.append((nx, ny, dist + 1))
        return None
