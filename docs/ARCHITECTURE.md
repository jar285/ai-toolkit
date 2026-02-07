# Architecture — Research Toolkit

> Single source of truth for the project's layered architecture.

## Layer Diagram

```
┌─────────────────────────────────────────────────┐
│              interfaces / cli                    │  ← Typer commands, Rich output
│  app.py · dependencies.py                        │
├─────────────────────────────────────────────────┤
│              application                         │  ← Use-cases (orchestration)
│  execute_query · refresh · cite · rebuild_index  │
│  evaluate_artifact · verify_feedback             │
│  summarize_feedback · doctor_feedback            │
├─────────────────────────────────────────────────┤
│              domain                              │  ← Entities, ports, pure services
│  entities.py · ports.py · services.py            │
├─────────────────────────────────────────────────┤
│              infrastructure                      │  ← Concrete adapters
│  storage · web_search · summariser · settings    │
│  gemini_client · feedback_storage · rubrics      │
│  sqlite_index · logging                          │
└─────────────────────────────────────────────────┘
```

## Dependency Rule

**Inward only.** Outer layers depend on inner layers via abstract ports.
Infrastructure _implements_ ports; it never leaks into domain or
application code.

```
interfaces → application → domain ← infrastructure
                              │
                          ports (ABC)
```

## Key Directories

| Path | Purpose |
|------|---------|
| `src/research_toolkit/domain/` | Entities, ports (ABC), pure services |
| `src/research_toolkit/application/` | Use-cases — one class per business action |
| `src/research_toolkit/infrastructure/` | Adapters: HTTP, AI, storage, logging, settings |
| `src/research_toolkit/interfaces/cli/` | Typer CLI (`app.py`) + composition root (`dependencies.py`) |
| `tests/` | `unit/`, `integration/`, `cli/` — mirrors src layout |

## Composition Root

`dependencies.py` is the **only** file that imports concrete adapters.
It exposes factory functions (`build_*`) that each CLI command calls
lazily, ensuring no adapter is instantiated until needed.

## Configuration

All config is loaded from `.env` via `pydantic-settings` into a single
`Settings` object. No config is scattered across modules.
Fields are declared with `alias=` matching the env-var names in `.env.example`.

## Testing Strategy

- **Unit tests** mock ports with `unittest.mock` / `AsyncMock`.
- **Integration tests** use real filesystem + `FallbackFeedbackAdapter`.
- **CLI tests** use `typer.testing.CliRunner` with `_build_settings` patched.
- All patches target `"research_toolkit.interfaces.cli.app._build_settings"`
  (where the function is _used_), not `"...dependencies._build_settings"`.
