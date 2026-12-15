from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

OrganizationSlug = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80),
]


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, object]] | None
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
