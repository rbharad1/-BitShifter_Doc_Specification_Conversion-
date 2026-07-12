from dataclasses import dataclass
import os


def _default_copilot_cli_command() -> str:
    if os.name == "nt":
        return "copilot.bat"
    return "copilot"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _env_int_list(name: str, default: tuple[int, ...]) -> tuple[int, ...]:
    raw = os.getenv(name)
    if raw is None:
        return default
    values: list[int] = []
    for item in raw.split(","):
        value = item.strip()
        if not value:
            continue
        try:
            values.append(int(value))
        except ValueError:
            continue
    if not values:
        return default
    return tuple(values)


def _env_str_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None:
        return default
    values = tuple(item.strip().lower() for item in raw.split(",") if item.strip())
    return values or default


@dataclass(frozen=True)
class PipelineConfig:
    max_heading_level: int = 6
    heading_font_delta: float = 1.25
    heading_word_limit: int = 18
    table_row_limit: int = 2000
    pdf_table_max_pages: int = 60
    ignore_boilerplate_terms: tuple[str, ...] = (
        "copyright",
        "confidential",
        "all rights reserved",
        "revision history",
    )
    hardware_terms: tuple[str, ...] = (
        "axi",
        "apb",
        "ahb",
        "pcie",
        "spi",
        "uart",
        "gpio",
        "pll",
        "dma",
        "cpu",
        "ddr",
        "cache",
        "interrupt",
        "clock",
        "reset",
        "memory map",
        "register",
        "timing",
        "signal",
    )
    runtime_mode: str = "deterministic"
    llm_provider: str = "copilot_cli"
    llm_provider_enabled: bool = False
    llm_model: str = "auto"
    llm_timeout_seconds: int = 8
    llm_max_retries: int = 0
    llm_stub_mode: bool = True
    llm_copilot_cli_command: str = _default_copilot_cli_command()
    llm_force_deterministic: bool = False
    llm_stage_discovery_enabled: bool = True
    llm_stage_worker_enabled: bool = True
    llm_stage_relationship_enabled: bool = True
    llm_stage_validator_enabled: bool = True
    llm_stage_refinement_enabled: bool = True
    max_upload_bytes: int = 20 * 1024 * 1024
    artifact_persistence_enabled: bool = True
    artifact_root: str = "backend/artifacts"
    api_key_auth_enabled: bool = False
    api_key_value: str = "hsie-dev-key"
    job_history_limit: int = 200
    auth_mode: str = "api_key"
    jwt_secret: str = "hsie-dev-secret"
    jwt_exp_minutes: int = 120
    queue_backend: str = "memory"
    redis_url: str = "redis://localhost:6379/0"
    metadata_db_path: str = "backend/metadata/hsie.db"
    retention_days: int = 30
    environment: str = "dev"
    jwt_min_secret_len: int = 32
    log_level: str = "INFO"
    request_id_header: str = "x-request-id"
    queue_max_retries: int = 2
    queue_retry_intervals_seconds: tuple[int, ...] = (10, 30)
    alerts_window_hours: int = 24
    alerts_failed_jobs_threshold: int = 1
    alerts_audit_error_threshold: int = 3
    alerts_stale_job_minutes: int = 30
    alerts_auto_clear_acknowledged: bool = True
    alerts_notification_severities: tuple[str, ...] = ("high", "medium")
    alerts_notification_cooldown_minutes: int = 60
    alerts_escalation_minutes: int = 120
    pdf_ocr_fallback_enabled: bool = False
    pdf_ocr_min_text_chars: int = 24
    evaluation_require_split_balance: bool = True
    evaluation_min_docs_per_split: int = 1
    evaluation_min_formats_per_split: int = 1

    @property
    def hybrid_mode_enabled(self) -> bool:
        return self.runtime_mode.strip().lower() == "hybrid"

    @property
    def llm_global_enabled(self) -> bool:
        if self.llm_force_deterministic:
            return False
        return bool(self.hybrid_mode_enabled and self.llm_provider_enabled)


def load_pipeline_config() -> PipelineConfig:
    return PipelineConfig(
        runtime_mode=os.getenv("HSIE_RUNTIME_MODE", "deterministic"),
        llm_provider=os.getenv("HSIE_LLM_PROVIDER", "copilot_cli"),
        llm_provider_enabled=_env_bool("HSIE_LLM_PROVIDER_ENABLED", False),
        llm_model=os.getenv("HSIE_LLM_MODEL", "auto"),
        llm_timeout_seconds=_env_int("HSIE_LLM_TIMEOUT_SECONDS", 8),
        llm_max_retries=_env_int("HSIE_LLM_MAX_RETRIES", 0),
        llm_stub_mode=_env_bool("HSIE_LLM_STUB_MODE", True),
        llm_copilot_cli_command=os.getenv("HSIE_COPILOT_CLI_COMMAND", _default_copilot_cli_command()),
        llm_force_deterministic=_env_bool("HSIE_FORCE_DETERMINISTIC", False),
        llm_stage_discovery_enabled=_env_bool("HSIE_LLM_STAGE_DISCOVERY_ENABLED", True),
        llm_stage_worker_enabled=_env_bool("HSIE_LLM_STAGE_WORKER_ENABLED", True),
        llm_stage_relationship_enabled=_env_bool("HSIE_LLM_STAGE_RELATIONSHIP_ENABLED", True),
        llm_stage_validator_enabled=_env_bool("HSIE_LLM_STAGE_VALIDATOR_ENABLED", True),
        llm_stage_refinement_enabled=_env_bool("HSIE_LLM_STAGE_REFINEMENT_ENABLED", True),
        pdf_table_max_pages=_env_int("HSIE_PDF_TABLE_MAX_PAGES", 60),
        max_upload_bytes=_env_int("HSIE_MAX_UPLOAD_BYTES", 20 * 1024 * 1024),
        artifact_persistence_enabled=_env_bool("HSIE_ARTIFACT_PERSISTENCE_ENABLED", True),
        artifact_root=os.getenv("HSIE_ARTIFACT_ROOT", "backend/artifacts"),
        api_key_auth_enabled=_env_bool("HSIE_API_KEY_AUTH_ENABLED", False),
        api_key_value=os.getenv("HSIE_API_KEY_VALUE", "hsie-dev-key"),
        job_history_limit=_env_int("HSIE_JOB_HISTORY_LIMIT", 200),
        auth_mode=os.getenv("HSIE_AUTH_MODE", "api_key"),
        jwt_secret=os.getenv("HSIE_JWT_SECRET", "hsie-dev-secret"),
        jwt_exp_minutes=_env_int("HSIE_JWT_EXP_MINUTES", 120),
        queue_backend=os.getenv("HSIE_QUEUE_BACKEND", "memory"),
        redis_url=os.getenv("HSIE_REDIS_URL", "redis://localhost:6379/0"),
        metadata_db_path=os.getenv("HSIE_METADATA_DB_PATH", "backend/metadata/hsie.db"),
        retention_days=_env_int("HSIE_RETENTION_DAYS", 30),
        environment=os.getenv("HSIE_ENV", "dev"),
        jwt_min_secret_len=_env_int("HSIE_JWT_MIN_SECRET_LEN", 32),
        log_level=os.getenv("HSIE_LOG_LEVEL", "INFO"),
        request_id_header=os.getenv("HSIE_REQUEST_ID_HEADER", "x-request-id"),
        queue_max_retries=_env_int("HSIE_QUEUE_MAX_RETRIES", 2),
        queue_retry_intervals_seconds=_env_int_list("HSIE_QUEUE_RETRY_INTERVALS_SECONDS", (10, 30)),
        alerts_window_hours=_env_int("HSIE_ALERTS_WINDOW_HOURS", 24),
        alerts_failed_jobs_threshold=_env_int("HSIE_ALERTS_FAILED_JOBS_THRESHOLD", 1),
        alerts_audit_error_threshold=_env_int("HSIE_ALERTS_AUDIT_ERROR_THRESHOLD", 3),
        alerts_stale_job_minutes=_env_int("HSIE_ALERTS_STALE_JOB_MINUTES", 30),
        alerts_auto_clear_acknowledged=_env_bool("HSIE_ALERTS_AUTO_CLEAR_ACKNOWLEDGED", True),
        alerts_notification_severities=_env_str_list("HSIE_ALERTS_NOTIFICATION_SEVERITIES", ("high", "medium")),
        alerts_notification_cooldown_minutes=_env_int("HSIE_ALERTS_NOTIFICATION_COOLDOWN_MINUTES", 60),
        alerts_escalation_minutes=_env_int("HSIE_ALERTS_ESCALATION_MINUTES", 120),
        pdf_ocr_fallback_enabled=_env_bool("HSIE_PDF_OCR_FALLBACK_ENABLED", False),
        pdf_ocr_min_text_chars=_env_int("HSIE_PDF_OCR_MIN_TEXT_CHARS", 24),
        evaluation_require_split_balance=_env_bool("HSIE_EVAL_REQUIRE_SPLIT_BALANCE", True),
        evaluation_min_docs_per_split=_env_int("HSIE_EVAL_MIN_DOCS_PER_SPLIT", 1),
        evaluation_min_formats_per_split=_env_int("HSIE_EVAL_MIN_FORMATS_PER_SPLIT", 1),
    )


DEFAULT_CONFIG = load_pipeline_config()
