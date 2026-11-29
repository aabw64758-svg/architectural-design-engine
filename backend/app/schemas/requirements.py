import unicodedata
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    model_validator,
)
from pydantic_core import PydanticCustomError


LengthM = Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=3)]
AreaM2 = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
RoomCount = Annotated[int, Field(strict=True, ge=1, le=100)]
Floor = Annotated[int, Field(strict=True, ge=0, le=2)]
Facade = Literal["north", "south", "east", "west"]
BuildingType = Literal["villa", "detached_house"]


def check_room_type(room_type: str) -> str:
    if any(unicodedata.category(character) in {"Cc", "Cs"} for character in room_type):
        raise PydanticCustomError(
            "requirements_invalid_room_type",
            "استخدم نصًا قابلًا للعرض لاسم نوع الغرفة.",
        )
    return room_type


RoomType = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
    AfterValidator(check_room_type),
]


def room_key(room_type: str) -> str:
    return unicodedata.normalize("NFKC", room_type).strip().casefold()


class SiteRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: LengthM = Field(description="Width in metres")
    depth: LengthM = Field(description="Depth in metres")
    main_facade: Facade | None = None

    @computed_field
    @property
    def area_m2(self) -> Decimal:
        return self.width * self.depth

    @computed_field
    @property
    def shape(self) -> Literal["square", "rectangle"]:
        return "square" if self.width == self.depth else "rectangle"


class RoomRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_type: RoomType
    count: RoomCount
    min_area_m2: AreaM2
    target_area_m2: AreaM2
    floor: Floor | None = Field(default=None, description="0 is the ground floor")

    @model_validator(mode="after")
    def check_area(self) -> "RoomRequirement":
        if self.target_area_m2 < self.min_area_m2:
            raise PydanticCustomError(
                "requirements_target_below_minimum",
                "المساحة المطلوبة للغرفة يجب أن تساوي الحد الأدنى أو تزيد عليه.",
            )
        return self


class Budget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class RoomCountMinimum(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_type: RoomType
    min_count: RoomCount


class ProjectRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    site: SiteRequirements
    building_type: BuildingType
    floor_count: int = Field(strict=True, ge=1, le=3)
    rooms: list[RoomRequirement] = Field(min_length=1, max_length=100)
    budget: Budget
    min_room_counts: list[RoomCountMinimum] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def check_program(self) -> "ProjectRequirements":
        site_area = self.site.area_m2
        assigned_areas = [Decimal(0) for _ in range(self.floor_count)]
        unassigned_area = Decimal(0)
        largest_unassigned_room = Decimal(0)
        groups: set[tuple[str, int | None]] = set()
        room_counts: dict[str, int] = {}

        for room in self.rooms:
            key = room_key(room.room_type)
            group = (key, room.floor)
            if group in groups:
                raise PydanticCustomError(
                    "requirements_duplicate_room_group",
                    "اجمع الغرف من النوع نفسه في مجموعة واحدة لكل طابق أو للتوزيع الحر.",
                )
            groups.add(group)
            room_counts[key] = room_counts.get(key, 0) + room.count

            total_area = room.min_area_m2 * room.count
            if room.floor is None:
                unassigned_area += total_area
                largest_unassigned_room = max(largest_unassigned_room, room.min_area_m2)
            elif room.floor >= self.floor_count:
                raise PydanticCustomError(
                    "requirements_floor_out_of_range",
                    "إحدى مجموعات الغرف مرتبطة بطابق خارج عدد طوابق المبنى.",
                )
            else:
                assigned_areas[room.floor] += total_area

        max_assigned = max(assigned_areas)
        if max_assigned > site_area:
            raise PydanticCustomError(
                "requirements_floor_area_exceeds_site",
                "مساحات الغرف الدنيا في أحد الطوابق ({required} م²) تتجاوز مساحة الأرض ({available} م²).",
                {"required": str(max_assigned), "available": str(site_area)},
            )

        required_area = sum(assigned_areas) + unassigned_area
        available_area = self.floor_count * site_area
        if required_area > available_area:
            raise PydanticCustomError(
                "requirements_area_exceeds_site",
                "مساحات الغرف الدنيا ({required} م²) تتجاوز الحد المتاح عبر الطوابق ({available} م²).",
                {"required": str(required_area), "available": str(available_area)},
            )

        if largest_unassigned_room > site_area - min(assigned_areas):
            raise PydanticCustomError(
                "requirements_room_cannot_fit",
                "إحدى الغرف غير الموزعة تتطلب مساحة دنيا أكبر من المساحة المتبقية في أي طابق.",
            )

        checked: set[str] = set()
        for minimum in self.min_room_counts:
            key = room_key(minimum.room_type)
            if key in checked:
                raise PydanticCustomError(
                    "requirements_duplicate_minimum",
                    "أدخل حدًا أدنى واحدًا لعدد الغرف لكل نوع.",
                )
            checked.add(key)
            if room_counts.get(key, 0) < minimum.min_count:
                raise PydanticCustomError(
                    "requirements_room_count_below_minimum",
                    "عدد الغرف المطلوب لأحد الأنواع أقل من الحد الأدنى الذي حددته.",
                )

        return self
