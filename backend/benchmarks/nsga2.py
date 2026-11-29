from pathlib import Path
from time import perf_counter
import argparse
import json
import platform

from app.engine import GenerationSettings
from app.engine.evaluation.batch import AssessmentConfig
from app.engine.optimization import OptimizationSettings, optimize_layouts
from app.schemas.requirements import ProjectRequirements


FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark NSGA-II using the residential test fixture.")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")

    requirements = ProjectRequirements.model_validate_json((FIXTURES / "residential_villa.json").read_bytes())
    assessment = AssessmentConfig.model_validate_json((FIXTURES / "experimental_residential_assessment.json").read_bytes())
    geometry = GenerationSettings(seed=187, requested=10)
    settings = OptimizationSettings()
    runs = []
    for _ in range(args.runs):
        started = perf_counter()
        result = optimize_layouts(requirements, geometry, assessment, settings)
        runs.append({
            "seconds": round(perf_counter() - started, 6),
            "selected": len(result.alternatives),
            "front_size": result.pareto_front_size,
            "evaluations": result.evaluations,
            "issue": None if result.issue is None else result.issue.code,
        })
    print(json.dumps({
        "system": platform.system(), "architecture": platform.machine(), "python": platform.python_version(),
        "site_m": [str(requirements.site.width), str(requirements.site.depth)],
        "floors": requirements.floor_count, "rooms": sum(group.count for group in requirements.rooms),
        "seed": geometry.seed, "requested": geometry.requested,
        "settings": settings.model_dump(mode="json"), "runs": runs,
    }, indent=2))


if __name__ == "__main__":
    main()
