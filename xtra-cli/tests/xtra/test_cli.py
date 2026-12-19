from __future__ import annotations

import pytest
from click.testing import CliRunner

from xtra.cli import cli
from xtra.version import get_version


def test_cli_returns_zero_for_top_level_help() -> None:
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "catalog" in result.output
    assert "environment" in result.output
    assert "clean" in result.output
    assert "score" in result.output


def test_environment_help_lists_verbs() -> None:
    result = CliRunner().invoke(cli, ["environment", "--help"])
    assert result.exit_code == 0
    assert "set" in result.output
    assert "show" in result.output
    assert "list" in result.output


def test_cli_exposes_version() -> None:
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert "xtra" in result.output
    assert get_version() in result.output


def test_catalog_help_lists_verbs() -> None:
    result = CliRunner().invoke(cli, ["catalog", "--help"])
    assert result.exit_code == 0
    for verb in ("crawl", "discover", "extract", "transform"):
        assert verb in result.output


def test_score_extraction_match_help_lists_the_run_ids() -> None:
    result = CliRunner().invoke(cli, ["score", "extraction", "match", "--help"])
    assert result.exit_code == 0
    assert "--extraction-run-id" in result.output
    assert "--run-id" in result.output
    assert "--crawl-run-id" in result.output
    assert "--baseline-uri" in result.output
    assert "--target-uri" in result.output
    assert "--target-azure-storage-connection-string" in result.output
    assert "--exactly" not in result.output


def test_scoring_is_not_a_catalog_verb() -> None:
    result = CliRunner().invoke(cli, ["catalog", "--help"])
    assert "score" not in result.output


def test_catalog_crawl_help_lists_strategies() -> None:
    result = CliRunner().invoke(cli, ["catalog", "crawl", "--help"])
    assert result.exit_code == 0
    assert "--with-playwright" in result.output
    assert "--with-ai-agent" in result.output
    assert "--with-third-party" in result.output
    assert "--min-interval-in-seconds" in result.output
    assert "--max-interval-in-seconds" in result.output
    assert "--concurrency-limit" in result.output
    assert "--limit" in result.output
    assert "--target-uri" in result.output
    assert "--env" in result.output
    assert "--pack" not in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["catalog", "crawl"],
        ["catalog", "discover"],
        ["catalog", "extract"],
        ["catalog", "transform"],
        ["clean", "crawl"],
    ],
)
def test_every_etl_command_accepts_env(args: list[str]) -> None:
    result = CliRunner().invoke(cli, [*args, "--help"])
    assert result.exit_code == 0
    assert "--env" in result.output


def test_catalog_transform_takes_no_strategy() -> None:
    """There is one way to write the CSV, so nothing to choose."""
    result = CliRunner().invoke(cli, ["catalog", "transform", "--help"])
    assert result.exit_code == 0
    assert "--with-" not in result.output
    assert "--crawl-run-id" in result.output
    assert "--extraction-run-id" in result.output
    assert "--run-id" in result.output
    assert "--transform-run-id" not in result.output


def test_page_download_is_gone() -> None:
    """Crawl saves pages and resumes, so the separate step was removed."""
    top = CliRunner().invoke(cli, ["--help"])
    assert "page" not in top.output.split("Commands:")[1]
    assert (
        CliRunner().invoke(cli, ["page", "download", "--help"]).exit_code != 0
    )


def test_configure_logging_accepts_env(monkeypatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    from xtra.cli import configure_logging

    configure_logging()


def test_load_command_rejects_non_click_main() -> None:
    import sys
    import types

    import click

    from xtra.cli import CommandSpec, load_command

    mod = types.ModuleType("xtra._fake_cmd")
    mod.__dict__["main"] = lambda: None
    sys.modules["xtra._fake_cmd"] = mod
    try:
        with pytest.raises(click.ClickException, match="does not define main"):
            load_command(
                CommandSpec(module_name="fake", module_path="xtra._fake_cmd")
            )
    finally:
        sys.modules.pop("xtra._fake_cmd", None)


def test_clean_is_a_top_level_group():
    result = CliRunner().invoke(cli, ["clean", "--help"])
    assert result.exit_code == 0
    assert set(cli.commands["clean"].commands) == {"crawl"}


@pytest.mark.parametrize("verb", ["clean", "image", "markdown"])
def test_obsolete_catalog_commands_are_removed(verb):
    result = CliRunner().invoke(cli, ["catalog", verb, "--help"])
    assert result.exit_code == 2
    assert "No such command" in result.output
