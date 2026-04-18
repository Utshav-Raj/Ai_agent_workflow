from datetime import datetime

from app.models.enums import TaskStatus, UserRole
from app.schemas.common import BaseSchema


class AdminUserResponse(BaseSchema):
    id: str
    masked_email: str
    role: UserRole
    is_active: bool
    total_tasks: int
    created_at: datetime
    last_login_at: datetime | None = None


class AdminTaskResponse(BaseSchema):
    id: str
    user_id: str
    command_preview: str
    status: TaskStatus
    worker_id: str | None = None
    trace_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class AdminOverviewResponse(BaseSchema):
    total_users: int
    total_admins: int
    total_tasks: int
    queued_tasks: int
    processing_tasks: int
    completed_tasks: int
    failed_tasks: int
