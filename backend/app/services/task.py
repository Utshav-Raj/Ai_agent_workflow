from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.encryption import encryption_service
from app.core.queue import queue_publisher
from app.core.utils import preview_text, sanitize_for_logs
from app.models.enums import DeliveryStatus, ScheduledTaskStatus, TaskStatus
from app.models.user import ActionLog, EmailDelivery, ScheduledItem, User, WorkflowTask
from app.schemas.task import ActionLogResponse, TaskDetailResponse, TaskSummaryResponse

try:  # pragma: no cover - import guard
    from opentelemetry.propagate import inject
except Exception:  # pragma: no cover
    inject = None


class TaskService:
    async def create_task(
        self,
        session: AsyncSession,
        *,
        user: User,
        command: str,
        idempotency_key: str,
    ) -> WorkflowTask:
        existing_task = await session.scalar(
            select(WorkflowTask).where(WorkflowTask.idempotency_key == idempotency_key)
        )
        if existing_task is not None:
            return existing_task

        task = WorkflowTask(
            user_id=user.id,
            idempotency_key=idempotency_key,
            status=TaskStatus.pending.value,
            natural_language_command_encrypted=encryption_service.encrypt(command),
            command_preview=preview_text(command),
        )
        session.add(task)
        await session.flush()
        await self.add_action_log(
            session,
            task=task,
            step="submitted",
            input_data={"command": preview_text(command, 300)},
        )
        await session.commit()
        await session.refresh(task)

        headers: dict[str, Any] = {"x-task-id": task.id}
        if inject is not None:
            inject(headers)
        try:
            await queue_publisher.publish_task({"task_id": task.id, "user_id": user.id}, headers=headers)
        except Exception as exc:
            task.status = TaskStatus.failed.value
            task.error_message = preview_text(str(exc), 300)
            await self.add_action_log(
                session,
                task=task,
                step="failed",
                output_data={"error": preview_text(str(exc), 300)},
            )
            await session.commit()
            raise

        task.status = TaskStatus.queued.value
        await self.add_action_log(
            session,
            task=task,
            step="queued",
            output_data={"queue": "workflow_tasks"},
        )
        await session.commit()
        await session.refresh(task)
        return task

    async def list_user_tasks(self, session: AsyncSession, *, user_id: str) -> list[WorkflowTask]:
        result = await session.scalars(
            select(WorkflowTask)
            .where(WorkflowTask.user_id == user_id)
            .order_by(WorkflowTask.created_at.desc())
        )
        return list(result)

    async def get_task_for_user(
        self,
        session: AsyncSession,
        *,
        task_id: str,
        user_id: str,
        is_admin: bool,
    ) -> WorkflowTask:
        stmt = (
            select(WorkflowTask)
            .options(selectinload(WorkflowTask.action_logs))
            .where(WorkflowTask.id == task_id)
        )
        if not is_admin:
            stmt = stmt.where(WorkflowTask.user_id == user_id)
        task = await session.scalar(stmt)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    async def claim_task(
        self,
        session: AsyncSession,
        *,
        task_id: str,
        worker_id: str,
        trace_id: str | None,
    ) -> WorkflowTask | None:
        result = await session.execute(
            update(WorkflowTask)
            .where(
                WorkflowTask.id == task_id,
                WorkflowTask.status.in_([TaskStatus.pending.value, TaskStatus.queued.value]),
            )
            .values(
                status=TaskStatus.processing.value,
                worker_id=worker_id,
                trace_id=trace_id,
                started_at=datetime.now(UTC),
            )
            .returning(WorkflowTask)
        )
        task = result.scalar_one_or_none()
        if task is None:
            await session.rollback()
            return None
        await session.commit()
        await session.refresh(task)
        return task

    async def add_action_log(
        self,
        session: AsyncSession,
        *,
        task: WorkflowTask,
        step: str,
        tool_name: str | None = None,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        worker_id: str | None = None,
        trace_id: str | None = None,
    ) -> None:
        session.add(
            ActionLog(
                task_id=task.id,
                user_id=task.user_id,
                step=step,
                tool_name=tool_name,
                input_data=sanitize_for_logs(input_data),
                output_data=sanitize_for_logs(output_data),
                worker_id=worker_id,
                trace_id=trace_id,
            )
        )
        await session.flush()

    async def record_scheduled_item(
        self,
        session: AsyncSession,
        *,
        task: WorkflowTask,
        title: str,
        description: str | None,
        scheduled_for: datetime,
    ) -> None:
        session.add(
            ScheduledItem(
                workflow_task_id=task.id,
                external_id=f"schedule-{task.id}-{int(scheduled_for.timestamp())}",
                title_encrypted=encryption_service.encrypt(title),
                description_encrypted=encryption_service.encrypt(description),
                scheduled_for=scheduled_for,
                status=ScheduledTaskStatus.scheduled.value,
            )
        )
        await session.flush()

    async def record_email_delivery(
        self,
        session: AsyncSession,
        *,
        task: WorkflowTask,
        recipient_email: str,
        subject: str,
        content: str,
        delivered: bool,
    ) -> None:
        session.add(
            EmailDelivery(
                workflow_task_id=task.id,
                recipient_email_encrypted=encryption_service.encrypt(recipient_email),
                subject_encrypted=encryption_service.encrypt(subject),
                content_encrypted=encryption_service.encrypt(content),
                delivery_status=DeliveryStatus.sent.value if delivered else DeliveryStatus.failed.value,
                delivered_at=datetime.now(UTC) if delivered else None,
            )
        )
        await session.flush()

    async def complete_task(
        self,
        session: AsyncSession,
        *,
        task: WorkflowTask,
        final_response: dict[str, Any],
        summary: str,
        worker_id: str,
        current_tool: str | None = None,
    ) -> WorkflowTask:
        task.status = TaskStatus.completed.value
        task.worker_id = worker_id
        task.current_tool = current_tool
        task.completed_at = datetime.now(UTC)
        task.response_summary_encrypted = encryption_service.encrypt(summary)
        task.result_payload_encrypted = encryption_service.encrypt_json(final_response)
        await self.add_action_log(
            session,
            task=task,
            step="completed",
            tool_name=current_tool,
            worker_id=worker_id,
            output_data=final_response,
        )
        await session.commit()
        await session.refresh(task)
        return task

    async def fail_task(
        self,
        session: AsyncSession,
        *,
        task: WorkflowTask,
        message: str,
        worker_id: str,
        tool_name: str | None = None,
    ) -> WorkflowTask:
        task.status = TaskStatus.failed.value
        task.worker_id = worker_id
        task.current_tool = tool_name
        task.error_message = preview_text(message, 400)
        task.completed_at = datetime.now(UTC)
        await self.add_action_log(
            session,
            task=task,
            step="failed",
            tool_name=tool_name,
            worker_id=worker_id,
            output_data={"error": preview_text(message, 400)},
        )
        await session.commit()
        await session.refresh(task)
        return task

    async def get_overview_counts(self, session: AsyncSession) -> dict[str, int]:
        total_tasks = await session.scalar(select(func.count()).select_from(WorkflowTask)) or 0
        queued_tasks = await session.scalar(
            select(func.count()).select_from(WorkflowTask).where(WorkflowTask.status == TaskStatus.queued.value)
        ) or 0
        processing_tasks = await session.scalar(
            select(func.count()).select_from(WorkflowTask).where(WorkflowTask.status == TaskStatus.processing.value)
        ) or 0
        completed_tasks = await session.scalar(
            select(func.count()).select_from(WorkflowTask).where(WorkflowTask.status == TaskStatus.completed.value)
        ) or 0
        failed_tasks = await session.scalar(
            select(func.count()).select_from(WorkflowTask).where(WorkflowTask.status == TaskStatus.failed.value)
        ) or 0
        return {
            "total_tasks": int(total_tasks),
            "queued_tasks": int(queued_tasks),
            "processing_tasks": int(processing_tasks),
            "completed_tasks": int(completed_tasks),
            "failed_tasks": int(failed_tasks),
        }

    def serialize_task_summary(self, task: WorkflowTask) -> TaskSummaryResponse:
        return TaskSummaryResponse(
            id=task.id,
            status=TaskStatus(task.status),
            command_preview=task.command_preview,
            result_preview=encryption_service.decrypt(task.response_summary_encrypted),
            current_tool=task.current_tool,
            worker_id=task.worker_id,
            trace_id=task.trace_id,
            created_at=task.created_at,
            updated_at=task.updated_at,
            started_at=task.started_at,
            completed_at=task.completed_at,
        )

    def serialize_task_detail(self, task: WorkflowTask) -> TaskDetailResponse:
        return TaskDetailResponse(
            **self.serialize_task_summary(task).model_dump(),
            final_response=encryption_service.decrypt_json(task.result_payload_encrypted),
            action_logs=[
                ActionLogResponse.model_validate(action_log)
                for action_log in sorted(task.action_logs, key=lambda item: item.created_at)
            ],
        )


task_service = TaskService()
