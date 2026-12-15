from uuid import UUID

from pydantic import BaseModel


class WorkspaceSummary(BaseModel):
    id: UUID
    name: str
    slug: str


class OrganizationSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    role: str
    workspaces: list[WorkspaceSummary]


class UserSummary(BaseModel):
    id: UUID
    email: str
    display_name: str


class MeResponse(BaseModel):
    user: UserSummary
    organizations: list[OrganizationSummary]
    auth_mode: str
