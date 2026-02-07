"""Built-in evaluation rubrics.

Ships with a set of reusable rubrics for common artifact types.
Custom rubrics can be loaded from JSON/YAML files at eval time.
"""

from __future__ import annotations

from research_toolkit.domain.entities import Rubric, RubricCriterion

# ---------------------------------------------------------------------------
# Built-in rubrics
# ---------------------------------------------------------------------------

GENERAL_QUALITY = Rubric(
    name="general_quality",
    description="General-purpose artifact quality assessment.",
    criteria=[
        RubricCriterion(
            name="accuracy",
            description="Content is factually correct and up-to-date.",
            weight=2.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="completeness",
            description="All required elements are present with no gaps.",
            weight=1.5,
            max_score=10.0,
        ),
        RubricCriterion(
            name="clarity",
            description="Information is well-organised and easy to understand.",
            weight=1.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="consistency",
            description="Style, formatting, and terminology are consistent.",
            weight=1.0,
            max_score=10.0,
        ),
    ],
)

UI_DESIGN = Rubric(
    name="ui_design",
    description="Evaluate UI screenshots and design mockups.",
    criteria=[
        RubricCriterion(
            name="visual_hierarchy",
            description="Clear content hierarchy guides the eye logically.",
            weight=2.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="consistency",
            description="Consistent spacing, colours, typography, and components.",
            weight=1.5,
            max_score=10.0,
        ),
        RubricCriterion(
            name="accessibility",
            description="Contrast ratios, text sizes, and interactive targets meet WCAG.",
            weight=2.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="responsiveness",
            description="Layout adapts gracefully to different viewport sizes.",
            weight=1.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="usability",
            description="Interactions are intuitive with clear affordances.",
            weight=1.5,
            max_score=10.0,
        ),
    ],
)

CODE_OUTPUT = Rubric(
    name="code_output",
    description="Evaluate code files, generated outputs, or terminal logs.",
    criteria=[
        RubricCriterion(
            name="correctness",
            description="Code compiles/runs without errors and produces expected output.",
            weight=2.5,
            max_score=10.0,
        ),
        RubricCriterion(
            name="best_practices",
            description="Follows language idioms, naming conventions, and style guides.",
            weight=1.5,
            max_score=10.0,
        ),
        RubricCriterion(
            name="security",
            description="No exposed secrets, injection risks, or unsafe operations.",
            weight=2.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="maintainability",
            description="Well-structured, documented, and easy to extend.",
            weight=1.5,
            max_score=10.0,
        ),
    ],
)

DOCUMENT_REPORT = Rubric(
    name="document_report",
    description="Evaluate PDF reports, documentation, and written deliverables.",
    criteria=[
        RubricCriterion(
            name="structure",
            description="Logical document structure with headings, sections, and flow.",
            weight=1.5,
            max_score=10.0,
        ),
        RubricCriterion(
            name="accuracy",
            description="Claims are factually correct and properly cited.",
            weight=2.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="readability",
            description="Clear prose, appropriate level of detail, minimal jargon.",
            weight=1.0,
            max_score=10.0,
        ),
        RubricCriterion(
            name="formatting",
            description="Tables, figures, and code blocks are well-formatted.",
            weight=1.0,
            max_score=10.0,
        ),
    ],
)

# Registry for CLI lookup by name
BUILTIN_RUBRICS: dict[str, Rubric] = {
    "general_quality": GENERAL_QUALITY,
    "ui_design": UI_DESIGN,
    "code_output": CODE_OUTPUT,
    "document_report": DOCUMENT_REPORT,
}


def get_rubric(name: str) -> Rubric | None:
    """Look up a built-in rubric by name."""
    return BUILTIN_RUBRICS.get(name)


def list_rubric_names() -> list[str]:
    """Return sorted names of all built-in rubrics."""
    return sorted(BUILTIN_RUBRICS.keys())
