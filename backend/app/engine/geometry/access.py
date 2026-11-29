from collections import defaultdict, deque
from collections.abc import Iterable

from app.engine.geometry.models import BuildingPlan


def shortest_distances(graph: dict[str, set[str]], entries: Iterable[str]) -> dict[str, int]:
    distances = dict.fromkeys(entries, 1)
    queue = deque(distances)
    while queue:
        node = queue.popleft()
        for neighbour in graph.get(node, ()):
            if neighbour not in distances:
                distances[neighbour] = distances[node] + 1
                queue.append(neighbour)
    return distances


def distances_from_entrance(plan: BuildingPlan) -> dict[str, int]:
    graph: dict[str, set[str]] = defaultdict(set)
    entries = []
    for floor in plan.floors:
        for door in floor.doors:
            if door.external_entry:
                entries.extend(door.space_ids)
            else:
                first, second = door.space_ids
                graph[first].add(second)
                graph[second].add(first)

    for link in plan.stairs:
        graph[link.lower_space_id].add(link.upper_space_id)
        graph[link.upper_space_id].add(link.lower_space_id)

    return shortest_distances(graph, entries)
