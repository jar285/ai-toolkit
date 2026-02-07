# Contributing

> Guidelines for contributing to the Research Toolkit.

## Quick Start

```bash
git clone <repo-url> && cd ai-toolkit
pip install -e ".[dev]"
cp .env.example .env
pytest tests/ -v
```

## Architecture Rules

1. **Clean Architecture** — never import infrastructure in domain or application.
2. **Dependency Inversion** — all adapters implement ports (ABC interfaces in `ports.py`).
3. **Composition Root** — `dependencies.py` is the only file that touches concrete classes.
4. **Lazy Imports** — use-cases are imported inside CLI command functions, not at module level.

## Adding a New Feature

### New CLI Command

1. Add a `@app.command()` or `@sub_app.command()` in `app.py`.
2. Create a use-case class in `application/`.
3. The use-case constructor accepts only port interfaces.
4. Wire it in `dependencies.py` with a `build_*()` factory if needed.

### New Infrastructure Adapter

1. Create a class in `infrastructure/` that implements a port from `ports.py`.
2. Add a factory in `dependencies.py`.
3. Add the appropriate config fields in `settings.py` if env vars are needed.

### New Domain Entity

1. Add the model in `entities.py` using `pydantic.BaseModel`.
2. Keep it frozen (`model_config = {"frozen": True}`) for value objects.
3. Add any pure business logic in `services.py`.

## Testing

```bash
# All tests
pytest tests/ -v

# Specific category
pytest tests/unit/ -v
pytest tests/integration/ -v
pytest tests/cli/ -v

# With coverage
coverage run -m pytest tests/ && coverage report -m
```

### Test Patterns

- **Unit**: Mock all ports with `MagicMock` / `AsyncMock`.
- **Integration**: Use `FallbackFeedbackAdapter` + real `FeedbackFileStorageAdapter` with `tmp_path`.
- **CLI**: Use `typer.testing.CliRunner`. Patch at
  `"research_toolkit.interfaces.cli.app._build_settings"` (where used, not where defined).

### Test Dataset

Test assets live in `tests/assets/feedback/` with a `manifest.json` for provenance.
Every file must have a manifest entry with: `filename`, `category`, `difficulty`,
`label`, `source_url`, `retrieval_date`.

## Code Quality

```bash
ruff check src/ tests/
black --check src/ tests/
```

- Line length: 100 characters.
- Target: Python ≥ 3.11.
- All new functions need type annotations (ANN rules enabled).

## Secrets

- **Never** log, print, or persist raw API keys.
- `RedactingFilter` scrubs secrets from log records automatically.
- `Settings.__repr__` redacts all `*key*`, `*secret*`, `*token*` fields.
- Add new secret fields to the `secrets` list in `build_logger()`.

## Commit Guidelines

- One logical change per commit.
- Prefix: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
- Ensure all tests pass before pushing.
