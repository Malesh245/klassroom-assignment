from __future__ import annotations

import logging
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

from ai_service import generate_ai_analysis
from metrics import classify_system_status, collect_system_metrics

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


class SystemMetrics(BaseModel):
    cpu_percent: float
    memory_percent: float
    disk_percent: float


class AIAnalysis(BaseModel):
    summary: str
    recommendation: str


class HealthReportResponse(BaseModel):
    timestamp: str
    status: str
    metrics: SystemMetrics
    ai_analysis: AIAnalysis


app = FastAPI(
    title="Smart Server Health Diagnostics API",
    description="Collects local system health metrics and generates Groq AI diagnostics.",
    version="1.0.0",
)


@app.get("/api/health-report", response_model=HealthReportResponse)
def get_health_report() -> HealthReportResponse:
    """Fetch live system metrics, classify health status, and generate AI diagnostics."""
    metrics = collect_system_metrics()
    status = classify_system_status(metrics)
    ai_analysis = generate_ai_analysis(metrics, status)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return HealthReportResponse(
        timestamp=timestamp,
        status=status,
        metrics=SystemMetrics(**metrics),
        ai_analysis=AIAnalysis(**ai_analysis),
    )
