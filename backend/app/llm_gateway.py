from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import os
import subprocess
import sys
from time import perf_counter
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError

from app.config import PipelineConfig
from app.prompt_registry import prompt_fingerprint


def _build_subprocess_env() -> dict[str, str]:
    """Return an environment that guarantees Windows system executables (in
    particular ``powershell.exe``, which ``copilot.bat`` invokes internally)
    are on ``PATH``. Some launchers hand child processes a sanitized PATH that
    drops ``System32``; we always re-add the canonical directories here so the
    Copilot CLI shim never fails with ``'powershell' is not recognized``.
    """

    env = os.environ.copy()
    if sys.platform != "win32":
        return env

    system_root = env.get("SystemRoot") or env.get("SYSTEMROOT") or r"C:\Windows"
    required_dirs = [
        os.path.join(system_root, "System32"),
        os.path.join(system_root, "System32", "WindowsPowerShell", "v1.0"),
        os.path.join(system_root, "System32", "Wbem"),
        system_root,
    ]

    path_value = env.get("PATH", "")
    existing = [p for p in path_value.split(os.pathsep) if p]
    existing_lower = {p.lower() for p in existing}
    additions = [d for d in required_dirs if d and d.lower() not in existing_lower]
    if additions:
        env["PATH"] = os.pathsep.join(additions + existing)

    if "PATHEXT" not in env:
        env["PATHEXT"] = ".COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC"

    return env


# Request-scoped override that lets callers force deterministic mode for a single
# compile (e.g., a UI toggle) without changing the process-wide configuration.
_force_deterministic_var: ContextVar[bool] = ContextVar("hsie_force_deterministic", default=False)


def set_force_deterministic(value: bool):
    """Set the request-scoped deterministic override; returns a reset token."""
    return _force_deterministic_var.set(bool(value))


def reset_force_deterministic(token) -> None:
    """Restore the previous deterministic override state."""
    _force_deterministic_var.reset(token)


WINDOWS_SAFE_PROMPT_LIMIT = 4000

# Errors that indicate the provider is unavailable for the rest of the run,
# so remaining stages should fail fast instead of repeating slow CLI calls.
_HARD_DOWN_ERRORS = frozenset(
    {
        "copilot_cli_not_authenticated",
        "copilot_cli_auth_validation_failed",
        "copilot_cli_network_fetch_failed",
        "copilot_cli_unavailable",
        "copilot_cli_install_prompt",
        "copilot_cli_empty_output",
    }
)
# Timeouts trip the breaker only before any success is observed in the run:
# once the provider is confirmed up, a single slow stage must not disable others.
_SOFT_DOWN_ERRORS = frozenset({"copilot_cli_timeout"})


class _ProviderCircuitBreaker:
    """Process-level breaker shared across per-stage gateway instances."""

    def __init__(self, cooldown_seconds: float = 60.0) -> None:
        self._cooldown_seconds = cooldown_seconds
        self._tripped_at: float | None = None
        self._reason: str | None = None
        self._confirmed_up: bool = False

    def is_open(self) -> bool:
        if self._tripped_at is None:
            return False
        if (perf_counter() - self._tripped_at) >= self._cooldown_seconds:
            self._tripped_at = None
            self._reason = None
            return False
        return True

    @property
    def reason(self) -> str | None:
        return self._reason

    @property
    def confirmed_up(self) -> bool:
        return self._confirmed_up

    def record_success(self) -> None:
        self._confirmed_up = True

    def should_trip(self, error: str) -> bool:
        if error in _HARD_DOWN_ERRORS:
            return True
        if error in _SOFT_DOWN_ERRORS and not self._confirmed_up:
            return True
        return False

    def trip(self, reason: str) -> None:
        self._tripped_at = perf_counter()
        self._reason = reason

    def reset(self) -> None:
        self._tripped_at = None
        self._reason = None
        self._confirmed_up = False


_PROVIDER_BREAKER = _ProviderCircuitBreaker()


class LLMRequest(BaseModel):
    stage_name: str
    prompt: str
    prompt_version: str = "v1"
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMProviderResponse(BaseModel):
    result: dict[str, Any]
    raw_text: str


class LLMResponsePayload(BaseModel):
    status: str
    stage_name: str
    prompt_version: str
    provider: str
    model: str
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class LLMCallRecord(BaseModel):
    request_id: str
    stage_name: str
    prompt_version: str
    provider: str
    model: str
    runtime_mode: str
    latency_ms: float
    token_estimate: int
    status: str
    attempts: int
    timeout_seconds: int
    command: str
    prompt_fingerprint: str
    prompt_characters: int
    error: str | None
    created_at: str


class LLMResponse(BaseModel):
    content: LLMResponsePayload
    record: LLMCallRecord


class LLMGateway:
    def __init__(self, config: PipelineConfig) -> None:
        self.config = config

    def generate(self, request: LLMRequest) -> LLMResponse:
        start = perf_counter()
        request_id = str(uuid4())
        token_estimate = max(1, len(request.prompt.split()) + len(request.stage_name.split()))

        try:
            validated_request = LLMRequest.model_validate(request)
        except ValidationError as exc:
            return self._build_response(
                request_id=request_id,
                request=request,
                token_estimate=token_estimate,
                start=start,
                status="error",
                attempts=0,
                error=f"invalid_request: {exc}",
                result={},
            )

        if not validated_request.prompt.strip() or not validated_request.stage_name.strip():
            return self._build_response(
                request_id=request_id,
                request=validated_request,
                token_estimate=token_estimate,
                start=start,
                status="error",
                attempts=0,
                error="invalid_request: stage_name and prompt must be non-empty",
                result={},
            )

        if self._should_stub():
            return self._build_response(
                request_id=request_id,
                request=validated_request,
                token_estimate=token_estimate,
                start=start,
                status="stubbed",
                attempts=0,
                error=None,
                result={
                    "message": "LLM gateway is wired and ready for staged integration.",
                    "metadata_echo": validated_request.metadata,
                },
            )

        if _PROVIDER_BREAKER.is_open():
            return self._build_response(
                request_id=request_id,
                request=validated_request,
                token_estimate=token_estimate,
                start=start,
                status="fallback",
                attempts=0,
                error=f"provider_circuit_open: {_PROVIDER_BREAKER.reason}",
                result={
                    "message": "Provider is temporarily unavailable, deterministic fallback used.",
                    "metadata_echo": validated_request.metadata,
                },
            )

        attempts = max(1, self.config.llm_max_retries + 1)
        last_error: str | None = None
        for attempt in range(1, attempts + 1):
            try:
                provider_response = self._call_copilot_cli(validated_request)
                _PROVIDER_BREAKER.record_success()
                return self._build_response(
                    request_id=request_id,
                    request=validated_request,
                    token_estimate=token_estimate,
                    start=start,
                    status="success",
                    attempts=attempt,
                    error=None,
                    result=provider_response.result,
                )
            except Exception as exc:  # noqa: BLE001 - explicit fallback is required here.
                last_error = str(exc)
                if _PROVIDER_BREAKER.should_trip(last_error):
                    _PROVIDER_BREAKER.trip(last_error)
                    break

        return self._build_response(
            request_id=request_id,
            request=validated_request,
            token_estimate=token_estimate,
            start=start,
            status="fallback",
            attempts=attempts,
            error=last_error or "provider_failure",
            result={
                "message": "Provider call failed, deterministic fallback should be used.",
                "metadata_echo": validated_request.metadata,
            },
        )

    def _call_copilot_cli(self, request: LLMRequest) -> LLMProviderResponse:
        if self.config.llm_provider != "copilot_cli":
            raise RuntimeError(f"Unsupported LLM provider: {self.config.llm_provider}")

        prompt_text = self._prepare_prompt_for_cli(request.prompt)
        command = [
            self.config.llm_copilot_cli_command,
            "--model",
            self.config.llm_model,
            "-s",
            "--disable-builtin-mcps",
            "--no-color",
            "--no-custom-instructions",
            "-p",
            prompt_text,
            "--allow-all-tools",
        ]
        try:
            completed = self._run_cli_command(command)
        except subprocess.TimeoutExpired:
            raise RuntimeError("copilot_cli_timeout") from None
        raw_text = (completed.stdout or "").strip()
        stderr_text = (completed.stderr or "").strip()
        combined_text = "\n".join(part for part in [raw_text, stderr_text] if part).strip()
        if "No authentication information found" in combined_text:
            raise RuntimeError("copilot_cli_not_authenticated")
        if "Authentication token found but could not be validated" in combined_text:
            raise RuntimeError("copilot_cli_auth_validation_failed")
        if "Failed to fetch OAuth user login" in combined_text:
            raise RuntimeError("copilot_cli_network_fetch_failed")
        if "Cannot find GitHub Copilot CLI" in combined_text:
            raise RuntimeError("copilot_cli_unavailable")
        if "Install GitHub Copilot CLI?" in combined_text:
            raise RuntimeError("copilot_cli_install_prompt")
        if completed.returncode != 0:
            raise RuntimeError(f"copilot_cli_exit_{completed.returncode}: {stderr_text}")

        output_text = raw_text or stderr_text
        if not output_text:
            raise RuntimeError("copilot_cli_empty_output")

        parsed_json = self._extract_result_payload(output_text)
        if not isinstance(parsed_json, dict):
            raise RuntimeError("copilot_cli_invalid_json_object")
        result = parsed_json.get("result") if "result" in parsed_json else parsed_json
        if not isinstance(result, dict):
            raise RuntimeError("copilot_cli_invalid_result_payload")

        return LLMProviderResponse(result=result, raw_text=raw_text)

    def _run_cli_command(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        timeout = self.config.llm_timeout_seconds
        popen_kwargs: dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "env": _build_subprocess_env(),
        }
        if os.name == "nt":
            # Start a new process group so the whole CLI/node tree can be killed on timeout.
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

        process = subprocess.Popen(command, **popen_kwargs)  # noqa: S603 - command is user-configured by design.
        try:
            stdout, stderr = process.communicate(input="n\n", timeout=timeout)
        except subprocess.TimeoutExpired:
            self._terminate_process_tree(process)
            # Drain pipes without blocking indefinitely after the tree is killed.
            try:
                stdout, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                stdout, stderr = "", ""
            raise subprocess.TimeoutExpired(command, timeout, output=stdout, stderr=stderr) from None

        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)

    @staticmethod
    def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
        if process.poll() is not None:
            return
        if os.name == "nt":
            try:
                subprocess.run(  # noqa: S603, S607 - fixed taskkill invocation for tree cleanup.
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
            except Exception:  # noqa: BLE001 - best-effort cleanup.
                process.kill()
        else:
            process.kill()

    @staticmethod
    def _extract_result_payload(raw_text: str) -> Any:
        # Primary path: silent CLI mode returns the model answer as plain text/JSON.
        try:
            return LLMGateway._loads_lenient(raw_text)
        except RuntimeError:
            pass
        # Fallback path: JSONL streaming events; use the assistant.message content.
        assistant_content: str | None = None
        for line in raw_text.splitlines():
            candidate = line.strip()
            if not candidate:
                continue
            try:
                event = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict) and event.get("type") == "assistant.message":
                content = (event.get("data") or {}).get("content")
                if isinstance(content, str) and content.strip():
                    assistant_content = content.strip()
        if assistant_content is not None:
            return LLMGateway._loads_lenient(assistant_content)
        raise RuntimeError("copilot_cli_unparseable_json")

    @staticmethod
    def _loads_lenient(raw_text: str) -> Any:
        text = raw_text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        raise RuntimeError("copilot_cli_unparseable_json")

    @staticmethod
    def _prepare_prompt_for_cli(prompt: str) -> str:
        if len(prompt) <= WINDOWS_SAFE_PROMPT_LIMIT:
            return prompt
        suffix = "\n\n[Prompt truncated to avoid Windows command length limits.]"
        return prompt[: WINDOWS_SAFE_PROMPT_LIMIT - len(suffix)] + suffix

    def _should_stub(self) -> bool:
        if _force_deterministic_var.get():
            return True
        if self.config.llm_force_deterministic:
            return True
        if self.config.llm_stub_mode:
            return True
        if not self.config.llm_provider_enabled:
            return True
        if self.config.runtime_mode.strip().lower() != "hybrid":
            return True
        return False

    def _build_response(
        self,
        request_id: str,
        request: LLMRequest,
        token_estimate: int,
        start: float,
        status: str,
        attempts: int,
        error: str | None,
        result: dict[str, Any],
    ) -> LLMResponse:
        content = LLMResponsePayload(
            status=status,
            stage_name=request.stage_name,
            prompt_version=request.prompt_version,
            provider=self.config.llm_provider,
            model=self.config.llm_model,
            result=result,
            error=error,
        )
        record = LLMCallRecord(
            request_id=request_id,
            stage_name=request.stage_name,
            prompt_version=request.prompt_version,
            provider=self.config.llm_provider,
            model=self.config.llm_model,
            runtime_mode=self.config.runtime_mode,
            latency_ms=round((perf_counter() - start) * 1000, 3),
            token_estimate=token_estimate,
            status=status,
            attempts=attempts,
            timeout_seconds=self.config.llm_timeout_seconds,
            command=self.config.llm_copilot_cli_command,
            prompt_fingerprint=prompt_fingerprint(
                request.stage_name,
                request.prompt_version,
                self.config.llm_model,
                request.prompt,
            ),
            prompt_characters=len(request.prompt),
            error=error,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        return LLMResponse(content=content, record=record)
