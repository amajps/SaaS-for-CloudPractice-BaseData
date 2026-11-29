from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, SecretStr, StringConstraints

Department = Literal["DevOps", "Security"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(StrictInput):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    password: SecretStr


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class PlanUsage(BaseModel):
    tenant_id: str
    organisation: str
    plan: str
    article_limit: int | None
    current: int


class Profile(BaseModel):
    id: int
    username: str
    role: str
    department: Department | None
    tenant_id: str
    organisation: str
    plan: str
    article_limit: int | None


class CreateArticle(StrictInput):
    title: Title
    body: Body
    department: Department | None = None


class ChangeDepartment(StrictInput):
    department: Department


class ArticleSummary(BaseModel):
    id: UUID
    title: str
    department: Department
    author: str
    created_at: datetime


class Article(ArticleSummary):
    tenant_id: str
    body: str
    author_id: int


class Error(BaseModel):
    error: str
    message: str


class PlanLimitError(Error):
    limit: int
    current: int
