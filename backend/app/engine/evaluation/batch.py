from pydantic import Field, field_validator

from app.engine.constraints.checks import validate_rule_catalog
from app.engine.constraints.models import PolicyModel, RuleDefinition, Severity
from app.engine.evaluation.metrics import evaluate_plan
from app.engine.evaluation.models import Evaluation, EvaluationInputs
from app.engine.generation.layout import GenerationResult, layout_fingerprint
from app.engine.ranking.weighted import Ranking, RankingWeights, rank_alternatives
from app.schemas.requirements import ProjectRequirements


class AssessmentConfig(PolicyModel):
    evaluation: EvaluationInputs = Field(default_factory=EvaluationInputs)
    rules: tuple[RuleDefinition, ...] = ()
    budget_severity: Severity | None = None
    ranking: RankingWeights | None = None

    @field_validator("rules")
    @classmethod
    def check_catalog(cls, rules: tuple[RuleDefinition, ...]) -> tuple[RuleDefinition, ...]:
        validate_rule_catalog(rules)
        return rules


class EvaluatedAlternative(PolicyModel):
    alternative_id: str
    evaluation: Evaluation


class AssessedGeneration(PolicyModel):
    generation: GenerationResult
    config: AssessmentConfig
    alternatives: tuple[EvaluatedAlternative, ...]
    ranking: Ranking | None


def assess_generation(
    generation: GenerationResult, requirements: ProjectRequirements, config: AssessmentConfig,
) -> AssessedGeneration:
    evaluations = {
        layout_fingerprint(plan): evaluate_plan(
            plan, requirements, config.evaluation, config.rules, budget_severity=config.budget_severity,
        )
        for plan in generation.alternatives
    }
    return AssessedGeneration(
        generation=generation,
        config=config,
        alternatives=tuple(
            EvaluatedAlternative(alternative_id=identifier, evaluation=evaluation)
            for identifier, evaluation in evaluations.items()
        ),
        ranking=None if config.ranking is None else rank_alternatives(evaluations, config.ranking),
    )
