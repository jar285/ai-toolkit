# Agent Guide

> Quick-start reference for AI agents interacting with the Research Toolkit.

## TL;DR

```bash
# 1. Research a topic
research query "LLM fine-tuning best practices" --depth 5 --project myproj

# 2. Check library status
research status --json

# 3. Evaluate a deliverable
research feedback eval report.pdf --rubric document_report --project myproj

# 4. Verify recommendations
research feedback verify <run_id> --with-web

# 5. Get summary
research feedback summarize <run_id> --json
```

## Design Contract

1. **Every command supports `--json`** for machine-readable output.
   Agents should always pass `--json` and parse the result.

2. **Exit codes**: `0` = success, `1` = error.
   The error message is on stderr; JSON output is on stdout.

3. **Idempotency**: Running `query` with the same topic appends new
   results; it does not duplicate. `refresh` only updates stale items.

4. **No interactive prompts**: All commands are fully non-interactive.
   Every parameter is available as a CLI flag.

## Workflow Patterns

### Research + Evaluate Loop

```
1. research query "topic" --json → items
2. (agent generates artifact from research)
3. research feedback eval artifact.png --rubric ui_design --json → result
4. if result.overall_score < threshold:
     fix issues listed in result.issues
     goto 2
5. research feedback verify <run_id> --json
6. research feedback summarize <run_id> --json
```

### Self-Healing

```bash
# Environment check before any feedback command
research feedback doctor --json
# Returns { "status": "healthy"|"unhealthy", "checks": [...] }
```

If `gemini_api_key` shows "warning", the agent can still proceed —
the fallback adapter provides heuristic feedback.

## Key Files to Know

| File | What it does |
|------|-------------|
| `src/research_toolkit/interfaces/cli/app.py` | All CLI commands |
| `src/research_toolkit/interfaces/cli/dependencies.py` | Composition root |
| `src/research_toolkit/infrastructure/settings.py` | All configuration |
| `src/research_toolkit/infrastructure/rubrics.py` | Built-in rubric definitions |
| `src/research_toolkit/domain/entities.py` | All domain data models |
| `src/research_toolkit/domain/ports.py` | All abstract interfaces |

## Project Layout Convention

```
research_library/
  {project}/
    {YYYY-MM-DD}/
      manifest.json          ← research run metadata
      index.json             ← search index
      sources/               ← raw source files
      notes/                 ← AI-generated summaries
      citations/             ← citation metadata
      feedback/              ← feedback evaluation runs
        {run_id}/
          normalized_feedback.json
          ...
```

## Environment Setup

1. Copy `.env.example` → `.env`
2. Set API keys (all optional — toolkit degrades gracefully)
3. `pip install -e ".[dev]"` for development
4. `research feedback doctor` to verify setup
