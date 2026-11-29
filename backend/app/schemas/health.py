from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ready", "unavailable"]
    database: Literal["up", "down"]
