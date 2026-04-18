from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import socket
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import aio_pika
import pandas as pd
from dateutil import parser as date_parser
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import database_manager
from app.core.email import email_service
from app.core.encryption import encryption_service
from app.core.logging import configure_logging
from app.core.telemetry import configure_telemetry, get_tracer
from app.core.utils import preview_text
from app.models.user import WorkflowTask
from app.services.task import task_service

logger = logging.getLogger(__name__)
settings = get_settings()
WORKER_ID = os.getenv("WORKER_ID", socket.gethostname())
configure_logging()
configure_telemetry(service_name=os.getenv("OTEL_SERVICE_NAME", "workflow-worker"))
tracer = get_tracer(__name__)

try:  # pragma: no cover - import guard
    from anthropic import AsyncAnthropic
except Exception:  # pragma: no cover
    AsyncAnthropic = None

try:  # pragma: no cover - import guard
    from opentelemetry import trace
    from opentelemetry.propagate import extract
except Exception:  # pragma: no cover
    trace = None
    extract = None

EMAIL_REGEX = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
CSV_PATH_REGEX = re.compile(r"(/[^\s]+\.csv)")

SYSTEM_PROMPT = """
You are an AI workflow automation agent for a hackathon demo.
Understand the user's intent and use the provided tools to complete the workflow.
If the task requires multiple steps, chain tools deliberately and only use the tools needed.
Always provide a concise final answer that explains what happened, the important results, and any follow-up actions.
Never expose secrets or raw authentication data.
"""

TOOLS = [
    {
        "name": "analyze_csv",
        "description": "Analyze a CSV file and return top trends, statistics, and insights",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string"},
                "query": {"type": "string"},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "schedule_task",
        "description": "Schedule a task or meeting at a given date/time",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "datetime": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["title", "datetime"],
        },
    },
    {
        "name": "summarize_and_send",
        "description": "Summarize a report or document and send it via email",
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "recipient_email": {"type": "string"},
                "subject": {"type": "string"},
            },
            "required": ["content", "recipient_email"],
        },
    },
]


def _trace_id_from_current_span() -> str | None:
    if trace is None:
        return None
    span_context = trace.get_current_span().get_span_context()
    if not span_context or not span_context.is_valid:
        return None
    return format(span_context.trace_id, "032x")


def _extract_emails(text: str) -> list[str]:
    return EMAIL_REGEX.findall(text)


def _extract_csv_path(text: str) -> str | None:
    match = CSV_PATH_REGEX.search(text)
    return match.group(1) if match else None


def _heuristic_summary(text: str, limit: int = 3) -> str:
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence.strip()]
    if not sentences:
        return preview_text(text, 240)
    selected = sentences[:limit]
    return " ".join(selected)


class WorkflowAgent:
    def __init__(self) -> None:
        self.client = AsyncAnthropic(api_key=settings.anthropic_api_key) if settings.anthropic_api_key and AsyncAnthropic else None

    async def run(self, command: str, task: WorkflowTask, session) -> tuple[str, dict[str, Any], str | None]:
        if self.client is None and not settings.allow_mock_ai_fallback:
            raise RuntimeError("Anthropic API key is required when mock fallback is disabled")
        if self.client is None:
            return await self._run_mock(command, task, session)
        return await self._run_with_anthropic(command, task, session)

    async def _run_with_anthropic(self, command: str, task: WorkflowTask, session) -> tuple[str, dict[str, Any], str | None]:
        messages: list[dict[str, Any]] = [{"role": "user", "content": command}]
        latest_tool_name: str | None = None
        tool_outputs: list[dict[str, Any]] = []

        for _ in range(6):
            response = await self.client.messages.create(
                model=settings.anthropic_model,
                max_tokens=1200,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            assistant_content: list[dict[str, Any]] = []
            tool_results_payload: list[dict[str, Any]] = []
            selected_tools: list[str] = []

            for block in response.content:
                if getattr(block, "type", None) == "text":
                    assistant_content.append({"type": "text", "text": block.text})
                elif getattr(block, "type", None) == "tool_use":
                    selected_tools.append(block.name)
                    assistant_content.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )

            messages.append({"role": "assistant", "content": assistant_content})
            await task_service.add_action_log(
                session,
                task=task,
                step="intent_recognition",
                output_data={
                    "stop_reason": getattr(response, "stop_reason", None),
                    "selected_tools": selected_tools,
                },
                worker_id=WORKER_ID,
                trace_id=_trace_id_from_current_span(),
            )
            await session.commit()

            tool_uses = [block for block in response.content if getattr(block, "type", None) == "tool_use"]
            if not tool_uses:
                final_text = " ".join(
                    block.text for block in response.content if getattr(block, "type", None) == "text"
                ).strip()
                payload = {"message": final_text, "tool_results": tool_outputs}
                return final_text or "Workflow completed.", payload, latest_tool_name

            for block in tool_uses:
                latest_tool_name = block.name
                task.current_tool = latest_tool_name
                await task_service.add_action_log(
                    session,
                    task=task,
                    step="tool_selected",
                    tool_name=block.name,
                    input_data=block.input,
                    worker_id=WORKER_ID,
                    trace_id=_trace_id_from_current_span(),
                )
                await session.commit()

                result = await self.execute_tool(block.name, block.input, task, session)
                tool_outputs.append({"tool": block.name, "result": result})
                await task_service.add_action_log(
                    session,
                    task=task,
                    step="tool_executed",
                    tool_name=block.name,
                    output_data=result,
                    worker_id=WORKER_ID,
                    trace_id=_trace_id_from_current_span(),
                )
                await session.commit()
                tool_results_payload.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, default=str),
                    }
                )

            messages.append({"role": "user", "content": tool_results_payload})

        fallback_text = "Workflow finished after multiple tool steps."
        return fallback_text, {"message": fallback_text, "tool_results": tool_outputs}, latest_tool_name

    async def _run_mock(self, command: str, task: WorkflowTask, session) -> tuple[str, dict[str, Any], str | None]:
        tool_outputs: list[dict[str, Any]] = []
        selected_tools: list[tuple[str, dict[str, Any]]] = []
        lowered = command.lower()
        csv_path = _extract_csv_path(command)
        emails = _extract_emails(command)

        if csv_path or "csv" in lowered:
            selected_tools.append(
                (
                    "analyze_csv",
                    {
                        "file_path": csv_path or "/app/data/uploads/demo.csv",
                        "query": command,
                    },
                )
            )
        if any(keyword in lowered for keyword in ["schedule", "meeting", "tomorrow", "calendar"]):
            selected_tools.append(
                (
                    "schedule_task",
                    {
                        "title": "Scheduled workflow task",
                        "datetime": command,
                        "description": command,
                    },
                )
            )
        if any(keyword in lowered for keyword in ["email", "send", "report", "summary"]):
            selected_tools.append(
                (
                    "summarize_and_send",
                    {
                        "content": command,
                        "recipient_email": emails[0] if emails else "demo@example.com",
                        "subject": "Workflow summary",
                    },
                )
            )

        if not selected_tools:
            selected_tools.append(
                (
                    "schedule_task",
                    {
                        "title": "Follow-up task",
                        "datetime": datetime.now(UTC).isoformat(),
                        "description": command,
                    },
                )
            )

        await task_service.add_action_log(
            session,
            task=task,
            step="intent_recognition",
            output_data={"selected_tools": [tool_name for tool_name, _ in selected_tools], "mode": "mock"},
            worker_id=WORKER_ID,
            trace_id=_trace_id_from_current_span(),
        )
        await session.commit()

        latest_tool: str | None = None
        for tool_name, tool_input in selected_tools:
            latest_tool = tool_name
            task.current_tool = tool_name
            await task_service.add_action_log(
                session,
                task=task,
                step="tool_selected",
                tool_name=tool_name,
                input_data=tool_input,
                worker_id=WORKER_ID,
                trace_id=_trace_id_from_current_span(),
            )
            await session.commit()

            result = await self.execute_tool(tool_name, tool_input, task, session)
            tool_outputs.append({"tool": tool_name, "result": result})
            await task_service.add_action_log(
                session,
                task=task,
                step="tool_executed",
                tool_name=tool_name,
                output_data=result,
                worker_id=WORKER_ID,
                trace_id=_trace_id_from_current_span(),
            )
            await session.commit()

        final_text = self._compose_final_text(tool_outputs)
        return final_text, {"message": final_text, "tool_results": tool_outputs}, latest_tool

    async def execute_tool(
        self,
        tool_name: str,
        tool_input: dict[str, Any],
        task: WorkflowTask,
        session,
    ) -> dict[str, Any]:
        if tool_name == "analyze_csv":
            return await self._analyze_csv(tool_input)
        if tool_name == "schedule_task":
            return await self._schedule_task(tool_input, task, session)
        if tool_name == "summarize_and_send":
            return await self._summarize_and_send(tool_input, task, session)
        raise ValueError(f"Unsupported tool: {tool_name}")

    async def _analyze_csv(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        file_path = Path(tool_input["file_path"])
        if not file_path.exists():
            raise FileNotFoundError(f"CSV file not found at {file_path}")

        dataframe = pd.read_csv(file_path)
        numeric_columns = dataframe.select_dtypes(include=["number"]).columns.tolist()
        categorical_columns = dataframe.select_dtypes(exclude=["number"]).columns.tolist()

        numeric_summary: dict[str, Any] = {}
        for column in numeric_columns[:5]:
            series = dataframe[column].dropna()
            numeric_summary[column] = {
                "mean": round(float(series.mean()), 3) if not series.empty else None,
                "min": round(float(series.min()), 3) if not series.empty else None,
                "max": round(float(series.max()), 3) if not series.empty else None,
            }

        categorical_summary: dict[str, Any] = {}
        for column in categorical_columns[:3]:
            top_values = dataframe[column].astype(str).value_counts().head(3).to_dict()
            categorical_summary[column] = top_values

        top_correlations: list[dict[str, Any]] = []
        if len(numeric_columns) >= 2:
            correlation_matrix = dataframe[numeric_columns].corr(numeric_only=True).abs()
            seen_pairs: set[tuple[str, str]] = set()
            for row_name in correlation_matrix.index:
                for column_name, value in correlation_matrix.loc[row_name].items():
                    if row_name == column_name:
                        continue
                    pair = tuple(sorted((row_name, column_name)))
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    top_correlations.append(
                        {
                            "pair": list(pair),
                            "score": round(float(value), 3),
                        }
                    )
            top_correlations.sort(key=lambda item: item["score"], reverse=True)

        return {
            "rows": int(dataframe.shape[0]),
            "columns": int(dataframe.shape[1]),
            "query": tool_input.get("query"),
            "numeric_summary": numeric_summary,
            "categorical_summary": categorical_summary,
            "top_correlations": top_correlations[:5],
        }

    async def _schedule_task(
        self,
        tool_input: dict[str, Any],
        task: WorkflowTask,
        session,
    ) -> dict[str, Any]:
        tz = ZoneInfo(settings.default_timezone)
        parsed_datetime = date_parser.parse(tool_input["datetime"], fuzzy=True)
        if parsed_datetime.tzinfo is None:
            parsed_datetime = parsed_datetime.replace(tzinfo=tz)
        scheduled_for = parsed_datetime.astimezone(UTC)

        await task_service.record_scheduled_item(
            session,
            task=task,
            title=tool_input["title"],
            description=tool_input.get("description"),
            scheduled_for=scheduled_for,
        )
        await session.commit()

        return {
            "status": "scheduled",
            "title": tool_input["title"],
            "scheduled_for": scheduled_for.isoformat(),
            "timezone": settings.default_timezone,
        }

    async def _summarize_and_send(
        self,
        tool_input: dict[str, Any],
        task: WorkflowTask,
        session,
    ) -> dict[str, Any]:
        summary = _heuristic_summary(tool_input["content"])
        subject = tool_input.get("subject") or "Workflow summary"
        body = f"Automated summary:\n\n{summary}\n\nSent by the AI Workflow Automation Agent."

        await email_service.send_email(tool_input["recipient_email"], subject, body)
        await task_service.record_email_delivery(
            session,
            task=task,
            recipient_email=tool_input["recipient_email"],
            subject=subject,
            content=body,
            delivered=True,
        )
        await session.commit()

        return {
            "status": "sent",
            "recipient_email": tool_input["recipient_email"],
            "subject": subject,
            "summary": summary,
        }

    def _compose_final_text(self, tool_outputs: list[dict[str, Any]]) -> str:
        snippets = []
        for item in tool_outputs:
            tool = item["tool"]
            result = item["result"]
            if tool == "analyze_csv":
                snippets.append(
                    f"Analyzed the CSV with {result['rows']} rows and {result['columns']} columns."
                )
            elif tool == "schedule_task":
                snippets.append(f"Scheduled '{result['title']}' for {result['scheduled_for']}.")
            elif tool == "summarize_and_send":
                snippets.append(
                    f"Summarized the content and emailed it to {result['recipient_email']}."
                )
        return " ".join(snippets) if snippets else "Workflow completed."


agent = WorkflowAgent()


async def process_message(message: aio_pika.IncomingMessage) -> None:
    headers = dict(message.headers or {})
    context = extract(headers) if extract is not None else None
    span_manager = (
        tracer.start_as_current_span(
            "worker.process_task",
            context=context,
            attributes={"messaging.system": "rabbitmq", "worker.id": WORKER_ID},
        )
        if tracer is not None
        else None
    )

    if span_manager is None:
        await _handle_message(message)
        return

    with span_manager:
        await _handle_message(message)


async def _handle_message(message: aio_pika.IncomingMessage) -> None:
    async with message.process(requeue=True):
        payload = json.loads(message.body.decode("utf-8"))
        task_id = payload["task_id"]
        trace_id = _trace_id_from_current_span()

        async with database_manager.session_factory() as session:
            task = await task_service.claim_task(
                session,
                task_id=task_id,
                worker_id=WORKER_ID,
                trace_id=trace_id,
            )
            if task is None:
                logger.info("task already claimed", extra={"task_id": task_id, "worker_id": WORKER_ID})
                return

            await task_service.add_action_log(
                session,
                task=task,
                step="worker_claimed",
                output_data={"worker_id": WORKER_ID},
                worker_id=WORKER_ID,
                trace_id=trace_id,
            )
            await session.commit()

            hydrated_task = await session.scalar(select(WorkflowTask).where(WorkflowTask.id == task.id))
            assert hydrated_task is not None
            command = encryption_service.decrypt(hydrated_task.natural_language_command_encrypted) or ""

            try:
                final_text, final_payload, latest_tool = await agent.run(command, hydrated_task, session)
                await task_service.complete_task(
                    session,
                    task=hydrated_task,
                    final_response=final_payload,
                    summary=final_text,
                    worker_id=WORKER_ID,
                    current_tool=latest_tool,
                )
                logger.info(
                    "task completed",
                    extra={"task_id": task_id, "trace_id": trace_id, "worker_id": WORKER_ID},
                )
            except Exception as exc:
                await task_service.fail_task(
                    session,
                    task=hydrated_task,
                    message=str(exc),
                    worker_id=WORKER_ID,
                    tool_name=hydrated_task.current_tool,
                )
                logger.exception(
                    "task failed",
                    extra={"task_id": task_id, "trace_id": trace_id, "worker_id": WORKER_ID},
                )


async def main() -> None:
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue(settings.workflow_queue_name, durable=True)
        logger.info("worker started", extra={"worker_id": WORKER_ID})
        await queue.consume(process_message)
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
