from __future__ import annotations

from typing import Any


def build_hybrid_observability(
    run_metadata: dict[str, Any],
    stage_statuses: dict[str, str],
) -> dict[str, Any]:
    llm_calls = run_metadata.get("llm_calls", []) if isinstance(run_metadata, dict) else []

    total_calls = len(llm_calls)
    total_latency_ms = 0.0
    status_counts: dict[str, int] = {}
    stage_errors: dict[str, str] = {}
    recent_errors: list[dict[str, Any]] = []
    for call in llm_calls:
        if not isinstance(call, dict):
            continue
        total_latency_ms += float(call.get("latency_ms", 0.0) or 0.0)
        status = str(call.get("status", "unknown"))
        status_counts[status] = status_counts.get(status, 0) + 1
        stage_name = str(call.get("stage_name", "unknown"))
        error_text = str(call.get("error", "") or "")
        if error_text:
            stage_errors[stage_name] = error_text
            recent_errors.append(
                {
                    "stage_name": stage_name,
                    "status": status,
                    "error": error_text,
                    "created_at": str(call.get("created_at", "") or ""),
                    "attempts": int(call.get("attempts", 0) or 0),
                }
            )

    fallback_count = status_counts.get("fallback", 0)
    invalid_payload_count = status_counts.get("invalid_llm_payload", 0)
    success_count = status_counts.get("success", 0)
    avg_latency_ms = round(total_latency_ms / total_calls, 3) if total_calls else 0.0

    return {
        "observability_version": "1.0.0",
        "call_count": total_calls,
        "success_count": success_count,
        "fallback_count": fallback_count,
        "invalid_payload_count": invalid_payload_count,
        "status_counts": dict(sorted(status_counts.items(), key=lambda item: item[0])),
        "total_latency_ms": round(total_latency_ms, 3),
        "avg_latency_ms": avg_latency_ms,
        "stage_statuses": stage_statuses,
        "stage_errors": stage_errors,
        "recent_errors": recent_errors[-10:],
    }
