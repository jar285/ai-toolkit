"""Tests for dataset provenance completeness.

Every file under tests/assets/feedback/ must have a corresponding
entry in manifest.json with all required metadata fields.
"""

from __future__ import annotations

import json
from pathlib import Path

MANIFEST_PATH = Path(__file__).parent.parent / "assets" / "feedback" / "manifest.json"
ASSETS_ROOT = Path(__file__).parent.parent / "assets" / "feedback"

REQUIRED_FIELDS = {"filename", "category", "difficulty", "label", "source_url", "retrieval_date"}


def _load_manifest_filenames() -> set[str]:
    """Extract all filenames referenced in manifest.json."""
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    filenames: set[str] = set()
    for cat_data in data["categories"].values():
        for sample in cat_data.get("samples", []):
            filenames.add(sample["filename"])
    return filenames


def _load_manifest_samples() -> list[dict]:
    """Load all sample entries from manifest.json."""
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    samples: list[dict] = []
    for cat_data in data["categories"].values():
        samples.extend(cat_data.get("samples", []))
    return samples


class TestDatasetProvenance:
    def test_manifest_exists(self) -> None:
        assert MANIFEST_PATH.exists(), "manifest.json is missing"

    def test_manifest_is_valid_json(self) -> None:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        assert "categories" in data
        assert "schema_version" in data

    def test_all_files_have_manifest_entry(self) -> None:
        """Every asset file must be referenced in manifest.json."""
        manifest_filenames = _load_manifest_filenames()
        # Walk all non-manifest files
        for asset_file in ASSETS_ROOT.rglob("*"):
            if asset_file.is_file() and asset_file.name != "manifest.json":
                assert (
                    asset_file.name in manifest_filenames
                ), f"File {asset_file.name} has no manifest entry"

    def test_all_manifest_entries_have_required_fields(self) -> None:
        for sample in _load_manifest_samples():
            for field in REQUIRED_FIELDS:
                assert (
                    field in sample
                ), f"Sample '{sample.get('filename', '?')}' missing field '{field}'"

    def test_no_empty_required_fields(self) -> None:
        for sample in _load_manifest_samples():
            for field in REQUIRED_FIELDS:
                assert sample.get(
                    field
                ), f"Sample '{sample.get('filename', '?')}' has empty '{field}'"

    def test_categories_not_empty(self) -> None:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        for cat_name, cat_data in data["categories"].items():
            assert len(cat_data.get("samples", [])) > 0, f"Category '{cat_name}' has no samples"

    def test_governance_metadata_present(self) -> None:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        assert "governance" in data
        assert data["governance"]["sensitive_data"] is False
