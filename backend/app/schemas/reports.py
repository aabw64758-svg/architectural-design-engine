from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ReportView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    alternative_id: UUID
    template_version: str
    created_at: datetime
    checksum: str
    size: int
