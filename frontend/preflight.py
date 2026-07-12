from __future__ import annotations

from pathlib import Path
import socket
import time
from typing import Any

from http_client import RequestException, get


DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_FRONTEND_PORT = 8501
DEFAULT_PORT_SEARCH_LIMIT = 20


def find_available_port(host: str, preferred_port: int, search_limit: int = DEFAULT_PORT_SEARCH_LIMIT) -> tuple[int, bool]:
    attempts = max(1, int(search_limit))
    for offset in range(attempts):
        candidate = int(preferred_port) + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, candidate))
            except OSError:
                continue
        return candidate, offset == 0
    raise RuntimeError(f"No free port found from {preferred_port} to {preferred_port + attempts - 1}")


def inspect_sample_documents(sample_documents: dict[str, Path]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for label, path in sample_documents.items():
        items.append(
            {
                "label": label,
                "path": str(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            }
        )
    return items


def check_backend(api_url: str, timeout: float = 5.0) -> dict[str, Any]:
    health_url = f"{api_url.rstrip('/')}/health"
    started = time.perf_counter()
    try:
        response = get(health_url, timeout=timeout)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        if response.ok:
            payload = response.json()
            return {
                "status": str(payload.get("status", "ok")),
                "reachable": True,
                "latency_ms": latency_ms,
                "detail": f"GET {health_url} returned {response.status_code}",
            }
        return {
            "status": "unhealthy",
            "reachable": False,
            "latency_ms": latency_ms,
            "detail": f"GET {health_url} returned {response.status_code}",
        }
    except RequestException as exc:
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            "status": "offline",
            "reachable": False,
            "latency_ms": latency_ms,
            "detail": str(exc),
        }


def generate_preflight_report(api_url: str, sample_documents: dict[str, Path]) -> dict[str, Any]:
    samples = inspect_sample_documents(sample_documents)
    return {
        "api_url": api_url,
        "backend": check_backend(api_url),
        "samples": samples,
        "missing_samples": sum(1 for item in samples if not item["exists"]),
        "available_samples": sum(1 for item in samples if item["exists"]),
    }