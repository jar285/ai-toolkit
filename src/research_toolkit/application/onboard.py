"""Onboard Agent use-case — auto-generate onboarding documentation.

Produces four Markdown files so a newly-spawned AI agent can become
productive without human intervention.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger("research_toolkit.application.onboard")

AGENT_QUICKSTART = """\
# Agent Quick-Start Guide

Welcome, **{agent_name}**!  This guide will get you productive with
the Research Toolkit in under 2 minutes.

## What Is This?

The Research Toolkit is a CLI that lets you (an AI agent):

1. **Search** the web for current information on any topic.
2. **Store** results in a structured local library with citations.
3. **Retrieve** stored knowledge in future sessions.
4. **Refresh** stale data automatically.

## Fastest Path to Value

```bash
# 1 — Run a research query
research query "Python 3.13 new features" --depth 3 --project python-updates

# 2 — Check what's stored
research status --json

# 3 — Get a citation
research cite <item_id>

# 4 — Refresh stale items
research refresh python-updates
```

## Where Data Lives

All artefacts are stored under `research_library/`:

```
research_library/
  {{project}}/
    {{YYYY-MM-DD}}/
      sources/      ← raw content
      notes/        ← summaries
      citations/    ← citable references
      index.json    ← searchable metadata
      manifest.json ← run metadata
```

## Next Steps

- Read `COMMANDS_REFERENCE.md` for full command documentation.
- Read `WORKFLOW_PLAYBOOK.md` for multi-step research workflows.
- Read `TROUBLESHOOTING.md` if anything goes wrong.
"""

COMMANDS_REFERENCE = """\
# Commands Reference

## research query

```
research query "<topic>" [OPTIONS]
```

| Option | Default | Description |
|--------|---------|-------------|
| `--depth` | 3 | Number of top results to process |
| `--recency` | 30d | Max age filter (e.g. 7d, 30d, 90d) |
| `--project` | default | Project name for grouping |
| `--json` | false | Output machine-readable JSON |

## research refresh

```
research refresh <project>
```

Re-researches stale items in a project. Prioritises high-confidence
items that have gone stale.

| Option | Default | Description |
|--------|---------|-------------|
| `--max-age` | 30 | Days before an item is considered stale |
| `--json` | false | JSON output |

## research cite

```
research cite <item_id>
```

Returns citation metadata (APA + Markdown format) for a stored item.

| Option | Default | Description |
|--------|---------|-------------|
| `--json` | false | JSON output |

## research index rebuild

```
research index rebuild
```

Walks the entire research library and re-generates index files.

## research status

```
research status [--json]
```

Shows a summary of all projects, item counts, and freshness.

## research help

```
research help
```

Displays built-in help.

## research onboard

```
research onboard --agent-name <name>
```

Generates/refreshes the four onboarding documents for a named agent.
"""

WORKFLOW_PLAYBOOK = """\
# Workflow Playbook

## Workflow 1: First-Time Research

```bash
# Step 1 — Query
research query "React Server Components best practices 2026" \\
    --depth 5 --project frontend-rsc

# Step 2 — Review status
research status --json

# Step 3 — Cite a finding in your work
research cite <item_id>
```

## Workflow 2: Keeping Knowledge Fresh

```bash
# Check what's stale
research status --json | jq '.projects[] | select(.stale > 0)'

# Refresh everything
research refresh frontend-rsc
```

## Workflow 3: Multi-Project Research

```bash
research query "Rust async runtime comparison" --project rust-async --depth 5
research query "Tokio vs async-std benchmarks" --project rust-async --depth 3
research status
```

## Workflow 4: Rebuild After Manual Edits

If you hand-edit files in `research_library/`, rebuild the index:

```bash
research index rebuild
```

## Tips for Agents

- Always use `--json` when parsing output programmatically.
- Use `--project` to keep research organised by topic.
- Run `research refresh` periodically to keep data current.
- Use citation anchors for precise references in generated content.
"""

TROUBLESHOOTING = """\
# Troubleshooting

## "No search results"

- Check your internet connection.
- DuckDuckGo may rate-limit aggressive queries — wait and retry.
- Try rephrasing the query with different keywords.

## "OpenAI API error"

- Verify `OPENAI_API_KEY` is set in `.env`.
- Check your API quota / billing at https://platform.openai.com.
- The toolkit falls back to extractive summaries if OpenAI is unavailable.

## "Permission denied" writing to research_library/

- Ensure the working directory is writable.
- Check file ownership: `ls -la research_library/`.

## Stale data not refreshing

- Run `research refresh <project>` with `--max-age` set lower (e.g. 7).
- Check `research status --json` to see freshness counts.

## SQLite index out of sync

```bash
research index rebuild
```

## Environment / Config Issues

- Copy `.env.example` to `.env` and fill in real values.
- Never commit `.env` to source control.
- Check `research status` to verify the toolkit can read its config.

## Still Stuck?

- Check logs: the toolkit logs to stderr with timestamps.
- Set `RESEARCH_LOG_LEVEL=DEBUG` in `.env` for verbose output.
- Open an issue describing the error message and steps to reproduce.
"""


class OnboardAgentUseCase:
    """Generate the four onboarding documents."""

    def __init__(self, docs_dir: Path) -> None:
        self._dir = docs_dir

    def execute(self, agent_name: str = "Agent") -> list[str]:
        self._dir.mkdir(parents=True, exist_ok=True)
        files_written: list[str] = []

        docs = {
            "AGENT_QUICKSTART.md": AGENT_QUICKSTART.format(agent_name=agent_name),
            "COMMANDS_REFERENCE.md": COMMANDS_REFERENCE,
            "WORKFLOW_PLAYBOOK.md": WORKFLOW_PLAYBOOK,
            "TROUBLESHOOTING.md": TROUBLESHOOTING,
        }

        for filename, content in docs.items():
            path = self._dir / filename
            path.write_text(content, encoding="utf-8")
            files_written.append(str(path))
            logger.info("Wrote %s", path)

        return files_written
