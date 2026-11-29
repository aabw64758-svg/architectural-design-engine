from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from hashlib import sha256
import json
from multiprocessing import get_context
from threading import BoundedSemaphore

from fastapi import HTTPException

from app.auth.rate_limit import AuthRateLimiter
from app.engine.evaluation.batch import AssessmentConfig
from app.engine.generation.layout import GenerationSettings
from app.engine.optimization import OptimizationResult, OptimizationSettings, optimize_layouts
from app.schemas.generation import GenerationRequest
from app.schemas.requirements import ProjectRequirements


class GenerationWorker:
    def __init__(self, workers: int, attempts_per_minute: int) -> None:
        self.capacity = BoundedSemaphore(workers)
        self.rate_limit = AuthRateLimiter(
            attempts_per_minute, message="تجاوزت حد طلبات التوليد. أعد المحاولة لاحقًا.",
        )
        self.executor = ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn"))

    def run(
        self, owner: str, requirements: ProjectRequirements, geometry: GenerationSettings,
        assessment: AssessmentConfig, settings: OptimizationSettings,
    ) -> OptimizationResult:
        if not self.capacity.acquire(blocking=False):
            raise HTTPException(
                status_code=429, detail="محرك التوليد مشغول. أعد المحاولة.",
                headers={"Retry-After": "2"},
            )

        try:
            self.rate_limit.check(owner)
            return self.executor.submit(optimize_layouts, requirements, geometry, assessment, settings).result()
        except BrokenProcessPool:
            raise HTTPException(status_code=503, detail="تعذّر الوصول إلى عامل التوليد.") from None
        finally:
            self.capacity.release()

    def close(self) -> None:
        self.executor.shutdown(wait=True, cancel_futures=True)


def request_key(data: GenerationRequest) -> str:
    version = OptimizationResult.model_fields["engine_version"].default
    payload = json.dumps(
        (version, data.model_dump(mode="json")), sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    )
    return sha256(payload.encode("utf-8")).hexdigest()
