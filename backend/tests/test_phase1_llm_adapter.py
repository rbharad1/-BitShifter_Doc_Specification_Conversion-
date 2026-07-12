import subprocess

from app.config import PipelineConfig
from app.llm_gateway import LLMGateway, LLMRequest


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
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout='{"result": {"summary": "ok"}}',
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="discovery_agent", prompt="summarize", prompt_version="v1"))

    assert response.content.status == "success"
    assert response.content.result["summary"] == "ok"
    assert response.record.status == "success"
    assert response.record.attempts == 1


def test_phase1_llm_adapter_malformed_output_fallback(monkeypatch) -> None:
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout='not-json',
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "fallback"
    assert response.content.error is not None
    assert response.record.status == "fallback"
    assert response.record.attempts == 2


def test_phase1_llm_adapter_install_prompt_fallback(monkeypatch) -> None:
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout="Cannot find GitHub Copilot CLI\nInstall GitHub Copilot CLI? (y/N):",
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    gateway = LLMGateway(_hybrid_config())
    response = gateway.generate(LLMRequest(stage_name="worker_agent", prompt="extract", prompt_version="v1"))

    assert response.content.status == "fallback"
    assert response.content.error == "copilot_cli_unavailable"
    assert response.record.status == "fallback"
