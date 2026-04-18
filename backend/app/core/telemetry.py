from __future__ import annotations

import logging

from fastapi import FastAPI

from app.core.config import get_settings

logger = logging.getLogger(__name__)

try:  # pragma: no cover - import guard
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
except Exception:  # pragma: no cover
    trace = None
    OTLPSpanExporter = None
    FastAPIInstrumentor = None
    Resource = None
    TracerProvider = None
    BatchSpanProcessor = None


def configure_telemetry(app: FastAPI | None = None, service_name: str | None = None) -> None:
    settings = get_settings()
    if not settings.otel_enabled or trace is None or TracerProvider is None:
        return

    provider = TracerProvider(
        resource=Resource.create({"service.name": service_name or settings.otel_service_name})
    )
    exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    if app is not None and FastAPIInstrumentor is not None:
        FastAPIInstrumentor.instrument_app(app)
        logger.info("fastapi telemetry enabled")


def get_tracer(name: str):
    if trace is None:  # pragma: no cover
        return None
    return trace.get_tracer(name)
