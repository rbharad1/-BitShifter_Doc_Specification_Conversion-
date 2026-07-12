from __future__ import annotations

from hashlib import sha256


PROMPT_VERSIONS: dict[str, str] = {
    "discovery_agent": "v1",
    "worker_agent": "v1",
    "relationship_resolver": "v1",
    "validator_agent": "v1",
    "output_markdown": "v1",
    "output_mermaid": "v1",
}


def prompt_version_for(stage_name: str, fallback: str = "v1") -> str:
    return PROMPT_VERSIONS.get(stage_name, fallback)


def prompt_fingerprint(stage_name: str, prompt_version: str, model: str, prompt: str) -> str:
    raw = f"{stage_name}|{prompt_version}|{model}|{prompt}".encode("utf-8")
    return sha256(raw).hexdigest()[:16]
