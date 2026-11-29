from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN

from app.engine.geometry.models import Rect, Space
from app.schemas.requirements import RoomRequirement


GRID = Decimal("0.001")


def snap_down(length: Decimal) -> Decimal:
    return length.quantize(GRID, rounding=ROUND_DOWN)


@dataclass(frozen=True)
class RoomToken:
    group: int
    number: int
    spec: RoomRequirement


@dataclass
class Bank:
    level: int
    side: int
    bounds: Rect
    reserved_depth: Decimal
    min_room_depth: Decimal
    rooms: list[tuple[RoomToken, Decimal]] = field(default_factory=list)
    used_depth: Decimal = Decimal(0)

    @property
    def free_depth(self) -> Decimal:
        return self.bounds.depth - self.reserved_depth - self.used_depth

    def depth_for(self, area: Decimal) -> Decimal:
        return max(
            self.min_room_depth,
            (area / self.bounds.width).quantize(GRID, rounding=ROUND_CEILING),
        )


RoomPlacement = tuple[RoomToken, Decimal]
BankChoice = tuple[Bank, Decimal]


def allocate_rooms(
    rooms: list[RoomToken], banks: list[Bank],
    priority: Callable[[RoomToken], Decimal],
    choose_bank: Callable[[RoomToken, list[BankChoice]], BankChoice],
) -> bool:
    ordered = sorted(rooms, key=lambda room: (room.spec.floor is None, priority(room)))
    for room in ordered:
        choices = []
        for bank in banks:
            if room.spec.floor is not None and bank.level != room.spec.floor:
                continue
            length = bank.depth_for(room.spec.min_area_m2)
            if length <= bank.free_depth:
                choices.append((bank, length))
        if not choices:
            return False

        bank, length = choose_bank(room, choices)
        bank.rooms.append((room, length))
        bank.used_depth += length

    return True


def materialize_bank(
    bank: Bank, stair_width: Decimal, arrange: Callable[[list[RoomPlacement]], None],
) -> list[Space]:
    rect = bank.bounds
    spaces: list[Space] = []
    prefix = f"L{bank.level}"
    y = rect.y

    if bank.reserved_depth:
        stair_x = rect.right - stair_width if bank.side == 0 else rect.x
        spaces.append(Space(
            id=f"{prefix}-stair", kind="stair",
            bounds=Rect(x=stair_x, y=y, width=stair_width, depth=bank.reserved_depth),
        ))
        unused_width = rect.width - stair_width
        if unused_width:
            unused_x = rect.x if bank.side == 0 else stair_x + stair_width
            spaces.append(Space(
                id=f"{prefix}-stair-side", kind="unassigned",
                bounds=Rect(x=unused_x, y=y, width=unused_width, depth=bank.reserved_depth),
            ))
        y += bank.reserved_depth

    arrange(bank.rooms)
    available = bank.free_depth
    for room, minimum in bank.rooms:
        target = bank.depth_for(room.spec.target_area_m2)
        extra = min(available, target - minimum)
        length = minimum + extra
        spaces.append(Space(
            id=f"{prefix}-R{room.group}-{room.number}", kind="room",
            bounds=Rect(x=rect.x, y=y, width=rect.width, depth=length),
            room_type=room.spec.room_type, program_index=room.group,
        ))
        available -= extra
        y += length

    if y < rect.top:
        spaces.append(Space(
            id=f"{prefix}-unused-{bank.side}", kind="unassigned",
            bounds=Rect(x=rect.x, y=y, width=rect.width, depth=rect.top - y),
        ))

    return spaces
