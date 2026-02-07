# Gemini Multimodal Feedback Module

> Evaluate any artifact (image, PDF, document, code, UI screenshot) with
> Gemini's multimodal capabilities and web-grounded verification.

## Two-Pass Pipeline

```
Pass 1  ──  Multimodal Judge (Gemini or Fallback)
            artifact + rubric → schema-locked JSON feedback

Pass 2  ──  Web-Grounded Verification
            each recommendation → DuckDuckGo / Serper search
            → Gemini fact-check → VerificationResult
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `research feedback eval <path>` | Evaluate artifact against a rubric (Pass 1) |
| `research feedback verify <run_id>` | Web-ground recommendations (Pass 2) |
| `research feedback summarize <run_id>` | Aggregate scores + actionable report |
| `research feedback doctor` | Environment readiness check |
| `research feedback help` | Detailed help for the module |

### Common Options

```bash
--rubric <name>     # general_quality, ui_design, code_output, document_report
--project <name>    # Organise by project (default: "default")
--json              # Machine-readable JSON output
--model <model-id>  # Override model (default: gemini-2.0-flash)
--with-web/--no-web # Toggle web verification in Pass 2
```

## Built-in Rubrics

| Name | Criteria | Ideal For |
|------|----------|-----------|
| `general_quality` | accuracy, completeness, clarity, consistency | Any artifact |
| `ui_design` | visual_hierarchy, consistency, accessibility, responsiveness, usability | Screenshots, mockups |
| `code_output` | correctness, best_practices, security, maintainability | Source code, terminal output |
| `document_report` | structure, accuracy, readability, formatting | PDFs, docs, reports |

Each criterion has a `weight` and `max_score` (default 10). The
`weighted_score()` method computes the composite.

## Data Schema

### FeedbackResult (normalised JSON)

```json
{
  "run_id": "a1b2c3d4e5f60718",
  "artifact_path": "/path/to/screenshot.png",
  "artifact_type": "image",
  "rubric_name": "ui_design",
  "model_id": "gemini-2.0-flash",
  "pass_number": 1,
  "overall_score": 7.5,
  "criterion_scores": [
    { "criterion_name": "accessibility", "score": 6.0, "max_score": 10.0, "rationale": "..." }
  ],
  "issues": [
    { "severity": "major", "category": "accessibility", "description": "...", "suggestion": "..." }
  ],
  "recommendations": ["Increase contrast ratio to ≥ 4.5:1"],
  "verifications": [],
  "patch_plan": "..."
}
```

## Persistence Layout

```
research_library/
  {project}/
    {YYYY-MM-DD}/
      feedback/
        {run_id}/
          input_manifest.json
          raw_response.json
          normalized_feedback.json
          verifications.json
          run_metadata.json
          patch_plan.md
```

## Fallback Behaviour

When `GEMINI_API_KEY` is unset:

- `FallbackFeedbackAdapter` runs heuristic checks (file size, MIME type).
- Scores default to 5.0 ± penalty.
- Verification returns confidence 0.3 with a note about missing key.
- All CLI commands remain functional — no crash.

## Environment Variables

| Variable | Default | Required |
|----------|---------|----------|
| `GEMINI_API_KEY` | — | For AI evaluation |
| `GEMINI_FEEDBACK_MODEL` | `gemini-2.0-flash` | No |
| `GEMINI_FEEDBACK_ENABLE_WEB_VERIFY` | `true` | No |
| `GEMINI_FEEDBACK_MIN_SCORE` | `3.5` | No |
| `GEMINI_FEEDBACK_FAIL_ON_CRITICAL` | `true` | No |

## Security

- `GEMINI_API_KEY` is redacted in all log output via `RedactingFilter`.
- `Settings.__repr__` never exposes key values.
- Raw model responses are stored locally only, never forwarded.
