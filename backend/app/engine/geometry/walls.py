from collections import defaultdict
from decimal import Decimal
from itertools import pairwise

from app.engine.geometry.models import Adjacency, Door, FloorPlan, Rect, Segment, Space, Wall, Window
from app.schemas.requirements import Facade


def partition_walls(level: int, boundary: Rect, spaces: tuple[Space, ...]) -> tuple[Wall, ...]:
    """Split each line at space corners so a shared wall is stored once."""
    edges: dict[tuple[bool, Decimal], list[tuple[Decimal, Decimal, str]]] = defaultdict(list)
    for space in spaces:
        for segment in space.bounds.edges():
            along, across = (0, 1) if segment.horizontal else (1, 0)
            edges[segment.horizontal, segment.start[across]].append(
                (segment.start[along], segment.end[along], space.id),
            )

    walls: list[Wall] = []
    for (horizontal, across), parts in sorted(edges.items()):
        changes: dict[Decimal, list[tuple[str, bool]]] = defaultdict(list)
        for start, stop, owner in parts:
            changes[start].append((owner, True))
            changes[stop].append((owner, False))

        boundary_values = (boundary.y, boundary.top) if horizontal else (boundary.x, boundary.right)
        active: set[str] = set()
        for start, stop in pairwise(sorted(changes)):
            for owner, enters in changes[start]:
                if enters:
                    active.add(owner)
                else:
                    active.discard(owner)
            if not active:
                continue
            owners = tuple(sorted(active))
            segment = Segment(
                start=(start, across) if horizontal else (across, start),
                end=(stop, across) if horizontal else (across, stop),
            )
            walls.append(
                Wall(
                    id=f"L{level}-W{len(walls)}",
                    segment=segment,
                    space_ids=owners,
                    exterior=across in boundary_values,
                ),
            )

    return tuple(walls)


def centred_opening(wall: Wall, nominal_width: Decimal) -> Segment:
    segment = wall.segment
    width = min(nominal_width, segment.length_m * Decimal("0.7"))
    margin = (segment.length_m - width) / 2
    if segment.horizontal:
        start = (segment.start[0] + margin, segment.start[1])
        end = (start[0] + width, start[1])
    else:
        start = (segment.start[0], segment.start[1] + margin)
        end = (start[0], start[1] + width)
    return Segment(start=start, end=end)


def assemble_floor(
    level: int, boundary: Rect, spaces: tuple[Space, ...], entrance_side: Facade,
) -> FloorPlan:
    walls = partition_walls(level, boundary, spaces)
    walls_by_space: dict[str, list[Wall]] = defaultdict(list)
    shared: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for wall in walls:
        for space_id in wall.space_ids:
            walls_by_space[space_id].append(wall)
        if len(wall.space_ids) == 2:
            first, second = wall.space_ids
            shared[first, second] += wall.segment.length_m

    corridor = next(space for space in spaces if space.kind == "corridor")
    doors: list[Door] = []
    windows: list[Window] = []
    if level == 0:
        entry = next(
            wall for wall in walls_by_space[corridor.id]
            if wall.exterior and boundary.on_facade(wall.segment, entrance_side)
        )
        doors.append(Door(
            wall_id=entry.id, segment=centred_opening(entry, Decimal("0.9")),
            space_ids=entry.space_ids, external_entry=True,
        ))

    for space in spaces:
        if space.kind not in ("room", "stair"):
            continue
        adjacent = [
            wall for wall in walls_by_space[space.id] if corridor.id in wall.space_ids
        ]
        if adjacent:
            wall = max(adjacent, key=lambda item: item.segment.length_m)
            doors.append(Door(
                wall_id=wall.id, segment=centred_opening(wall, Decimal("0.85")),
                space_ids=wall.space_ids,
            ))
        if space.kind == "room":
            exterior = [wall for wall in walls_by_space[space.id] if wall.exterior]
            if exterior:
                wall = max(exterior, key=lambda item: item.segment.length_m)
                windows.append(Window(
                    wall_id=wall.id, segment=centred_opening(wall, Decimal("1.2")), room_id=space.id,
                ))

    return FloorPlan(
        level=level, boundary=boundary, spaces=spaces, walls=walls,
        doors=tuple(doors), windows=tuple(windows),
        adjacencies=tuple(
            Adjacency(space_ids=owners, shared_length_m=length) for owners, length in sorted(shared.items())
        ),
    )
