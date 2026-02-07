# Commands Reference

> Complete reference for all CLI commands in the Research Toolkit.

## Global Entry Point

```
research <command> [options]
```

---

## Research Commands

### `research query`

Search the web, summarise, and store results.

```
research query <topic> [options]

Arguments:
  topic           Research topic or question

Options:
  -d, --depth     Number of results to process (default: 3)
  -r, --recency   Max age filter, e.g. 7d, 30d (default: 30d)
  -p, --project   Project name (default: "default")
  -j, --json      JSON output
```

### `research refresh`

Refresh stale items in a project.

```
research refresh <project> [options]

Arguments:
  project         Project name to refresh

Options:
  --max-age       Days before staleness (default: 30)
  -j, --json      JSON output
```

### `research cite`

Retrieve citation metadata for a stored research item.

```
research cite <item_id> [options]

Arguments:
  item_id         Item ID to get citation for

Options:
  -j, --json      JSON output
```

### `research status`

Show library summary.

```
research status [options]

Options:
  -j, --json      JSON output
```

### `research index rebuild`

Rebuild the research library index.

```
research index rebuild [options]

Options:
  -j, --json      JSON output
```

### `research onboard`

Generate onboarding docs for an AI agent.

```
research onboard [options]

Options:
  -n, --agent-name   Agent name (default: "Agent")
  -j, --json         JSON output
```

### `research help`

Display detailed help and usage guide.

---

## Feedback Commands

### `research feedback eval`

Evaluate an artifact against a rubric (Pass 1).

```
research feedback eval <artifact_path> [options]

Arguments:
  artifact_path   Path to artifact to evaluate

Options:
  -r, --rubric    Rubric name (default: "general_quality")
  -p, --project   Project name (default: "default")
  -m, --model     Override model ID
  -j, --json      JSON output
```

**Rubrics:** `general_quality`, `ui_design`, `code_output`, `document_report`

### `research feedback verify`

Web-ground recommendations from a feedback run (Pass 2).

```
research feedback verify <run_id> [options]

Arguments:
  run_id          Feedback run ID

Options:
  -p, --project         Project name (default: "default")
  --with-web/--no-web   Enable web search (default: --with-web)
  -j, --json            JSON output
```

### `research feedback summarize`

Aggregate scores and produce a summary report.

```
research feedback summarize <run_id> [options]

Arguments:
  run_id          Feedback run ID

Options:
  -j, --json      JSON output
```

### `research feedback doctor`

Check environment readiness for the feedback module.

```
research feedback doctor [options]

Options:
  -j, --json      JSON output
```

Returns JSON with `{ "status": "healthy"|"unhealthy", "checks": [...] }`.

### `research feedback help`

Display detailed help for the feedback module.
