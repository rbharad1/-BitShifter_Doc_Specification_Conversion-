from __future__ import annotations

from datetime import datetime, timezone
import json
import subprocess
from time import perf_counter
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError

from app.config import PipelineConfig
from app.prompt_registry import prompt_fingerprint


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

        attempts = max(1, self.config.llm_max_retries + 1)
        last_error: str | None = None
        for attempt in range(1, attempts + 1):
            try:
                provider_response = self._call_copilot_cli(validated_request)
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

        command = [
            self.config.llm_copilot_cli_command,
            "--model",
            self.config.llm_model,
            "-p",
            request.prompt,
            "--allow-all-tools",
            "-s",
        ]
        completed = subprocess.run(  # noqa: S603 - command is user-configured by design.
            command,
            capture_output=True,
            text=True,
            input="n\n",
            timeout=self.config.llm_timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            stderr = (completed.stderr or "").strip()
            raise RuntimeError(f"copilot_cli_exit_{completed.returncode}: {stderr}")

        raw_text = (completed.stdout or "").strip()
        stderr_text = (completed.stderr or "").strip()
        combined_text = "\n".join(part for part in [raw_text, stderr_text] if part).strip()
        if "No authentication information found" in combined_text:
            raise RuntimeError("copilot_cli_not_authenticated")
        if "Cannot find GitHub Copilot CLI" in combined_text:
            raise RuntimeError("copilot_cli_unavailable")
        if "Install GitHub Copilot CLI?" in combined_text:
            raise RuntimeError("copilot_cli_install_prompt")
        if not raw_text:
            raise RuntimeError("copilot_cli_empty_output")

        parsed_json = self._parse_json_output(raw_text)
        if not isinstance(parsed_json, dict):
            raise RuntimeError("copilot_cli_invalid_json_object")
        result = parsed_json.get("result") if "result" in parsed_json else parsed_json
        if not isinstance(result, dict):
            raise RuntimeError("copilot_cli_invalid_result_payload")

        return LLMProviderResponse(result=result, raw_text=raw_text)

    @staticmethod
    def _parse_json_output(raw_text: str) -> Any:
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError:
            lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
            for line in reversed(lines):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
            raise RuntimeError("copilot_cli_unparseable_json")

    def _should_stub(self) -> bool:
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
