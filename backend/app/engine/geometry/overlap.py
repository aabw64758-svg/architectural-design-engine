from bisect import bisect_left

from app.engine.geometry.models import Space


def has_overlapping_spaces(spaces: tuple[Space, ...]) -> bool:
    """Sweep x and inspect neighbouring y-intervals for interior intersections."""
    events = []
    for index, space in enumerate(spaces):
        bounds = space.bounds
        interval = (bounds.y, bounds.top, index)
        events.append((bounds.x, True, interval))
        events.append((bounds.right, False, interval))

    active = []
    # At a shared x coordinate, departing rectangles leave before new ones enter.
    for _, begins, interval in sorted(events):
        position = bisect_left(active, interval)
        if not begins:
            active.pop(position)
            continue

        bottom, top, _ = interval
        if position and active[position - 1][1] > bottom:
            return True
        if position < len(active) and top > active[position][0]:
            return True
        active.insert(position, interval)

    return False
