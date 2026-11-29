import argparse
from pathlib import Path

from pydantic import ValidationError

from app.engine import GenerationSettings, generate_layouts
from app.schemas.requirements import ProjectRequirements


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate residential floor-plan geometry as JSON.")
    parser.add_argument("requirements", type=Path, help="JSON object containing project requirements")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--count", type=int, default=5, help="Number of distinct layouts to request")
    parser.add_argument("--attempts", type=int, default=120, help="Search limit")
    args = parser.parse_args()
    try:
        requirements = ProjectRequirements.model_validate_json(args.requirements.read_bytes())
        settings = GenerationSettings(seed=args.seed, requested=args.count, max_attempts=args.attempts)
    except (OSError, ValidationError) as error:
        parser.error(str(error))

    result = generate_layouts(requirements, settings)
    print(result.model_dump_json(indent=2, exclude_computed_fields=True))
    return 0 if result.alternatives else 1


if __name__ == "__main__":
    raise SystemExit(main())
