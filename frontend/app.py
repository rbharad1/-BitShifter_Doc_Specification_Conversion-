from __future__ import annotations

import os
from pathlib import Path
import json

import streamlit as st

from http_client import RequestException, get, post
from preflight import DEFAULT_API_URL, generate_preflight_report


APP_TITLE = "HSIE Document Compiler"
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DOCUMENTS = {
    "Parsing Document / ds3231.pdf": WORKSPACE_ROOT / "Parsing Document" / "ds3231.pdf",
    "Problem Statement / Problem Statement 3.pdf": WORKSPACE_ROOT / "Problem Statement" / "Problem Statement 3.pdf",
}


def _render_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(circle at top left, #102a43 0%, #0b1320 45%, #060a12 100%);
            color: #e5eef7;
        }
        .block-container {
            padding-top: 2rem;
            max-width: 1120px;
        }
        [data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.1);
            padding: 1rem;
            border-radius: 16px;
        }
        .hero {
            padding: 1.4rem 1.5rem;
            border-radius: 24px;
            background: linear-gradient(135deg, rgba(46, 196, 182, 0.18), rgba(72, 149, 239, 0.12));
            border: 1px solid rgba(255, 255, 255, 0.08);
            margin-bottom: 1rem;
        }
        .subtle-card {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 18px;
            padding: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _to_markdown_excerpt(data: dict) -> str:
    metadata = data.get("raw_document", {}).get("metadata", {})
    structure = data.get("structure", {}).get("nodes", [])
    objects = data.get("semantic_objects", [])
    hir = data.get("hir", {})
    lines = [
        f"# {metadata.get('filename', 'Document')}",
        "",
        "## Structure",
    ]
    for node in structure[:12]:
        indent = "  " * max(int(node.get("level", 0)) - 1, 0)
        lines.append(f"{indent}- {node.get('title', 'Untitled')}")
    lines.extend([
        "",
        "## Extracted Objects",
    ])
    for item in objects[:12]:
        lines.append(f"- {item.get('kind', 'unknown')}: {item.get('content', '')[:120]}")
    lines.extend([
        "",
        "## HIR Summary",
        f"- Registers: {len(hir.get('register_entries', []))}",
        f"- Timing constraints: {len(hir.get('timing_constraints', []))}",
        f"- Signals: {len(hir.get('signal_entries', []))}",
    ])
    return "\n".join(lines)


def _compile_with_backend(api_url: str, uploaded_file) -> dict:
    response = post(
        f"{api_url.rstrip('/')}/documents/compile",
        files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")},
        timeout=max(5, float(st.session_state.get("request_timeout_seconds", 45))),
    )
    response.raise_for_status()
    return response.json()


def _compile_path_with_backend(api_url: str, sample_path: Path) -> dict:
    response = post(
        f"{api_url.rstrip('/')}/documents/compile-path",
        json_body={"path": str(sample_path.relative_to(WORKSPACE_ROOT)).replace("\\", "/")},
        timeout=max(5, float(st.session_state.get("request_timeout_seconds", 45))),
    )
    response.raise_for_status()
    return response.json()


def _outputs_with_backend(api_url: str, uploaded_file, hybrid: bool = True) -> dict:
    response = post(
        f"{api_url.rstrip('/')}/documents/outputs?hybrid={'true' if hybrid else 'false'}",
        files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")},
        timeout=max(5, float(st.session_state.get("request_timeout_seconds", 45))),
    )
    response.raise_for_status()
    return response.json()


def _outputs_path_with_backend(api_url: str, sample_path: Path, hybrid: bool = True) -> dict:
    response = post(
        f"{api_url.rstrip('/')}/documents/outputs-path",
        json_body={
            "path": str(sample_path.relative_to(WORKSPACE_ROOT)).replace("\\", "/"),
            "hybrid": bool(hybrid),
        },
        timeout=max(5, float(st.session_state.get("request_timeout_seconds", 45))),
    )
    response.raise_for_status()
    return response.json()


def _render_backend_error(prefix: str, exc: RequestException) -> None:
    message = str(exc)
    st.error(f"{prefix}: {message}")
    if "Read timed out" in message:
        st.info(
            "The backend call timed out before completion. "
            "Try lowering hybrid latency by checking Copilot auth/network readiness, "
            "or increase Request Timeout (s) in the sidebar for large documents."
        )


def _run_compile_with_progress(compile_fn, outputs_fn, source_label: str, hybrid: bool) -> None:
    """Run compile + outputs with a staged progress bar and status panel."""
    progress = st.progress(0, text="Starting...")
    mode_label = "hybrid LLM enrichment" if hybrid else "deterministic only"
    compile_error: RequestException | None = None
    outputs_error: RequestException | None = None
    with st.status(f"Processing {source_label} ({mode_label})...", expanded=True) as status:
        try:
            status.update(label="Step 1/2 — Compiling document (deterministic pipeline)...")
            progress.progress(20, text="Compiling document...")
            result = compile_fn()
            st.session_state["last_result"] = result
            st.session_state["last_outputs"] = None
            st.session_state["last_source"] = source_label
        except RequestException as exc:
            progress.progress(100, text="Compile failed")
            status.update(label="Compile failed", state="error")
            st.session_state["last_result"] = None
            st.session_state["last_outputs"] = None
            compile_error = exc

        if compile_error is None:
            progress.progress(55, text=f"Compiled. Generating artifacts ({mode_label})...")
            status.update(label=f"Step 2/2 — Generating artifacts ({mode_label})...")
            try:
                outputs = outputs_fn()
                st.session_state["last_outputs"] = outputs
                progress.progress(100, text="Complete")
                status.update(label=f"Done — {source_label}", state="complete")
            except RequestException as exc:
                progress.progress(100, text="Artifact generation failed")
                status.update(label="Compiled, but artifact generation failed", state="error")
                outputs_error = exc

    # Render errors outside the status box so the detail is always visible.
    if compile_error is not None:
        _render_backend_error("Compile failed", compile_error)
    elif outputs_error is not None:
        _render_backend_error("Generated outputs failed", outputs_error)




def _auth_headers(api_key: str, bearer_token: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    if api_key.strip():
        headers["x-api-key"] = api_key.strip()
    if bearer_token.strip():
        headers["Authorization"] = f"Bearer {bearer_token.strip()}"
    return headers


def _submit_compile_job(api_url: str, sample_path: Path, headers: dict[str, str], use_versioned_api: bool) -> dict:
    endpoint = "/api/v1/documents/jobs/compile-path" if use_versioned_api else "/documents/jobs/compile-path"
    response = post(
        f"{api_url.rstrip('/')}{endpoint}",
        json_body={"path": str(sample_path.relative_to(WORKSPACE_ROOT)).replace("\\", "/")},
        headers=headers,
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def _job_status(api_url: str, job_id: str, headers: dict[str, str], use_versioned_api: bool) -> dict:
    endpoint = f"/api/v1/documents/jobs/{job_id}" if use_versioned_api else f"/documents/jobs/{job_id}"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _list_runs(api_url: str, headers: dict[str, str], use_versioned_api: bool) -> dict:
    endpoint = "/api/v1/runs" if use_versioned_api else "/documents/runs"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _list_jobs(api_url: str, headers: dict[str, str], use_versioned_api: bool) -> dict:
    endpoint = "/api/v1/jobs" if use_versioned_api else "/documents/jobs"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_operations_summary(api_url: str, headers: dict[str, str], use_versioned_api: bool, window_hours: int) -> dict:
    endpoint = "/api/v1/admin/operations-summary" if use_versioned_api else "/documents/admin/operations-summary"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?window_hours={max(1, int(window_hours))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_audit_logs(api_url: str, headers: dict[str, str], use_versioned_api: bool, limit: int, path_prefix: str, role: str) -> dict:
    endpoint = "/api/v1/admin/audit-logs" if use_versioned_api else "/documents/admin/audit-logs"
    query = f"limit={max(1, int(limit))}"
    if path_prefix.strip():
        query += f"&path_prefix={path_prefix.strip()}"
    if role.strip():
        query += f"&role={role.strip()}"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?{query}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_audit_export(api_url: str, headers: dict[str, str], use_versioned_api: bool, limit: int) -> str:
    endpoint = "/api/v1/admin/audit-logs/export" if use_versioned_api else "/documents/admin/audit-logs/export"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?limit={max(1, int(limit))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.text


def _admin_alerts(api_url: str, headers: dict[str, str], use_versioned_api: bool, window_hours: int) -> dict:
    endpoint = "/api/v1/admin/alerts" if use_versioned_api else "/documents/admin/alerts"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?window_hours={max(1, int(window_hours))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_alert_action(api_url: str, headers: dict[str, str], use_versioned_api: bool, alert_id: str, action: str, actor: str, note: str, duration_minutes: int | None = None) -> dict:
    endpoint_root = "/api/v1/admin/alerts" if use_versioned_api else "/documents/admin/alerts"
    payload = {"actor": actor, "note": note}
    if duration_minutes is not None:
        payload["duration_minutes"] = int(duration_minutes)
    response = post(
        f"{api_url.rstrip('/')}{endpoint_root}/{alert_id}/{action}",
        headers=headers,
        json_body=payload,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_alert_states(api_url: str, headers: dict[str, str], use_versioned_api: bool, limit: int = 50) -> dict:
    endpoint = "/api/v1/admin/alert-states" if use_versioned_api else "/documents/admin/alert-states"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?limit={max(1, int(limit))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_reconcile_alerts(api_url: str, headers: dict[str, str], use_versioned_api: bool, window_hours: int) -> dict:
    endpoint = "/api/v1/admin/alerts/reconcile" if use_versioned_api else "/documents/admin/alerts/reconcile"
    response = post(
        f"{api_url.rstrip('/')}{endpoint}?window_hours={max(1, int(window_hours))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_alert_notification_plan(api_url: str, headers: dict[str, str], use_versioned_api: bool, window_hours: int) -> dict:
    endpoint = "/api/v1/admin/alerts/notification-plan" if use_versioned_api else "/documents/admin/alerts/notification-plan"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?window_hours={max(1, int(window_hours))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_alert_notifications(api_url: str, headers: dict[str, str], use_versioned_api: bool, limit: int = 50) -> dict:
    endpoint = "/api/v1/admin/alerts/notifications" if use_versioned_api else "/documents/admin/alerts/notifications"
    response = get(
        f"{api_url.rstrip('/')}{endpoint}?limit={max(1, int(limit))}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _admin_dispatch_alert_notifications(api_url: str, headers: dict[str, str], use_versioned_api: bool, actor: str, note: str, window_hours: int, channel: str = "ops_log") -> dict:
    endpoint = "/api/v1/admin/alerts/notifications/dispatch" if use_versioned_api else "/documents/admin/alerts/notifications/dispatch"
    response = post(
        f"{api_url.rstrip('/')}{endpoint}?window_hours={max(1, int(window_hours))}",
        headers=headers,
        json_body={"actor": actor, "channel": channel, "note": note},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _render_result_summary(result: dict) -> None:
    metadata = result.get("raw_document", {}).get("metadata", {})
    hir = result.get("hir", {})
    page_count = metadata.get("page_count", 0)
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("File", metadata.get("filename", "Unknown"))
    col_b.metric("Pages", page_count)
    col_c.metric("Registers", len(hir.get("register_entries", [])))


def _render_preflight_sidebar(report: dict, use_versioned_api: bool, auth_headers: dict[str, str]) -> None:
    backend = report.get("backend", {})
    samples = report.get("samples", [])
    auth_ready = (not use_versioned_api) or bool(auth_headers)
    endpoint_mode = "Protected /api/v1" if use_versioned_api else "Public /documents"

    with st.sidebar.expander("Preflight Diagnostics", expanded=True):
        st.write(f"Backend status: {backend.get('status', 'unknown')}")
        st.caption(str(backend.get("detail", "")))
        st.write(f"Endpoint mode: {endpoint_mode}")
        st.write(f"Auth ready: {'yes' if auth_ready else 'no'}")
        st.write(f"Backend latency ms: {backend.get('latency_ms', 0.0)}")
        for sample in samples:
            prefix = "OK" if sample.get("exists") else "Missing"
            st.write(f"{prefix}: {sample.get('label', 'sample')}")

        if use_versioned_api and not auth_headers:
            st.warning("Protected endpoint mode is enabled but no API key or bearer token is set.")


def _render_preflight_panel(report: dict, use_versioned_api: bool) -> None:
    backend = report.get("backend", {})
    status_cols = st.columns(3)
    status_cols[0].metric("Backend", str(backend.get("status", "unknown")))
    status_cols[1].metric("Sample Docs", int(report.get("available_samples", 0)))
    status_cols[2].metric("Endpoint Mode", "v1" if use_versioned_api else "public")

    if backend.get("status") == "offline":
        st.warning(
            "Backend is offline. Start the FastAPI server or update the Backend API URL before running compile actions."
        )


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="HS", layout="wide")
    _render_css()

    st.markdown(
        """
        <div class="hero">
            <h1 style="margin: 0;">Hardware Specification Intelligence Engine</h1>
            <p style="margin: 0.5rem 0 0; opacity: 0.85;">
                Upload a hardware spec and inspect the compiled HIR, structure tree, and extracted objects.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    api_url = st.sidebar.text_input("Backend API URL", value=os.environ.get("HSIE_API_URL", DEFAULT_API_URL))
    st.sidebar.caption("Point this to the FastAPI backend when it is running.")
    timeout_default = int(os.environ.get("HSIE_FRONTEND_REQUEST_TIMEOUT_SECONDS", "180"))
    request_timeout_seconds = st.sidebar.number_input(
        "Request Timeout (s)",
        min_value=5,
        max_value=600,
        value=max(5, timeout_default),
        step=5,
        help="Applied to compile and outputs requests.",
    )
    st.session_state["request_timeout_seconds"] = int(request_timeout_seconds)
    hybrid_enabled = st.sidebar.toggle(
        "Enable hybrid (LLM) enrichment",
        value=bool(st.session_state.get("hybrid_enabled", True)),
        help="Turn off for large documents to compile faster with deterministic-only output.",
    )
    st.session_state["hybrid_enabled"] = bool(hybrid_enabled)
    st.sidebar.caption(
        "Hybrid ON adds LLM stages (slower). Requires the backend to be launched in hybrid mode."
        if hybrid_enabled
        else "Hybrid OFF: deterministic-only, much faster for large files."
    )
    app_mode = st.sidebar.radio("Console", options=["Compiler", "Operations"], horizontal=True)
    st.sidebar.markdown("### Backend Access")
    use_versioned_api = st.sidebar.toggle("Use protected /api/v1 endpoints", value=False)
    st.sidebar.caption("This is backend API auth only. Copilot login in VS Code is separate.")
    api_key = ""
    bearer_token = ""
    if use_versioned_api:
        api_key = st.sidebar.text_input("API Key", value=os.environ.get("HSIE_API_KEY", ""), type="password")
        bearer_token = st.sidebar.text_input("Bearer Token", value=os.environ.get("HSIE_BEARER_TOKEN", ""), type="password")
    auth_headers = _auth_headers(api_key, bearer_token)
    st.sidebar.markdown("### Demo Samples")
    sample_label = st.sidebar.selectbox("Workspace PDF", options=list(SAMPLE_DOCUMENTS.keys()))
    sample_path = SAMPLE_DOCUMENTS[sample_label]
    st.sidebar.caption(f"{sample_path.name} from the workspace")

    st.info(
        "Copilot login is managed in VS Code account settings. "
        "API Key/Bearer fields here are only for secured backend endpoints.",
    )
    preflight_report = generate_preflight_report(api_url, SAMPLE_DOCUMENTS)
    _render_preflight_sidebar(preflight_report, use_versioned_api, auth_headers)

    if app_mode == "Operations":
        st.subheader("Operations Console")
        _render_preflight_panel(preflight_report, use_versioned_api)
        op_left, op_right = st.columns([1.1, 0.9], gap="large")

        with op_left:
            st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
            st.write("Submit async compile jobs and track job status.")
            submit_job_clicked = st.button("Submit Async Compile Job", use_container_width=True)
            job_id_input = st.text_input("Job ID", value=st.session_state.get("last_job_id", ""))
            check_job_clicked = st.button("Fetch Job Status", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

            if submit_job_clicked:
                try:
                    job_payload = _submit_compile_job(api_url, sample_path, auth_headers, use_versioned_api)
                    st.session_state["last_job_id"] = job_payload.get("job_id", "")
                    st.success(f"Submitted job: {job_payload.get('job_id', 'unknown')}")
                    st.json(job_payload, expanded=False)
                except RequestException as exc:
                    st.error(f"Job submit failed: {exc}")

            if check_job_clicked and job_id_input.strip():
                try:
                    job_status = _job_status(api_url, job_id_input.strip(), auth_headers, use_versioned_api)
                    st.json(job_status, expanded=False)
                except RequestException as exc:
                    st.error(f"Job status failed: {exc}")

        with op_right:
            st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
            st.write("Run and job history snapshots")
            refresh_hist = st.button("Refresh Histories", use_container_width=True)
            if refresh_hist or True:
                try:
                    runs_payload = _list_runs(api_url, auth_headers, use_versioned_api)
                    st.markdown("#### Runs")
                    st.json(runs_payload, expanded=False)
                except RequestException as exc:
                    st.warning(f"Run history unavailable: {exc}")

                try:
                    jobs_payload = _list_jobs(api_url, auth_headers, use_versioned_api)
                    st.markdown("#### Jobs")
                    st.json(jobs_payload, expanded=False)
                except RequestException as exc:
                    st.warning(f"Job history unavailable: {exc}")
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("### Admin Analytics")
        analytics_left, analytics_right = st.columns([1, 1], gap="large")

        with analytics_left:
            st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
            window_hours = st.number_input("Summary Window Hours", min_value=1, value=24, step=1)
            fetch_summary_clicked = st.button("Fetch Operations Summary", use_container_width=True)
            fetch_alerts_clicked = st.button("Fetch Active Alerts", use_container_width=True)
            fetch_alert_states_clicked = st.button("Fetch Alert State History", use_container_width=True)
            reconcile_alerts_clicked = st.button("Reconcile Alert States", use_container_width=True)
            fetch_notification_plan_clicked = st.button("Preview Notification Plan", use_container_width=True)
            fetch_notification_history_clicked = st.button("Fetch Notification History", use_container_width=True)
            if fetch_summary_clicked:
                try:
                    summary_payload = _admin_operations_summary(api_url, auth_headers, use_versioned_api, int(window_hours))
                    st.session_state["admin_summary"] = summary_payload
                except RequestException as exc:
                    st.error(f"Summary fetch failed: {exc}")
            if fetch_alerts_clicked:
                try:
                    alerts_payload = _admin_alerts(api_url, auth_headers, use_versioned_api, int(window_hours))
                    st.session_state["admin_alerts"] = alerts_payload
                except RequestException as exc:
                    st.error(f"Alerts fetch failed: {exc}")
            if fetch_alert_states_clicked:
                try:
                    st.session_state["admin_alert_states"] = _admin_alert_states(api_url, auth_headers, use_versioned_api)
                except RequestException as exc:
                    st.error(f"Alert state history fetch failed: {exc}")
            if reconcile_alerts_clicked:
                try:
                    st.session_state["admin_alert_reconcile"] = _admin_reconcile_alerts(api_url, auth_headers, use_versioned_api, int(window_hours))
                except RequestException as exc:
                    st.error(f"Alert reconcile failed: {exc}")
            if fetch_notification_plan_clicked:
                try:
                    st.session_state["admin_alert_notification_plan"] = _admin_alert_notification_plan(api_url, auth_headers, use_versioned_api, int(window_hours))
                except RequestException as exc:
                    st.error(f"Notification plan failed: {exc}")
            if fetch_notification_history_clicked:
                try:
                    st.session_state["admin_alert_notifications"] = _admin_alert_notifications(api_url, auth_headers, use_versioned_api)
                except RequestException as exc:
                    st.error(f"Notification history failed: {exc}")

            if st.session_state.get("admin_summary"):
                summary_payload = st.session_state["admin_summary"]
                metric_cols = st.columns(3)
                metric_cols[0].metric("Runs", int(summary_payload.get("run_total", 0)))
                metric_cols[1].metric("Jobs", int(summary_payload.get("job_total", 0)))
                metric_cols[2].metric("Audit Events", int(summary_payload.get("audit_total", 0)))
                st.json(summary_payload, expanded=False)
            if st.session_state.get("admin_alerts"):
                alerts_payload = st.session_state["admin_alerts"]
                st.markdown("#### Active Alerts")
                for alert in alerts_payload.get("alerts", []):
                    severity = str(alert.get("severity", "info")).lower()
                    message = str(alert.get("message", ""))
                    if severity == "high":
                        st.error(message)
                    elif severity == "medium":
                        st.warning(message)
                    else:
                        st.info(message)
                st.json(alerts_payload, expanded=False)
            if st.session_state.get("admin_alert_states"):
                st.markdown("#### Alert State History")
                st.json(st.session_state["admin_alert_states"], expanded=False)
            if st.session_state.get("admin_alert_reconcile"):
                st.markdown("#### Last Reconcile Result")
                st.json(st.session_state["admin_alert_reconcile"], expanded=False)
            if st.session_state.get("admin_alert_notification_plan"):
                st.markdown("#### Notification Plan")
                st.json(st.session_state["admin_alert_notification_plan"], expanded=False)
            if st.session_state.get("admin_alert_notifications"):
                st.markdown("#### Notification History")
                st.json(st.session_state["admin_alert_notifications"], expanded=False)
            st.markdown("</div>", unsafe_allow_html=True)

        with analytics_right:
            st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
            audit_limit = st.number_input("Audit Log Limit", min_value=1, max_value=500, value=25, step=5)
            audit_role = st.text_input("Audit Role Filter", value="")
            audit_path_prefix = st.text_input("Audit Path Prefix", value="/api/v1")
            fetch_audits_clicked = st.button("Fetch Audit Logs", use_container_width=True)
            export_audits_clicked = st.button("Prepare Audit CSV Export", use_container_width=True)
            if fetch_audits_clicked:
                try:
                    audit_payload = _admin_audit_logs(api_url, auth_headers, use_versioned_api, int(audit_limit), audit_path_prefix, audit_role)
                    st.session_state["admin_audits"] = audit_payload
                except RequestException as exc:
                    st.error(f"Audit fetch failed: {exc}")
            if export_audits_clicked:
                try:
                    audit_csv = _admin_audit_export(api_url, auth_headers, use_versioned_api, int(audit_limit))
                    st.session_state["admin_audit_csv"] = audit_csv
                except RequestException as exc:
                    st.error(f"Audit export failed: {exc}")

            if st.session_state.get("admin_audits"):
                st.json(st.session_state["admin_audits"], expanded=False)
            if st.session_state.get("admin_audit_csv"):
                st.download_button(
                    label="Download Audit CSV",
                    data=st.session_state["admin_audit_csv"],
                    file_name="audit_logs.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            st.divider()
            alert_id = st.text_input("Alert ID", value="failed_jobs_threshold")
            alert_actor = st.text_input("Alert Actor", value="admin-user")
            alert_note = st.text_input("Alert Note", value="")
            suppress_minutes = st.number_input("Suppress Minutes", min_value=1, value=60, step=5)
            acknowledge_clicked = st.button("Acknowledge Alert", use_container_width=True)
            suppress_clicked = st.button("Suppress Alert", use_container_width=True)
            clear_clicked = st.button("Clear Alert State", use_container_width=True)
            dispatch_notifications_clicked = st.button("Dispatch Alert Notifications", use_container_width=True)
            if acknowledge_clicked:
                try:
                    st.session_state["last_alert_action"] = _admin_alert_action(
                        api_url, auth_headers, use_versioned_api, alert_id.strip(), "acknowledge", alert_actor.strip(), alert_note
                    )
                except RequestException as exc:
                    st.error(f"Acknowledge failed: {exc}")
            if suppress_clicked:
                try:
                    st.session_state["last_alert_action"] = _admin_alert_action(
                        api_url, auth_headers, use_versioned_api, alert_id.strip(), "suppress", alert_actor.strip(), alert_note, int(suppress_minutes)
                    )
                except RequestException as exc:
                    st.error(f"Suppress failed: {exc}")
            if clear_clicked:
                try:
                    st.session_state["last_alert_action"] = _admin_alert_action(
                        api_url, auth_headers, use_versioned_api, alert_id.strip(), "clear", alert_actor.strip(), alert_note
                    )
                except RequestException as exc:
                    st.error(f"Clear state failed: {exc}")
            if dispatch_notifications_clicked:
                try:
                    st.session_state["last_alert_notification_dispatch"] = _admin_dispatch_alert_notifications(
                        api_url,
                        auth_headers,
                        use_versioned_api,
                        alert_actor.strip(),
                        alert_note,
                        int(window_hours),
                    )
                except RequestException as exc:
                    st.error(f"Notification dispatch failed: {exc}")
            if st.session_state.get("last_alert_action"):
                st.markdown("#### Last Alert Action")
                st.json(st.session_state["last_alert_action"], expanded=False)
            if st.session_state.get("last_alert_notification_dispatch"):
                st.markdown("#### Last Notification Dispatch")
                st.json(st.session_state["last_alert_notification_dispatch"], expanded=False)
            st.markdown("</div>", unsafe_allow_html=True)

        return

    col_left, col_right = st.columns([1.1, 0.9], gap="large")

    with col_left:
        st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
        st.subheader("Demo Flow")
        st.write("Compile one of the workspace PDFs directly, or upload your own file.")
        demo_clicked = st.button("Compile Selected Sample", use_container_width=True)
        st.divider()
        uploaded_file = st.file_uploader("Upload PDF, DOCX, or TXT", type=["pdf", "docx", "txt"])
        compile_clicked = st.button("Compile Uploaded File", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        if demo_clicked:
            if not sample_path.exists():
                st.error(f"Sample not found: {sample_path}")
            else:
                hybrid = bool(st.session_state.get("hybrid_enabled", True))
                _run_compile_with_progress(
                    compile_fn=lambda: _compile_path_with_backend(api_url, sample_path),
                    outputs_fn=lambda: _outputs_path_with_backend(api_url, sample_path, hybrid),
                    source_label=sample_label,
                    hybrid=hybrid,
                )

        if compile_clicked and uploaded_file is None:
            st.warning("Upload a document first.")

        if compile_clicked and uploaded_file is not None:
            hybrid = bool(st.session_state.get("hybrid_enabled", True))
            _run_compile_with_progress(
                compile_fn=lambda: _compile_with_backend(api_url, uploaded_file),
                outputs_fn=lambda: _outputs_with_backend(api_url, uploaded_file, hybrid),
                source_label=uploaded_file.name,
                hybrid=hybrid,
            )


    with col_right:
        st.markdown('<div class="subtle-card">', unsafe_allow_html=True)
        st.subheader("Pipeline Status")
        backend_status = str(preflight_report.get("backend", {}).get("status", "unknown"))
        st.metric("Backend", backend_status)
        st.caption(str(preflight_report.get("backend", {}).get("detail", "")))
        st.caption("The shell can operate in review mode once the backend returns JSON.")
        st.markdown("</div>", unsafe_allow_html=True)

    _render_preflight_panel(preflight_report, use_versioned_api)

    result = st.session_state.get("last_result")
    if result:
        st.caption(f"Last compiled source: {st.session_state.get('last_source', 'unknown')}")
        _render_result_summary(result)
        left, right = st.columns([1, 1], gap="large")
        with left:
            st.subheader("Markdown Preview")
            st.code(_to_markdown_excerpt(result), language="markdown")
            st.subheader("HIR JSON")
            st.json(result.get("hir", {}), expanded=False)
        with right:
            st.subheader("Structure Tree")
            st.json(result.get("structure", {}), expanded=False)
            st.subheader("Semantic Objects")
            st.json(result.get("semantic_objects", [])[:20], expanded=False)

        st.subheader("Traceability View")
        semantic_objects = result.get("semantic_objects", [])
        hir_payload = result.get("hir", {})
        relationships = hir_payload.get("relationships", []) if isinstance(hir_payload, dict) else []
        rel_by_object: dict[str, int] = {}
        for rel in relationships:
            for object_id in rel.get("source_object_ids", []) or []:
                rel_by_object[object_id] = rel_by_object.get(object_id, 0) + 1

        trace_rows: list[dict[str, object]] = []
        for item in semantic_objects[:60]:
            section_path = item.get("section_path", [])
            trace_rows.append(
                {
                    "object_id": item.get("id", ""),
                    "kind": item.get("kind", ""),
                    "page": item.get("page", 0),
                    "section": " > ".join(str(part) for part in section_path) if isinstance(section_path, list) else "",
                    "content_preview": str(item.get("content", ""))[:90],
                    "linked_relationships": rel_by_object.get(str(item.get("id", "")), 0),
                }
            )
        st.dataframe(trace_rows, use_container_width=True, hide_index=True)

        outputs = st.session_state.get("last_outputs")
        if outputs:
            st.subheader("Generated Artifacts")
            hybrid_observability = outputs.get("hybrid_observability", {})
            stage_statuses = hybrid_observability.get("stage_statuses", {})
            if stage_statuses:
                st.markdown("### Hybrid Status")
                status_cols = st.columns(3)
                status_items = [
                    ("Discovery", stage_statuses.get("discovery", "unknown")),
                    ("Worker", stage_statuses.get("worker", "unknown")),
                    ("Relationship", stage_statuses.get("relationship", "unknown")),
                    ("Validator", stage_statuses.get("validator", "unknown")),
                    ("Refine Markdown", stage_statuses.get("refinement_markdown", "unknown")),
                    ("Refine Mermaid", stage_statuses.get("refinement_mermaid", "unknown")),
                ]
                for idx, item in enumerate(status_items):
                    label, value = item
                    status_cols[idx % 3].metric(label, value)
                st.caption(
                    "LLM calls: "
                    + str(hybrid_observability.get("call_count", 0))
                    + " | fallback: "
                    + str(hybrid_observability.get("fallback_count", 0))
                    + " | avg latency ms: "
                    + str(hybrid_observability.get("avg_latency_ms", 0.0))
                )
                stage_errors = hybrid_observability.get("stage_errors", {})
                if isinstance(stage_errors, dict) and stage_errors:
                    st.warning("Hybrid fallback diagnostics")
                    for label, key in [
                        ("Discovery", "discovery_agent"),
                        ("Worker", "worker_agent"),
                        ("Relationship", "relationship_resolver"),
                        ("Validator", "validator_agent"),
                        ("Refine Markdown", "output_markdown"),
                        ("Refine Mermaid", "output_mermaid"),
                    ]:
                        error_text = str(stage_errors.get(key, "") or "")
                        if error_text:
                            st.caption(f"{label}: {error_text}")

                recent_errors = hybrid_observability.get("recent_errors", [])
                if isinstance(recent_errors, list) and recent_errors:
                    st.markdown("#### Recent Hybrid Errors")
                    st.json(recent_errors, expanded=False)

            validation_report = outputs.get("validation_report", {})
            if validation_report:
                status = validation_report.get("status", "unknown")
                if status == "pass":
                    st.success("Artifact validation: pass")
                elif status == "fail":
                    st.error("Artifact validation: fail")
                else:
                    st.info(f"Artifact validation: {status}")
                st.json(validation_report, expanded=False)
            tab_json, tab_markdown, tab_arch, tab_dep, tab_flow, tab_kg_mmd, tab_kg_json, tab_discovery, tab_worker, tab_relationship, tab_quality, tab_validator, tab_rerun, tab_exec, tab_refinement = st.tabs(
                [
                    "JSON",
                    "Markdown",
                    "Architecture",
                    "Dependency",
                    "Data Flow",
                    "Knowledge Graph (Mermaid)",
                    "Knowledge Graph (JSON)",
                    "Discovery",
                    "Worker Summary",
                    "Relationship Resolution",
                    "Quality Validation",
                    "Validator Review",
                    "Re-run Plan",
                    "Re-run Execution",
                    "Output Refinement",
                ]
            )

            with tab_json:
                json_payload = outputs.get("json", {})
                st.json(json_payload, expanded=False)
                st.download_button(
                    label="Download JSON",
                    data=json.dumps(json_payload, indent=2),
                    file_name="hsie_output.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_markdown:
                markdown_text = outputs.get("markdown", "")
                st.code(markdown_text, language="markdown")
                st.download_button(
                    label="Download Markdown",
                    data=markdown_text,
                    file_name="hsie_output.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            mermaid = outputs.get("mermaid", {})
            with tab_arch:
                architecture = mermaid.get("architecture", "")
                st.code(architecture, language="mermaid")
                st.download_button(
                    label="Download Architecture Mermaid",
                    data=architecture,
                    file_name="architecture.mmd",
                    mime="text/plain",
                    use_container_width=True,
                )

            with tab_dep:
                dependency = mermaid.get("dependency", "")
                st.code(dependency, language="mermaid")
                st.download_button(
                    label="Download Dependency Mermaid",
                    data=dependency,
                    file_name="dependency.mmd",
                    mime="text/plain",
                    use_container_width=True,
                )

            with tab_flow:
                data_flow = mermaid.get("data_flow", "")
                st.code(data_flow, language="mermaid")
                st.download_button(
                    label="Download Data Flow Mermaid",
                    data=data_flow,
                    file_name="data_flow.mmd",
                    mime="text/plain",
                    use_container_width=True,
                )

            with tab_kg_mmd:
                knowledge_graph_mermaid = mermaid.get("knowledge_graph", "")
                st.code(knowledge_graph_mermaid, language="mermaid")
                st.download_button(
                    label="Download Knowledge Graph Mermaid",
                    data=knowledge_graph_mermaid,
                    file_name="knowledge_graph.mmd",
                    mime="text/plain",
                    use_container_width=True,
                )

            with tab_kg_json:
                knowledge_graph_json = outputs.get("knowledge_graph", {})
                st.json(knowledge_graph_json, expanded=False)
                st.download_button(
                    label="Download Knowledge Graph JSON",
                    data=json.dumps(knowledge_graph_json, indent=2),
                    file_name="knowledge_graph.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_discovery:
                discovery_payload = outputs.get("discovery", {})
                st.json(discovery_payload, expanded=False)
                st.download_button(
                    label="Download Discovery JSON",
                    data=json.dumps(discovery_payload, indent=2),
                    file_name="discovery.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_worker:
                worker_payload = outputs.get("worker_summary", {})
                st.json(worker_payload, expanded=False)
                st.download_button(
                    label="Download Worker Summary JSON",
                    data=json.dumps(worker_payload, indent=2),
                    file_name="worker_summary.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_relationship:
                relationship_payload = outputs.get("relationship_resolution", {})
                st.json(relationship_payload, expanded=False)
                st.download_button(
                    label="Download Relationship Resolution JSON",
                    data=json.dumps(relationship_payload, indent=2),
                    file_name="relationship_resolution.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_quality:
                quality_payload = outputs.get("quality_validation", {})
                st.json(quality_payload, expanded=False)
                st.download_button(
                    label="Download Quality Validation JSON",
                    data=json.dumps(quality_payload, indent=2),
                    file_name="quality_validation.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_validator:
                validator_payload = outputs.get("validator_review", {})
                st.json(validator_payload, expanded=False)
                st.download_button(
                    label="Download Validator Review JSON",
                    data=json.dumps(validator_payload, indent=2),
                    file_name="validator_review.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_rerun:
                rerun_payload = outputs.get("rerun_plan", {})
                st.json(rerun_payload, expanded=False)
                st.download_button(
                    label="Download Re-run Plan JSON",
                    data=json.dumps(rerun_payload, indent=2),
                    file_name="rerun_plan.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_exec:
                rerun_execution_payload = outputs.get("rerun_execution_preview", {})
                st.json(rerun_execution_payload, expanded=False)
                st.download_button(
                    label="Download Re-run Execution JSON",
                    data=json.dumps(rerun_execution_payload, indent=2),
                    file_name="rerun_execution_preview.json",
                    mime="application/json",
                    use_container_width=True,
                )

            with tab_refinement:
                refinement_payload = outputs.get("output_refinement", {})
                st.json(refinement_payload, expanded=False)
                st.download_button(
                    label="Download Output Refinement JSON",
                    data=json.dumps(refinement_payload, indent=2),
                    file_name="output_refinement.json",
                    mime="application/json",
                    use_container_width=True,
                )
    else:
        st.info("Upload and compile a document to inspect extracted structure and HIR outputs.")


if __name__ == "__main__":
    main()
