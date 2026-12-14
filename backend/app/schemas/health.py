from typing import Literal

from pydantic import BaseModel

Status = Literal["ok", "error"]


class LivenessResponse(BaseModel):
    status: Status


class ReadinessResponse(BaseModel):
    status: Status
    checks: dict[str, Status]
