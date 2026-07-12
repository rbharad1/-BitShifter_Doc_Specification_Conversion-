# HSIE Frontend

Minimal Streamlit shell for uploading hardware specification documents and reviewing the compiled output.

The app now includes two modes:

- `Compiler`: compile and inspect artifacts
- `Operations`: async jobs and run/job history console

## Authentication Note

- Copilot login is handled in VS Code account settings.
- API Key and Bearer Token fields in the Streamlit app are only for secured backend endpoints.
- If you are running local demo flows without protected `/api/v1` routes, keep backend auth fields empty.

## Run

Set `HSIE_API_URL` if your FastAPI backend is not on `http://localhost:8000`, then start Streamlit from the repository root virtual environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend\app.py
```

Recommended Phase 12 launcher with preflight diagnostics and automatic free-port fallback:

```powershell
.\.venv\Scripts\python.exe frontend\run_frontend.py --api-url http://localhost:8000
```

If you want one command to launch both backend and frontend from Git Bash or WSL, run from the repository root:

```bash
./run_full_stack.sh
```

From PowerShell, run the Windows-native launcher from the repository root:

```powershell
.\run_full_stack.ps1
```

To launch backend and frontend together with hybrid stages enabled:

```powershell
.\run_full_stack.ps1 -Hybrid
```

If hybrid mode runs in a proxy-restricted environment, pass the proxy to the launcher so backend Copilot calls inherit it:

```powershell
.\run_full_stack.ps1 -Hybrid -ProxyUrl http://proxy-dmz.intel.com:912
```

You can quickly validate Copilot CLI network/auth readiness from the same shell:

```powershell
copilot.bat --model auto --output-format json -p "Return JSON object only: {\"ok\": true}" --allow-all-tools
```

Or from Git Bash / WSL:

```bash
./run_full_stack.sh --hybrid
```

The launcher will:

- probe backend health before launch
- verify workspace sample files exist
- choose the requested port when available
- automatically move to the next free port when the default Streamlit port is busy

## Phase 12 Diagnostics

- The Streamlit sidebar now includes a `Preflight Diagnostics` panel.
- The main UI shows backend status, available sample count, and current endpoint mode.
- Protected `/api/v1` mode warns when auth headers are missing.

## Phase 13 Admin Analytics

- The Operations console now includes an `Admin Analytics` section.
- Operators can fetch aggregated run/job/audit counts over a configurable time window.
- Audit logs can be filtered in the UI and exported as CSV from the backend admin endpoint.

## Phase 14 Alerts

- The Operations console can now fetch active operational alerts.
- Alerts surface failed-job spikes, audit error spikes, and stale queued/running jobs.
- Severity is shown directly in the UI for rapid operator review.

## Phase 15 Alert Actions

- Operators can acknowledge, suppress, and clear alert state from the Operations console.
- Alert state history can be queried from the UI and persists in backend metadata storage.

## Phase 16 Reconciliation

- The Operations console can trigger alert-state reconciliation.
- Reconcile results show how many states were normalized or removed.

## Phase 17 Notifications

- The Operations console can preview the alert notification plan before dispatch.
- Notification dispatches are persisted as simulated delivery records for operator auditability.
- Notification history can be queried directly from the UI for escalation review.

## Container

Build and run via repository `docker-compose.yml` or directly using `frontend/Dockerfile`.

