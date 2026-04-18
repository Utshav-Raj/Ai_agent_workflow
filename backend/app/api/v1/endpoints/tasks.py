from uuid import uuid4

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db_session
from app.models.enums import UserRole
from app.schemas.task import CreateTaskRequest, TaskDetailResponse, TaskSummaryResponse
from app.services.task import task_service

router = APIRouter()


@router.post("", response_model=TaskSummaryResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_task(
    payload: CreateTaskRequest,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TaskSummaryResponse:
    task = await task_service.create_task(
        session,
        user=current_user,
        command=payload.command,
        idempotency_key=idempotency_key or str(uuid4()),
    )
    return task_service.serialize_task_summary(task)


@router.get("", response_model=list[TaskSummaryResponse])
async def list_tasks(
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[TaskSummaryResponse]:
    tasks = await task_service.list_user_tasks(session, user_id=current_user.id)
    return [task_service.serialize_task_summary(task) for task in tasks]


@router.get("/{task_id}", response_model=TaskDetailResponse)
async def get_task(
    task_id: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> TaskDetailResponse:
    task = await task_service.get_task_for_user(
        session,
        task_id=task_id,
        user_id=current_user.id,
        is_admin=current_user.role == UserRole.admin,
    )
    return task_service.serialize_task_detail(task)
