from datetime import datetime
from typing import Any

from pydantic import Field

from app.models.enums import TaskStatus
from app.schemas.common import BaseSchema


class CreateTaskRequest(BaseSchema):
    command: str = Field(min_length=5, max_length=5000)


class ActionLogResponse(BaseSchema):
    id: str
    step: str
    tool_name: str | None = None
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    worker_id: str | None = None
    trace_id: str | None = None
    created_at: datetime


class TaskSummaryResponse(BaseSchema):
    id: str
    status: TaskStatus
    command_preview: str
    result_preview: str | None = None
    current_tool: str | None = None
    worker_id: str | None = None
    trace_id: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class TaskDetailResponse(TaskSummaryResponse):
    final_response: dict[str, Any] | None = None
    action_logs: list[ActionLogResponse]
