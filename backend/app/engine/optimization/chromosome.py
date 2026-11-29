from decimal import Decimal

import numpy as np
from numpy.typing import NDArray
from pymoo.core.repair import Repair
from pymoo.operators.sampling.rnd import FloatRandomSampling

from app.engine.generation.layout import GenerationSettings, LayoutContext, LayoutShape, bank_minimums, decode_layout
from app.engine.generation.packing import BankChoice, RoomPlacement, RoomToken, snap_down
from app.engine.geometry.models import BuildingPlan


class LayoutSampling(FloatRandomSampling):
    def _do(self, problem, n_samples, *args, random_state=None, **kwargs):
        candidates = super()._do(problem, n_samples, *args, random_state=random_state, **kwargs)
        candidates[:n_samples // 2, :2] = 0.65 + 0.35 * candidates[:n_samples // 2, :2]
        candidates[0, :3] = (1, 1, 0.5)
        if problem.settings.budget_mode == "hard":
            rate = problem.assessment.evaluation.cost_rate.amount_per_m2
            cap = problem.requirements.budget.amount / (rate * problem.decoder.context.floor_count)
            self.seed_near_budget(candidates[:n_samples // 2], problem.decoder, cap)
        return candidates

    @staticmethod
    def seed_near_budget(candidates: NDArray[np.float64], decoder: "LayoutDecoder", area_cap: Decimal) -> None:
        min_width, min_depth = decoder.minimum_dimensions(0)
        max_width, max_depth = decoder.context.buildable.width, decoder.context.buildable.depth
        if area_cap < min_width * min_depth:
            return

        widest = min(max_width, area_cap / min_depth)
        balanced = (area_cap * max_width / max_depth).sqrt()
        for genes in candidates:
            width = max(min_width, min(widest, balanced * Decimal(str(0.8 + 0.4 * genes[2]))))
            deepest = min(max_depth, area_cap / width)
            depth = max(min_depth, deepest * Decimal(str(0.94 + 0.06 * genes[3])))
            genes[0] = float((width - min_width) / (max_width - min_width)) if max_width > min_width else 0
            genes[1] = float((depth - min_depth) / (max_depth - min_depth)) if max_depth > min_depth else 0


class UnitIntervalRepair(Repair):
    def _do(self, problem, X, **kwargs):
        return np.clip(X, 0, 1)


class LayoutDecoder:
    def __init__(self, context: LayoutContext, settings: GenerationSettings) -> None:
        self.context = context
        self.settings = settings
        self.room_indices = {(room.group, room.number): i for i, room in enumerate(context.rooms)}
        self.size = 4 + 3 * len(context.rooms)

    def minimum_dimensions(self, stair_side: int) -> tuple[Decimal, Decimal]:
        widths, _, stair_depth = bank_minimums(self.context.floor_count, self.settings, stair_side)
        return self.settings.corridor_width_m + sum(widths), max(stair_depth, self.settings.min_room_side_m)

    def decode(self, genes: NDArray[np.float64]) -> BuildingPlan | None:
        context, settings = self.context, self.settings
        stair_side = int(genes[3] >= 0.5)
        min_width, min_depth = self.minimum_dimensions(stair_side)
        width = min_width + snap_down((context.buildable.width - min_width) * Decimal(str(genes[0])))
        depth = min_depth + snap_down((context.buildable.depth - min_depth) * Decimal(str(genes[1])))
        share = Decimal(str(genes[2]))
        room_genes = genes[4:].reshape((-1, 3))

        def keys(room: RoomToken) -> NDArray[np.float64]:
            return room_genes[self.room_indices[room.group, room.number]]

        def priority(room: RoomToken) -> Decimal:
            return -room.spec.min_area_m2 * Decimal(str(0.75 + 0.5 * keys(room)[0]))

        def choose_bank(room: RoomToken, choices: list[BankChoice]) -> BankChoice:
            preference = keys(room)[1]
            if room.spec.floor is None:
                count = 2 * context.floor_count
                target = min(int(count * preference), count - 1)
            else:
                target = room.spec.floor * 2 + int(preference >= 0.5)
            return min(choices, key=lambda choice: abs(choice[0].level * 2 + choice[0].side - target))

        def arrange(rooms: list[RoomPlacement]) -> None:
            rooms.sort(key=lambda placement: keys(placement[0])[2])

        return decode_layout(context, settings, LayoutShape(width, depth, share, stair_side), priority, choose_bank, arrange)
