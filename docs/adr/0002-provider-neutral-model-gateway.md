# ADR 0002: Provider-Neutral Model Gateway

## Status

Accepted

## Context

Extraction services must support OpenAI-compatible endpoints and local model endpoints without embedding provider logic throughout the compiler.

## Decision

All model calls go through a `ModelGateway` protocol with typed requests and typed responses. The default test gateway is deterministic and local.

## Consequences

- Tests do not require paid APIs.
- Provider switching is isolated.
- Agents can be evaluated independently from transport details.
