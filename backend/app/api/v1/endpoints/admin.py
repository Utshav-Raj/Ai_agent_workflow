from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.database import get_db_session
from app.schemas.admin import AdminOverviewResponse, AdminTaskResponse, AdminUserResponse
from app.schemas.task import TaskDetailResponse
from app.services.admin import admin_service
from app.services.task import task_service

router = APIRouter()


@router.get("/overview", response_model=AdminOverviewResponse)
async def overview(
    _: object = Depends(get_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> AdminOverviewResponse:
    return await admin_service.get_overview(session)


@router.get("/users", response_model=list[AdminUserResponse])
async def list_users(
    _: object = Depends(get_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> list[AdminUserResponse]:
    return await admin_service.list_users(session)


@router.get("/tasks", response_model=list[AdminTaskResponse])
async def list_tasks(
    _: object = Depends(get_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> list[AdminTaskResponse]:
    return await admin_service.list_tasks(session)


@router.get("/tasks/{task_id}", response_model=TaskDetailResponse)
async def task_detail(
    task_id: str,
    admin=Depends(get_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> TaskDetailResponse:
    task = await task_service.get_task_for_user(
        session,
        task_id=task_id,
        user_id=admin.id,
        is_admin=True,
    )
    return task_service.serialize_task_detail(task)
