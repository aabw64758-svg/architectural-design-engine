from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.requirements import Facade


Point = tuple[Decimal, Decimal]
SpaceKind = Literal["room", "corridor", "stair", "unassigned"]


class Geometry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Segment(Geometry):
    """A segment with sorted endpoints on a horizontal or vertical line."""

    start: Point
    end: Point

    @property
    def horizontal(self) -> bool:
        return self.start[1] == self.end[1]

    @computed_field
    @property
    def length_m(self) -> Decimal:
        return abs(self.end[0] - self.start[0]) + abs(self.end[1] - self.start[1])

    def contains(self, other: "Segment") -> bool:
        fixed = 1 if self.horizontal else 0
        return (
            self.horizontal == other.horizontal
            and self.start[fixed] == self.end[fixed] == other.start[fixed] == other.end[fixed]
            and self.start <= other.start < other.end <= self.end
        )


class Rect(Geometry):
    x: Decimal
    y: Decimal
    width: Decimal = Field(gt=0)
    depth: Decimal = Field(gt=0)

    @property
    def right(self) -> Decimal:
        return self.x + self.width

    @property
    def top(self) -> Decimal:
        return self.y + self.depth

    @computed_field
    @property
    def area_m2(self) -> Decimal:
        return self.width * self.depth

    def contains(self, other: "Rect") -> bool:
        return (
            self.x <= other.x and other.right <= self.right
            and self.y <= other.y and other.top <= self.top
        )

    def overlaps(self, other: "Rect") -> bool:
        return (
            max(self.x, other.x) < min(self.right, other.right)
            and max(self.y, other.y) < min(self.top, other.top)
        )

    def edges(self) -> tuple[Segment, Segment, Segment, Segment]:
        southwest, southeast = (self.x, self.y), (self.right, self.y)
        northwest, northeast = (self.x, self.top), (self.right, self.top)
        return (
            Segment(start=southwest, end=southeast),
            Segment(start=northwest, end=northeast),
            Segment(start=southwest, end=northwest),
            Segment(start=southeast, end=northeast),
        )

    def on_facade(self, segment: Segment, facade: Facade) -> bool:
        south, north, west, east = self.edges()
        edge = {"south": south, "north": north, "west": west, "east": east}[facade]
        return edge.contains(segment)


class Space(Geometry):
    id: str
    kind: SpaceKind
    bounds: Rect
    room_type: str | None = None
    program_index: int | None = None


class Wall(Geometry):
    id: str
    segment: Segment
    space_ids: tuple[str, ...]
    exterior: bool


class Door(Geometry):
    wall_id: str
    segment: Segment
    space_ids: tuple[str, ...]
    external_entry: bool = False


class Window(Geometry):
    wall_id: str
    segment: Segment
    room_id: str


class Adjacency(Geometry):
    space_ids: tuple[str, str]
    shared_length_m: Decimal


class FloorPlan(Geometry):
    level: int
    boundary: Rect
    spaces: tuple[Space, ...]
    walls: tuple[Wall, ...]
    doors: tuple[Door, ...]
    windows: tuple[Window, ...]
    adjacencies: tuple[Adjacency, ...]


class StairConnection(Geometry):
    lower_space_id: str
    upper_space_id: str


class BuildingPlan(Geometry):
    geometry_version: Literal[1] = 1
    site: Rect
    buildable: Rect
    entrance_side: Facade
    floors: tuple[FloorPlan, ...]
    stairs: tuple[StairConnection, ...]
