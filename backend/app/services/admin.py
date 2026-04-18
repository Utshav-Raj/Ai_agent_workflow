from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import encryption_service
from app.core.utils import mask_email
from app.models.enums import UserRole
from app.models.user import User, WorkflowTask
from app.schemas.admin import AdminOverviewResponse, AdminTaskResponse, AdminUserResponse
from app.services.task import task_service


class AdminService:
    async def get_overview(self, session: AsyncSession) -> AdminOverviewResponse:
        total_users = await session.scalar(select(func.count()).select_from(User)) or 0
        total_admins = await session.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.admin)
        ) or 0
        task_counts = await task_service.get_overview_counts(session)
        return AdminOverviewResponse(
            total_users=int(total_users),
            total_admins=int(total_admins),
            **task_counts,
        )

    async def list_users(self, session: AsyncSession) -> list[AdminUserResponse]:
        rows = await session.execute(
            select(User, func.count(WorkflowTask.id))
            .outerjoin(WorkflowTask, WorkflowTask.user_id == User.id)
            .group_by(User.id)
            .order_by(User.created_at.desc())
        )
        users: list[AdminUserResponse] = []
        for user, task_count in rows.all():
            email = encryption_service.decrypt(user.email_encrypted) or ""
            users.append(
                AdminUserResponse(
                    id=user.id,
                    masked_email=mask_email(email),
                    role=user.role,
                    is_active=user.is_active,
                    total_tasks=int(task_count),
                    created_at=user.created_at,
                    last_login_at=user.last_login_at,
                )
            )
        return users

    async def list_tasks(self, session: AsyncSession) -> list[AdminTaskResponse]:
        tasks = await session.scalars(
            select(WorkflowTask).order_by(WorkflowTask.created_at.desc())
        )
        return [
            AdminTaskResponse(
                id=task.id,
                user_id=task.user_id,
                command_preview=task.command_preview,
                status=task.status,
                worker_id=task.worker_id,
                trace_id=task.trace_id,
                created_at=task.created_at,
                completed_at=task.completed_at,
            )
            for task in tasks
        ]


admin_service = AdminService()
