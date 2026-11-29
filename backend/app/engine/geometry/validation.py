from collections import Counter, defaultdict
from decimal import Decimal
from itertools import pairwise

from app.engine.geometry.models import BuildingPlan, FloorPlan
from app.engine.geometry.overlap import has_overlapping_spaces
from app.schemas.requirements import ProjectRequirements


def check_floor(floor: FloorPlan, plan: BuildingPlan, graph: dict[str, set[str]]) -> tuple[set[str], list[str]]:
    issues: set[str] = set()
    entries: list[str] = []
    spaces = {space.id: space for space in floor.spaces}
    walls = {wall.id: wall for wall in floor.walls}

    if len(spaces) != len(floor.spaces) or len(walls) != len(floor.walls):
        issues.add("duplicate_geometry_id")
    if not plan.buildable.contains(floor.boundary):
        issues.add("floor_outside_buildable")
    if any(not floor.boundary.contains(space.bounds) for space in floor.spaces):
        issues.add("space_outside_floor")
    if has_overlapping_spaces(floor.spaces):
        issues.add("overlapping_spaces")
    if sum(space.bounds.area_m2 for space in floor.spaces) != floor.boundary.area_m2:
        issues.add("incomplete_floor_partition")

    floor_edges = floor.boundary.edges()
    space_edges = {space.id: space.bounds.edges() for space in floor.spaces}
    shared: dict[tuple[str, ...], Decimal] = defaultdict(Decimal)
    coverage: dict[str, Decimal] = defaultdict(Decimal)
    lines: dict[tuple[bool, Decimal], list[tuple[Decimal, Decimal]]] = defaultdict(list)
    for wall in floor.walls:
        is_exterior = any(edge.contains(wall.segment) for edge in floor_edges)
        if (
            wall.exterior != is_exterior
            or len(wall.space_ids) != (1 if is_exterior else 2)
            or len(set(wall.space_ids)) != len(wall.space_ids)
            or any(
                not any(edge.contains(wall.segment) for edge in space_edges.get(owner, ()))
                for owner in wall.space_ids
            )
        ):
            issues.add("invalid_wall")
            continue

        along, across = (0, 1) if wall.segment.horizontal else (1, 0)
        lines[wall.segment.horizontal, wall.segment.start[across]].append(
            (wall.segment.start[along], wall.segment.end[along]),
        )
        for owner in wall.space_ids:
            coverage[owner] += wall.segment.length_m
        if not is_exterior:
            shared[tuple(sorted(wall.space_ids))] += wall.segment.length_m

    if any(
        coverage[space.id] != 2 * (space.bounds.width + space.bounds.depth) for space in floor.spaces
    ) or any(
        first[1] > second[0] for intervals in lines.values() for first, second in pairwise(sorted(intervals))
    ):
        issues.add("invalid_wall_coverage")

    actual = {tuple(sorted(entry.space_ids)): entry.shared_length_m for entry in floor.adjacencies}
    if len(actual) != len(floor.adjacencies) or actual != shared:
        issues.add("invalid_adjacencies")

    occupied_walls: set[str] = set()
    for door in floor.doors:
        wall = walls.get(door.wall_id)
        if (
            wall is None or door.wall_id in occupied_walls
            or not wall.segment.contains(door.segment) or wall.space_ids != door.space_ids
            or any(space_id not in spaces for space_id in door.space_ids)
        ):
            issues.add("invalid_door")
            continue

        if door.external_entry:
            if (
                floor.level != 0 or not wall.exterior or len(door.space_ids) != 1
                or spaces[door.space_ids[0]].kind != "corridor"
                or not floor.boundary.on_facade(door.segment, plan.entrance_side)
            ):
                issues.add("invalid_entry")
                continue
            entries.append(door.space_ids[0])
        else:
            kinds = {spaces[space_id].kind for space_id in door.space_ids}
            if (
                wall.exterior or len(door.space_ids) != 2
                or kinds not in ({"corridor", "room"}, {"corridor", "stair"})
            ):
                issues.add("invalid_door")
                continue
            first, second = door.space_ids
            graph[first].add(second)
            graph[second].add(first)

        occupied_walls.add(door.wall_id)

    for window in floor.windows:
        wall = walls.get(window.wall_id)
        room = spaces.get(window.room_id)
        if (
            wall is None or room is None or room.kind != "room" or not wall.exterior
            or window.wall_id in occupied_walls or wall.space_ids != (room.id,)
            or not wall.segment.contains(window.segment)
        ):
            issues.add("invalid_window")
        occupied_walls.add(window.wall_id)

    return issues, entries


def validate_plan(plan: BuildingPlan, requirements: ProjectRequirements) -> tuple[str, ...]:
    """Return invariant violations using the assembled geometry and the approved program."""
    issues: set[str] = set()
    if (
        plan.site.x != 0 or plan.site.y != 0 or plan.site.width != requirements.site.width
        or plan.site.depth != requirements.site.depth or not plan.site.contains(plan.buildable)
    ):
        issues.add("invalid_site")
    if requirements.site.main_facade is not None and plan.entrance_side != requirements.site.main_facade:
        issues.add("wrong_facade")
    if tuple(floor.level for floor in plan.floors) != tuple(range(requirements.floor_count)):
        issues.add("wrong_floors")

    graph: dict[str, set[str]] = defaultdict(set)
    seen: set[str] = set()
    destinations: set[str] = set()
    counts: Counter[int] = Counter()
    stair_ids: list[str] = []
    stair_footprints = set()
    entries: list[str] = []
    for floor in plan.floors:
        violations, floor_entries = check_floor(floor, plan, graph)
        issues.update(violations)
        entries.extend(floor_entries)
        if sum(space.kind == "corridor" for space in floor.spaces) != 1:
            issues.add("invalid_corridor")
        if sum(space.kind == "stair" for space in floor.spaces) != int(requirements.floor_count > 1):
            issues.add("invalid_stair")

        for space in floor.spaces:
            if space.id in seen:
                issues.add("duplicate_geometry_id")
            seen.add(space.id)
            if space.kind != "unassigned":
                destinations.add(space.id)
            if space.kind == "stair":
                stair_ids.append(space.id)
                stair_footprints.add(space.bounds)
            if space.kind != "room":
                continue
            index = space.program_index
            if index is None or not 0 <= index < len(requirements.rooms):
                issues.add("invalid_room_program")
                continue
            spec = requirements.rooms[index]
            if (
                space.room_type != spec.room_type or space.bounds.area_m2 < spec.min_area_m2
                or (spec.floor is not None and floor.level != spec.floor)
            ):
                issues.add("invalid_room_program")
            counts[index] += 1

    if any(counts[index] != spec.count for index, spec in enumerate(requirements.rooms)):
        issues.add("wrong_room_counts")

    expected = tuple(zip(stair_ids, stair_ids[1:]))
    actual = tuple((link.lower_space_id, link.upper_space_id) for link in plan.stairs)
    if len(stair_footprints) > 1 or actual != expected:
        issues.add("invalid_stair_connection")
    else:
        for lower, upper in actual:
            graph[lower].add(upper)
            graph[upper].add(lower)

    if len(entries) != 1:
        issues.add("invalid_entry_count")
    reachable = set(entries)
    stack = entries.copy()
    while stack:
        for neighbour in graph[stack.pop()] - reachable:
            reachable.add(neighbour)
            stack.append(neighbour)
    if destinations - reachable:
        issues.add("unreachable_space")

    return tuple(sorted(issues))
