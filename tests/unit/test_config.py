from pathlib import Path

from hardware_spec_compiler.config.settings import CompilerConfig


def test_config_defaults_are_local_and_mocked() -> None:
    config = CompilerConfig(_env_file=None)

    assert config.output_dir == Path("output")
    assert config.llm_provider == "mock"
    assert config.llm_temperature == 0
    assert config.ocr_enabled is False
