import argparse
from pathlib import Path

from pydantic import ValidationError

from app.engine import GenerationSettings, generate_layouts
from app.engine.evaluation.batch import AssessmentConfig, assess_generation
from app.engine.optimization import OptimizationSettings, optimize_layouts
from app.schemas.requirements import ProjectRequirements


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate residential floor-plan geometry as JSON.")
    parser.add_argument("requirements", type=Path, help="JSON object containing project requirements")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--count", type=int, default=5, help="Number of distinct layouts to request")
    parser.add_argument("--attempts", type=int, default=120, help="Search limit")
    parser.add_argument("--assessment", type=Path, help="Optional evaluation and rules JSON")
    parser.add_argument("--optimize", action="store_true", help="Run multi-objective NSGA-II optimization")
    parser.add_argument("--budget-mode", choices=("soft", "hard"), default="soft")
    parser.add_argument("--population", type=int, default=40)
    parser.add_argument("--generations", type=int, default=14)
    args = parser.parse_args()
    try:
        requirements = ProjectRequirements.model_validate_json(args.requirements.read_bytes())
        settings = GenerationSettings(seed=args.seed, requested=args.count, max_attempts=args.attempts)
        config = (
            AssessmentConfig.model_validate_json(args.assessment.read_bytes())
            if args.assessment is not None else None
        )
        if args.optimize and config is None:
            parser.error("--optimize requires --assessment with a cost rate in the project's currency")
        optimization = (
            OptimizationSettings(
                population_size=args.population, generations=args.generations, budget_mode=args.budget_mode,
            )
            if args.optimize else None
        )
    except (OSError, ValidationError) as error:
        parser.error(str(error))

    if optimization is not None and config is not None:
        result = optimize_layouts(requirements, settings, config, optimization)
        print(result.model_dump_json(indent=2))
        return 0 if result.alternatives else 1

    result = generate_layouts(requirements, settings)
    output = result if config is None else assess_generation(result, requirements, config)
    print(output.model_dump_json(indent=2, exclude_computed_fields=config is None))
    return 0 if result.alternatives else 1


if __name__ == "__main__":
    raise SystemExit(main())
