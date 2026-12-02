from __future__ import annotations

import os
from typing import Dict

import psutil

WARNING_THRESHOLD = 70.0
CRITICAL_THRESHOLD = 85.0
CPU_SAMPLE_INTERVAL_SECONDS = 0.5


def collect_system_metrics() -> Dict[str, float]:
    """Collect real-time CPU, memory, and disk utilization percentages."""
    # A short sampling interval prevents psutil.cpu_percent() from returning 0.0 on the first call.
    cpu_percent = round(psutil.cpu_percent(interval=CPU_SAMPLE_INTERVAL_SECONDS), 1)
    memory_percent = round(psutil.virtual_memory().percent, 1)

    # Resolve the root path cross-platform ('/' on POSIX, current drive root on Windows).
    disk_root = os.path.abspath(os.sep)
    disk_percent = round(psutil.disk_usage(disk_root).percent, 1)

    return {
        "cpu_percent": cpu_percent,
        "memory_percent": memory_percent,
        "disk_percent": disk_percent,
    }


def classify_system_status(metrics: Dict[str, float]) -> str:
    """Classify overall system health based on the highest resource utilization."""
    peak_usage = max(
        metrics["cpu_percent"],
        metrics["memory_percent"],
        metrics["disk_percent"],
    )

    if peak_usage > CRITICAL_THRESHOLD:
        return "CRITICAL"
    if peak_usage > WARNING_THRESHOLD:
        return "WARNING"
    return "HEALTHY"
