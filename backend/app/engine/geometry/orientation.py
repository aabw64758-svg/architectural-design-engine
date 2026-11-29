from app.engine.geometry.models import Point, Rect
from app.schemas.requirements import Facade


def orient_rect(rect: Rect, site: Rect, facade: Facade) -> Rect:
    """Rotate front-relative dimensions into the site's east and north axes."""

    def transform(point: Point) -> Point:
        u, v = point
        if facade == "north":
            return site.width - u, site.depth - v
        if facade == "east":
            return site.width - v, u
        if facade == "west":
            return v, site.depth - u
        return u, v

    corner_a = transform((rect.x, rect.y))
    corner_b = transform((rect.right, rect.top))
    return Rect(
        x=min(corner_a[0], corner_b[0]), y=min(corner_a[1], corner_b[1]),
        width=abs(corner_b[0] - corner_a[0]), depth=abs(corner_b[1] - corner_a[1]),
    )
