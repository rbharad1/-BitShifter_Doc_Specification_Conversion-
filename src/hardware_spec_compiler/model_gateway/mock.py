"""Deterministic local model gateway for tests and offline development."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from hardware_spec_compiler.model_gateway.base import ModelRequest, ModelResponse

MockHandler = Callable[[ModelRequest], dict[str, Any]]


class MockModelGateway:
    """A deterministic gateway that maps task names to local handlers."""

    def __init__(
        self,
        handlers: dict[str, MockHandler] | None = None,
        model_name: str = "mock-deterministic",
    ) -> None:
        self._handlers = handlers or {}
        self._model_name = model_name

    async def complete_json(self, request: ModelRequest) -> ModelResponse:
        """Return handler output or an empty structured response."""

        handler = self._handlers.get(request.task)
        output = handler(request) if handler is not None else {"items": [], "status": "NO_OP"}
        return ModelResponse(model_name=self._model_name, output=output)
