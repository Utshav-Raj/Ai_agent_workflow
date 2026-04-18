from __future__ import annotations

import json
from typing import Any

import aio_pika

from app.core.config import get_settings


class QueuePublisher:
    _instance: "QueuePublisher | None" = None

    def __new__(cls) -> "QueuePublisher":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self.connection: aio_pika.abc.AbstractRobustConnection | None = None
        self.channel: aio_pika.abc.AbstractRobustChannel | None = None
        self._initialized = True

    async def connect(self) -> None:
        settings = get_settings()
        if self.connection and not self.connection.is_closed:
            return
        self.connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self.channel = await self.connection.channel(publisher_confirms=True)
        await self.channel.declare_queue(settings.workflow_queue_name, durable=True)

    async def publish_task(self, payload: dict[str, Any], headers: dict[str, Any] | None = None) -> None:
        await self.connect()
        assert self.channel is not None
        settings = get_settings()
        await self.channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(payload).encode("utf-8"),
                content_type="application/json",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                headers=headers or {},
                message_id=payload["task_id"],
            ),
            routing_key=settings.workflow_queue_name,
        )

    async def close(self) -> None:
        if self.channel and not self.channel.is_closed:
            await self.channel.close()
        if self.connection and not self.connection.is_closed:
            await self.connection.close()


queue_publisher = QueuePublisher()
