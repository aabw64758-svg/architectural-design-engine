from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from random import Random
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.generation.packing import (
    Bank, BankChoice, RoomPlacement, RoomToken, allocate_rooms, materialize_bank, snap_down,
)
from app.engine.geometry.models import BuildingPlan, Rect, Space, StairConnection
from app.engine.geometry.orientation import orient_rect
from app.engine.geometry.validation import validate_plan
from app.engine.geometry.walls import assemble_floor
from app.schemas.requirements import Facade, ProjectRequirements, room_key


class GenerationSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    seed: int = Field(default=0, strict=True, ge=0, le=2**64 - 1)
    requested: int = Field(default=5, strict=True, ge=1, le=10)
    max_attempts: int = Field(default=120, strict=True, ge=1, le=500)
    inset_m: Decimal = Field(default=Decimal("0"), ge=0, max_digits=8, decimal_places=3)
    corridor_width_m: Decimal = Field(default=Decimal("1.2"), gt=0, max_digits=8, decimal_places=3)
    stair_width_m: Decimal = Field(default=Decimal("1.8"), gt=0, max_digits=8, decimal_places=3)
    stair_depth_m: Decimal = Field(default=Decimal("3.6"), gt=0, max_digits=8, decimal_places=3)
    min_room_side_m: Decimal = Field(default=Decimal("1"), gt=0, max_digits=8, decimal_places=3)


class GenerationIssue(BaseModel):
    code: Literal[
        "buildable_too_small", "area_capacity", "floor_capacity",
        "search_exhausted", "partial_result",
    ]
    message: str


class GenerationResult(BaseModel):
    engine_version: Literal["0.3.0"] = "0.3.0"
    settings: GenerationSettings
    attempts: int = 0
    alternatives: tuple[BuildingPlan, ...] = ()
    issue: GenerationIssue | None = None


def layout_fingerprint(plan: BuildingPlan) -> str:
    geometry = [
        sorted(
            (
                space.kind, room_key(space.room_type or ""),
                *(format(value.normalize(), "f") for value in (
                    space.bounds.x, space.bounds.y, space.bounds.width, space.bounds.depth,
                )),
            )
            for space in floor.spaces
        )
        for floor in plan.floors
    ]
    payload = json.dumps((plan.entrance_side, geometry), ensure_ascii=False, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class LayoutContext:
    site: Rect
    buildable: Rect
    facade: Facade
    floor_count: int
    rooms: list[RoomToken]


@dataclass(frozen=True)
class LayoutShape:
    width: Decimal
    depth: Decimal
    corridor_share: Decimal
    stair_side: int


def bank_minimums(
    floor_count: int, settings: GenerationSettings, stair_side: int,
) -> tuple[list[Decimal], Decimal, Decimal]:
    stair_depth = settings.stair_depth_m if floor_count > 1 else Decimal(0)
    stair_width = settings.stair_width_m if stair_depth else Decimal(0)
    widths = [settings.min_room_side_m, settings.min_room_side_m]
    widths[stair_side] = max(widths[stair_side], stair_width)
    return widths, stair_width, stair_depth


def decode_layout(
    context: LayoutContext, settings: GenerationSettings, shape: LayoutShape,
    priority: Callable[[RoomToken], Decimal],
    choose_bank: Callable[[RoomToken, list[BankChoice]], BankChoice],
    arrange: Callable[[list[RoomPlacement]], None],
) -> BuildingPlan | None:
    site, buildable, facade, floor_count, rooms = (
        context.site, context.buildable, context.facade, context.floor_count, context.rooms,
    )
    width, depth, share, stair_side = shape.width, shape.depth, shape.corridor_share, shape.stair_side
    widths, stair_width, stair_depth = bank_minimums(floor_count, settings, stair_side)
    spare_width = width - settings.corridor_width_m - sum(widths)
    left_width = widths[0] + snap_down(spare_width * share)
    right_width = width - settings.corridor_width_m - left_width
    x = buildable.x + snap_down((buildable.width - width) / 2)
    y = buildable.y
    boundary = Rect(x=x, y=y, width=width, depth=depth)
    corridor = Rect(x=x + left_width, y=y, width=settings.corridor_width_m, depth=depth)
    left = Rect(x=x, y=y, width=left_width, depth=depth)
    right = Rect(x=corridor.right, y=y, width=right_width, depth=depth)
    banks = [
        Bank(level, side, bounds, stair_depth if side == stair_side else Decimal(0), settings.min_room_side_m)
        for level in range(floor_count)
        for side, bounds in enumerate((left, right))
    ]
    if not allocate_rooms(rooms, banks, priority, choose_bank):
        return None

    transformed_boundary = orient_rect(boundary, site, facade)
    floors = []
    for level in range(floor_count):
        spaces = [Space(id=f"L{level}-corridor", kind="corridor", bounds=corridor)]
        for bank in banks[2 * level:2 * level + 2]:
            spaces.extend(materialize_bank(bank, stair_width, arrange))
        transformed_spaces = tuple(
            space.model_copy(update={"bounds": orient_rect(space.bounds, site, facade)})
            for space in spaces
        )
        floors.append(assemble_floor(level, transformed_boundary, transformed_spaces, facade))

    return BuildingPlan(
        site=site,
        buildable=orient_rect(buildable, site, facade),
        entrance_side=facade,
        floors=tuple(floors),
        stairs=tuple(
            StairConnection(lower_space_id=f"L{level}-stair", upper_space_id=f"L{level + 1}-stair")
            for level in range(floor_count - 1)
        ),
    )


def candidate(
    context: LayoutContext, settings: GenerationSettings, random: Random, attempt: int,
) -> BuildingPlan | None:
    buildable = context.buildable
    stair_side = random.randrange(2)
    widths, _, stair_depth = bank_minimums(context.floor_count, settings, stair_side)
    min_width = settings.corridor_width_m + sum(widths)
    min_depth = max(stair_depth, settings.min_room_side_m)
    width = max(min_width, snap_down(buildable.width * random.randrange(80, 101) / 100))
    depth = max(min_depth, snap_down(buildable.depth * random.randrange(75, 101) / 100))
    if attempt % 3 == 1:
        width, depth = buildable.width, buildable.depth
    share = Decimal("0.5") if attempt == 1 else Decimal(random.randrange(0, 1001)) / 1000

    return decode_layout(
        context, settings, LayoutShape(width, depth, share, stair_side),
        lambda room: -(room.spec.min_area_m2 * Decimal(random.randrange(90, 111))),
        lambda _room, choices: random.choice(choices),
        random.shuffle,
    )


def prepare_layout(
    requirements: ProjectRequirements, settings: GenerationSettings,
) -> LayoutContext | GenerationIssue:
    facade = requirements.site.main_facade or "south"
    site = Rect(x=Decimal(0), y=Decimal(0), width=requirements.site.width, depth=requirements.site.depth)
    front, depth = (site.depth, site.width) if facade in ("east", "west") else (site.width, site.depth)
    front -= 2 * settings.inset_m
    depth -= 2 * settings.inset_m
    stair_width = settings.stair_width_m if requirements.floor_count > 1 else Decimal(0)
    stair_depth = settings.stair_depth_m if stair_width else Decimal(0)
    minimum_span = (
        settings.corridor_width_m + settings.min_room_side_m + max(settings.min_room_side_m, stair_width)
    )
    if front < minimum_span or depth < max(settings.min_room_side_m, stair_depth):
        return GenerationIssue(
            code="buildable_too_small",
            message="المساحة المتاحة بعد الهامش الهندسي لا تكفي لأبعاد الغرف والممر وحجز الدرج عند الحاجة.",
        )

    capacity_per_floor = (front - settings.corridor_width_m) * depth - stair_width * stair_depth
    area_by_floor = [Decimal(0) for _ in range(requirements.floor_count)]
    room_area = Decimal(0)
    for group in requirements.rooms:
        area = group.count * group.min_area_m2
        room_area += area
        if group.floor is not None:
            area_by_floor[group.floor] += area

    max_area = requirements.floor_count * capacity_per_floor
    if room_area > max_area:
        return GenerationIssue(
            code="area_capacity",
            message=f"مساحة الغرف الدنيا {room_area} م² تتجاوز سعة التوزيع الأولية {max_area} م².",
        )

    for level, area in enumerate(area_by_floor):
        if area > capacity_per_floor:
            return GenerationIssue(
                code="floor_capacity",
                message=(
                    f"تتطلب غرف المستوى {level} مساحة {area} م²، "
                    f"وتبلغ السعة الأولية بعد الممر وحجز الدرج {capacity_per_floor} م²."
                ),
            )

    rooms = [
        RoomToken(index, number, group)
        for index, group in enumerate(requirements.rooms)
        for number in range(group.count)
    ]
    buildable = Rect(x=settings.inset_m, y=settings.inset_m, width=front, depth=depth)
    return LayoutContext(site, buildable, facade, requirements.floor_count, rooms)


def generate_layouts(
    requirements: ProjectRequirements, settings: GenerationSettings | None = None,
) -> GenerationResult:
    settings = settings if settings is not None else GenerationSettings()
    context = prepare_layout(requirements, settings)
    if isinstance(context, GenerationIssue):
        return GenerationResult(settings=settings, issue=context)

    random = Random(settings.seed)
    alternatives = []
    fingerprints: set[str] = set()
    for attempt in range(1, settings.max_attempts + 1):
        plan = candidate(context, settings, random, attempt)
        if plan is None or validate_plan(plan, requirements):
            continue
        fingerprint = layout_fingerprint(plan)
        if fingerprint in fingerprints:
            continue
        fingerprints.add(fingerprint)
        alternatives.append(plan)
        if len(alternatives) == settings.requested:
            return GenerationResult(settings=settings, attempts=attempt, alternatives=tuple(alternatives))

    number = len(alternatives)
    if not number:
        issue = GenerationIssue(
            code="search_exhausted",
            message="لم يجد البحث الأولي توزيعًا يحقق الحد الأدنى للمساحات والوصول ضمن عدد المحاولات المحدد.",
        )
    else:
        issue = GenerationIssue(
            code="partial_result",
            message=f"وجد البحث {number} من {settings.requested} بدائل مختلفة هندسيًا ضمن عدد المحاولات.",
        )
    return GenerationResult(
        settings=settings, attempts=settings.max_attempts, alternatives=tuple(alternatives), issue=issue,
    )
