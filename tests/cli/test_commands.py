"""CLI behaviour tests using Typer's CliRunner.

Tests include happy paths, failure paths, and --json output mode.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from typer.testing import CliRunner

from research_toolkit.interfaces.cli.app import app

runner = CliRunner()


class TestStatusCommand:
    def test_status_empty_library(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["status"])
            assert result.exit_code == 0
            assert "empty" in result.output.lower() or "0" in result.output

    def test_status_json_output(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["status", "--json"])
            assert result.exit_code == 0
            data = json.loads(result.output)
            assert "library_projects" in data
            assert "total_items" in data


class TestHelpCommand:
    def test_help_output(self) -> None:
        result = runner.invoke(app, ["help"])
        assert result.exit_code == 0
        assert "Research Toolkit" in result.output
        assert "query" in result.output.lower()

    def test_app_help_flag(self) -> None:
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "research" in result.output.lower() or "autonomous" in result.output.lower()


class TestCiteCommand:
    def test_cite_not_found(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["cite", "nonexistent_id"])
            assert result.exit_code == 1
            assert "not found" in result.output.lower()

    def test_cite_found(self, populated_library: Path) -> None:
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(populated_library)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["cite", "test_item_001"])
            assert result.exit_code == 0
            assert "example.com" in result.output


class TestOnboardCommand:
    def test_onboard_generates_files(self, tmp_path: Path) -> None:
        import os

        original = os.getcwd()
        os.chdir(tmp_path)
        try:
            result = runner.invoke(app, ["onboard", "--agent-name", "TestBot"])
            assert result.exit_code == 0
            assert "AGENT_QUICKSTART.md" in result.output or "4" in result.output
            assert (tmp_path / "AGENT_QUICKSTART.md").exists()
            assert (tmp_path / "COMMANDS_REFERENCE.md").exists()
            assert (tmp_path / "WORKFLOW_PLAYBOOK.md").exists()
            assert (tmp_path / "TROUBLESHOOTING.md").exists()

            # Verify personalisation
            qs = (tmp_path / "AGENT_QUICKSTART.md").read_text()
            assert "TestBot" in qs
        finally:
            os.chdir(original)


class TestQueryCommand:
    def test_query_no_results(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with (
            patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings,
            patch(
                "research_toolkit.application.execute_query.ExecuteQueryUseCase.execute",
                new_callable=AsyncMock,
            ) as mock_exec,
        ):
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s
            mock_exec.return_value = []

            result = runner.invoke(app, ["query", "empty topic"])
            assert result.exit_code == 0
            assert "no results" in result.output.lower()


class TestIndexRebuildCommand:
    def test_rebuild_empty(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["index", "rebuild"])
            assert result.exit_code == 0
            assert "0" in result.output

    def test_rebuild_json_output(self, tmp_path: Path) -> None:
        lib = tmp_path / "research_library"
        lib.mkdir()
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            s = MagicMock()
            s.research_library_root = str(lib)
            s.research_log_level = "WARNING"
            s.openai_api_key = ""
            s.serper_api_key = ""
            s.gemini_api_key = ""
            s.research_use_sqlite = False
            mock_settings.return_value = s

            result = runner.invoke(app, ["index", "rebuild", "--json"])
            assert result.exit_code == 0
            # Parse only the first valid JSON object from output
            output = result.output.strip()
            # Find the first '{' and parse from there
            json_start = output.index("{")
            data = json.loads(output[json_start:])
            assert "total_items" in data
