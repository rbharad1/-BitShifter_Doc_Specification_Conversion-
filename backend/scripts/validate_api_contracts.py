from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
backend_root_str = str(BACKEND_ROOT)
if backend_root_str not in sys.path:
    sys.path.insert(0, backend_root_str)

from app.main import app


REQUIRED_ROUTES = {
    "/api/v1/health",
    "/api/v1/auth/token",
    "/api/v1/documents/jobs/compile-path",
    "/api/v1/documents/jobs/{job_id}",
    "/api/v1/documents/artifacts",
    "/api/v1/runs",
    "/api/v1/jobs",
    "/api/v1/admin/cleanup",
    "/api/v1/admin/schema-version",
    "/api/v1/admin/audit-logs",
    "/api/v1/admin/audit-logs/export",
    "/api/v1/admin/operations-summary",
    "/api/v1/admin/alerts",
    "/api/v1/admin/alert-states",
    "/api/v1/admin/alerts/{alert_id}/acknowledge",
    "/api/v1/admin/alerts/{alert_id}/suppress",
    "/api/v1/admin/alerts/{alert_id}/clear",
    "/api/v1/admin/alerts/reconcile",
    "/api/v1/admin/alerts/notification-plan",
    "/api/v1/admin/alerts/notifications",
    "/api/v1/admin/alerts/notifications/dispatch",
}


if __name__ == "__main__":
    routes = {route.path for route in app.routes}
    missing = sorted(REQUIRED_ROUTES - routes)
    if missing:
        raise SystemExit("API contract check failed, missing routes: " + ", ".join(missing))
    print(f"API contract check passed: {len(REQUIRED_ROUTES)} required routes present")
