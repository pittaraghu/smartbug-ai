from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProjectCreate(BaseModel):
    name: str
    target_url: str
    github_repo: str | None = None
    local_file_path: str | None = None


class ProjectRead(ProjectCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BugCreate(BaseModel):
    project_id: int
    title: str
    error_log: str
    status: str = "Open"
    stack_trace: str | None = None
    screenshot_path: str | None = None
    ai_explanation: str | None = None
    ai_root_cause: str | None = None
    ai_code_fix: str | None = None
    pr_url: str | None = None


class BugRead(BugCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BugStatusUpdate(BaseModel):
    status: str