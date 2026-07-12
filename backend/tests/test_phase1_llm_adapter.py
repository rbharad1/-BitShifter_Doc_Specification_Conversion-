import subprocess

import pytest

from app.config import PipelineConfig
from app.llm_gateway import (
    _PROVIDER_BREAKER,
    LLMGateway,
    LLMRequest,
    reset_force_deterministic,
    set_force_deterministic,
)


@pytest.fixture(autouse=True)
def _reset_provider_breaker():
    _PROVIDER_BREAKER.reset()
    yield
    _PROVIDER_BREAKER.reset()


def _hybrid_config() -> PipelineConfig:
    return PipelineConfig(
        runtime_mode="hybrid",
        llm_provider="copilot_cli",
        llm_provider_enabled=True,
        llm_model="gpt-5",
        llm_timeout_seconds=5,
        llm_max_retries=1,
        llm_stub_mode=False,
        llm_copilot_cli_command="copilot",
    )


def test_phase1_llm_adapter_success(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout='{"result": {"summary": "ok"}}',
            stderr="",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="summarize", prompt_version="v1"))

    assert response.content.status == "success"
    assert response.content.result["summary"] == "ok"
    assert response.record.status == "success"
    assert response.record.attempts == 1


def test_phase1_llm_adapter_malformed_output_fallback(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout='not-json',
            stderr="",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "fallback"
    assert response.content.error is not None
    assert response.record.status == "fallback"
    assert response.record.attempts == 2


def test_phase1_llm_adapter_install_prompt_fallback(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout="Cannot find GitHub Copilot CLI\nInstall GitHub Copilot CLI? (y/N):",
            stderr="",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "fallback"
    assert response.content.error == "copilot_cli_unavailable"
    assert response.record.status == "fallback"


def test_phase1_llm_adapter_accepts_json_from_stderr(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout="",
            stderr='{"result": {"summary": "ok-from-stderr"}}',
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "success"
    assert response.content.result["summary"] == "ok-from-stderr"


def test_phase1_llm_adapter_truncates_overlong_prompt(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_cli(self, command):
        captured["prompt"] = command[command.index("-p") + 1]
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout='{"result": {"summary": "ok"}}',
            stderr="",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    long_prompt = "x" * 13050
    response = gateway.generate(LLMRequest(stage_name="output_markdown", prompt=long_prompt, prompt_version="v1"))

    assert response.content.status == "success"
    assert isinstance(captured["prompt"], str)
    assert len(captured["prompt"]) <= 4000
    assert "Prompt truncated to avoid Windows command length limits." in captured["prompt"]


def test_phase1_llm_adapter_maps_auth_validation_failure(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=1,
            stdout="",
            stderr="Error: Authentication token found but could not be validated.",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="summarize", prompt_version="v1"))

    assert response.content.status == "fallback"
    assert response.content.error == "copilot_cli_auth_validation_failed"


def test_phase1_llm_adapter_circuit_breaker_short_circuits(monkeypatch) -> None:
    call_count = {"value": 0}

    def fake_cli(self, command):
        call_count["value"] += 1
        return subprocess.CompletedProcess(
            args=command,
            returncode=1,
            stdout="",
            stderr="Error: Authentication token found but could not be validated.",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    first = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="summarize", prompt_version="v1"))
    second = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert first.content.status == "fallback"
    assert first.content.error == "copilot_cli_auth_validation_failed"
    assert second.content.status == "fallback"
    assert second.content.error is not None
    assert second.content.error.startswith("provider_circuit_open")
    assert second.record.attempts == 0
    # The CLI must only run for the first stage, not the short-circuited one.
    assert call_count["value"] == 1


def test_phase1_llm_adapter_timeout_trips_breaker(monkeypatch) -> None:
    call_count = {"value": 0}

    def fake_cli(self, command):
        call_count["value"] += 1
        raise subprocess.TimeoutExpired(command, self.config.llm_timeout_seconds)

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    first = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="summarize", prompt_version="v1"))
    second = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert first.content.status == "fallback"
    assert first.content.error == "copilot_cli_timeout"
    assert second.content.status == "fallback"
    assert second.content.error is not None
    assert second.content.error.startswith("provider_circuit_open")
    # A single timeout should short-circuit remaining stages in the run.
    assert call_count["value"] == 1


def test_phase1_llm_adapter_parses_silent_text_output(monkeypatch) -> None:
    def fake_cli(self, command):
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout='```json\n{"document_type": "datasheet", "important_modules": []}\n```',
            stderr="",
        )

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="classify", prompt_version="v1"))

    assert response.content.status == "success"
    assert response.content.result["document_type"] == "datasheet"


def test_phase1_llm_adapter_parses_jsonl_assistant_message(monkeypatch) -> None:
    jsonl = "\n".join(
        [
            '{"type":"session.mcp_servers_loaded","data":{}}',
            '{"type":"assistant.message","data":{"content":"{\\"ok\\": true}"}}',
            '{"type":"result","exitCode":0,"usage":{}}',
        ]
    )

    def fake_cli(self, command):
        return subprocess.CompletedProcess(args=command, returncode=0, stdout=jsonl, stderr="")

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "success"
    assert response.content.result["ok"] is True


def test_phase1_llm_adapter_timeout_after_success_does_not_trip(monkeypatch) -> None:
    config = PipelineConfig(
        runtime_mode="hybrid",
        llm_provider="copilot_cli",
        llm_provider_enabled=True,
        llm_model="gpt-5",
        llm_timeout_seconds=5,
        llm_max_retries=0,
        llm_stub_mode=False,
        llm_copilot_cli_command="copilot",
    )
    outcomes = [
        subprocess.CompletedProcess(args=[], returncode=0, stdout='{"ok": true}', stderr=""),
        "timeout",
        subprocess.CompletedProcess(args=[], returncode=0, stdout='{"ok": true}', stderr=""),
    ]
    call_count = {"value": 0}

    def fake_cli(self, command):
        index = call_count["value"]
        call_count["value"] += 1
        result = outcomes[index]
        if result == "timeout":
            raise subprocess.TimeoutExpired(command, self.config.llm_timeout_seconds)
        return result

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(config)
    first = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="a", prompt_version="v1"))
    second = gateway.generate(LLMRequest(stage_name="output_markdown", prompt="b", prompt_version="v1"))
    third = gateway.generate(LLMRequest(stage_name="output_mermaid", prompt="c", prompt_version="v1"))

    assert first.content.status == "success"
    assert second.content.status == "fallback"
    assert second.content.error == "copilot_cli_timeout"
    # After a prior success, a timeout must not open the breaker, so the third stage still runs.
    assert third.content.status == "success"
    assert call_count["value"] == 3


def test_force_deterministic_override_skips_provider(monkeypatch) -> None:
    def fake_cli(self, command):  # pragma: no cover - must not be called
        raise AssertionError("provider must not be called when force_deterministic is set")

    monkeypatch.setattr(LLMGateway, "_run_cli_command", fake_cli)

    gateway = LLMGateway(_hybrid_config())
    token = set_force_deterministic(True)
    try:
        response = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="classify", prompt_version="v1"))
    finally:
        reset_force_deterministic(token)

    assert response.content.status == "stubbed"




