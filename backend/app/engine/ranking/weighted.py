from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.engine.constraints.models import PolicyModel
from app.engine.evaluation.models import Evaluation, MetricName


class RankingWeights(PolicyModel):
    weights: dict[MetricName, Annotated[Decimal, Field(ge=0, le=1000, max_digits=10, decimal_places=6)]]

    @field_validator("weights")
    @classmethod
    def require_positive_weight(cls, weights: dict[MetricName, Decimal]) -> dict[MetricName, Decimal]:
        if not any(weight > 0 for weight in weights.values()):
            raise ValueError("At least one ranking weight must be positive")
        return weights


class RankingEntry(PolicyModel):
    alternative_id: str
    position: int
    score: Decimal
    contributions: dict[MetricName, Decimal]


class UnrankedAlternative(PolicyModel):
    alternative_id: str
    reason: Literal["hard_constraint", "missing_metrics"]
    missing_metrics: tuple[MetricName, ...] = ()


class Ranking(PolicyModel):
    ranked: tuple[RankingEntry, ...]
    unranked: tuple[UnrankedAlternative, ...]


def rank_alternatives(alternatives: Mapping[str, Evaluation], weights: RankingWeights) -> Ranking:
    active = {name: weight for name, weight in sorted(weights.weights.items()) if weight > 0}
    total_weight = sum(active.values())
    ranked = []
    unranked = []
    for alternative_id, evaluation in sorted(alternatives.items()):
        if not evaluation.assessment.eligible:
            unranked.append(UnrankedAlternative(alternative_id=alternative_id, reason="hard_constraint"))
            continue

        scores = {name: getattr(evaluation, name).score for name in active}
        missing = tuple(name for name, score in scores.items() if score is None)
        if missing:
            unranked.append(UnrankedAlternative(
                alternative_id=alternative_id, reason="missing_metrics", missing_metrics=missing,
            ))
            continue

        contributions = {name: scores[name] * weight / total_weight for name, weight in active.items()}
        score = sum(scores[name] * weight for name, weight in active.items()) / total_weight
        ranked.append((score, alternative_id, contributions))

    ranked.sort(key=lambda row: (-row[0], row[1]))
    return Ranking(
        ranked=tuple(
            RankingEntry(alternative_id=alternative_id, position=position, score=score, contributions=contributions)
            for position, (score, alternative_id, contributions) in enumerate(ranked, start=1)
        ),
        unranked=tuple(unranked),
    )
