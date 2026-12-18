from __future__ import annotations

import click
import pytest
from click.testing import CliRunner

from xtra.click import (
    DEFAULT_MAX_INTERVAL_SECONDS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_MIN_INTERVAL_SECONDS,
    baseline_uri_option,
    crawl_pacing_options,
    env_option,
    limit_option,
    non_empty_string,
    openai_options,
    openai_reader,
    require_strategy,
    resolve_baseline,
    resolve_connection,
    resolve_uri,
    source_uri_option,
    storage_connection_options,
    strategy_options,
    target_uri_option,
)
from xtra.config.settings import StoredConfig, save_config

UNIT_TEST_URI = "azure://http://127.0.0.1:10000/devstoreaccount1/xtra"


def test_non_empty_string_strips_and_rejects_blank() -> None:
    ctx = click.Context(click.Command("t"))
    param = click.Option(["--x"])
    assert non_empty_string(ctx, param, None) is None
    assert non_empty_string(ctx, param, "  azure://x  ") == "azure://x"
    with pytest.raises(click.BadParameter):
        non_empty_string(ctx, param, "   ")


def test_require_strategy_errors_without_flag() -> None:
    with pytest.raises(click.UsageError, match="--with-playwright"):
        require_strategy(None, example="--with-playwright")
    assert require_strategy("playwright", example="--with-playwright") == (
        "playwright"
    )


def test_strategy_options_are_mutually_exclusive() -> None:
    @click.command()
    @strategy_options("playwright", "ai-agent")
    def cmd(strategy):
        click.echo(strategy or "missing")

    runner = CliRunner()
    assert runner.invoke(cmd, ["--with-playwright"]).output.strip() == (
        "playwright"
    )
    assert runner.invoke(cmd, ["--with-ai-agent"]).output.strip() == "ai-agent"
    last_wins = runner.invoke(cmd, ["--with-playwright", "--with-ai-agent"])
    assert last_wins.exit_code == 0
    assert last_wins.output.strip() == "ai-agent"


def test_crawl_pacing_and_limit_defaults() -> None:
    """A rare, one-time crawl is slow by default so nobody has to redo it."""

    @click.command()
    @crawl_pacing_options()
    @limit_option()
    def cmd(
        concurrency_limit,
        min_interval_in_seconds,
        max_interval_in_seconds,
        max_retries,
        limit,
    ):
        click.echo(
            f"{concurrency_limit},{min_interval_in_seconds},"
            f"{max_interval_in_seconds},{max_retries},{limit}"
        )

    result = CliRunner().invoke(cmd, [])
    assert result.exit_code == 0
    assert result.output.strip() == (
        f"1,{DEFAULT_MIN_INTERVAL_SECONDS},{DEFAULT_MAX_INTERVAL_SECONDS},"
        f"{DEFAULT_MAX_RETRIES},None"
    )
    assert DEFAULT_MIN_INTERVAL_SECONDS == 180.0
    assert DEFAULT_MAX_INTERVAL_SECONDS == 3600.0


def test_uri_options_are_optional_and_stripped() -> None:
    @click.command()
    @env_option()
    @source_uri_option()
    @target_uri_option()
    def cmd(env_name, source_uri, target_uri):
        click.echo(f"{env_name},{source_uri},{target_uri}")

    runner = CliRunner()
    assert runner.invoke(cmd, []).output.strip() == "None,None,None"
    filled = runner.invoke(
        cmd, ["--env", "PROD", "--source-uri", " ./a ", "--target-uri", "./b"]
    )
    assert filled.output.strip() == "prod,./a,./b"


def test_env_option_rejects_unknown_environment() -> None:
    @click.command()
    @env_option()
    def cmd(env_name):
        click.echo(env_name)

    result = CliRunner().invoke(cmd, ["--env", "staging"])
    assert result.exit_code != 0


def test_resolve_uri_prefers_the_flag_then_the_environment() -> None:
    save_config(StoredConfig(env_name="prod", data_uri=UNIT_TEST_URI))
    assert (
        resolve_uri("./cache", env_name=None, flag="--target-uri") == "./cache"
    )
    assert (
        resolve_uri(None, env_name=None, flag="--target-uri") == UNIT_TEST_URI
    )
    assert resolve_uri(None, env_name="dev", flag="--target-uri").startswith(
        "azure://http://127.0.0.1"
    )


def test_resolve_uri_reports_the_missing_flag_as_a_usage_error() -> None:
    with pytest.raises(click.UsageError, match="--target-uri is required"):
        resolve_uri(None, env_name=None, flag="--target-uri")

    with pytest.raises(click.UsageError, match="--source-uri is required"):
        resolve_uri(None, env_name="sandbox", flag="--source-uri")


@pytest.mark.parametrize(
    "uri",
    [
        UNIT_TEST_URI,
        "azure://https://account.blob.core.windows.net/data",
        "https://account.blob.core.windows.net/data",
    ],
)
def test_azure_requires_explicit_connection(uri, monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "from-env")
    monkeypatch.setenv("CUSTOM_STORAGE_SECRET", "also-ignored")
    save_config(
        StoredConfig(
            env_name="dev",
            data_uri=UNIT_TEST_URI,
            connection_string_env="CUSTOM_STORAGE_SECRET",
        )
    )
    with pytest.raises(
        click.UsageError, match="--azure-storage-connection-string"
    ):
        resolve_connection(None, uri)
    with pytest.raises(
        click.UsageError, match="--azure-storage-connection-string"
    ):
        resolve_connection("  ", "./local", uri)
    assert resolve_connection("explicit", "./local", uri) == "explicit"


@pytest.mark.parametrize("uri", ["./cache", "file:///tmp/cache", r"D:\data"])
def test_local_needs_no_connection(uri, monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "from-env")
    assert resolve_connection(None, uri) is None


def test_cli_options_do_not_read_environment_variables(monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "from-env")
    monkeypatch.setenv("OPENAI_API_KEY", "from-env")
    monkeypatch.setenv("OPENAI_MODEL", "from-env")
    monkeypatch.setenv("XTRA_ENV", "dev")
    monkeypatch.setenv("XTRA_BASELINE_URI", UNIT_TEST_URI)

    @click.command()
    @storage_connection_options()
    @openai_options(strategies=("openai", "naive"))
    @env_option()
    @baseline_uri_option()
    def cmd(
        azure_storage_connection_string,
        strategy,
        openai_api_key,
        openai_model,
        openai_timeout,
        env_name,
        baseline_uri,
    ):
        click.echo(
            str(
                (
                    azure_storage_connection_string,
                    openai_api_key,
                    openai_model,
                    env_name,
                    baseline_uri,
                )
            )
        )
        openai_reader(strategy, openai_api_key, openai_model, openai_timeout)

    result = CliRunner().invoke(cmd, ["--with-naive"])
    assert result.exit_code == 0
    assert result.output.strip() == "(None, None, None, None, None)"
    result = CliRunner().invoke(cmd, ["--with-openai"])
    assert result.exit_code == 2
    assert "--with-openai requires --openai-api-key" in result.output


def test_resolve_baseline_prefers_the_flag_and_reports_a_missing_one() -> None:
    assert (
        resolve_baseline(
            "azure://https://a.blob.core.windows.net/g", env_name="test"
        )
        == "azure://https://a.blob.core.windows.net/g"
    )
    with pytest.raises(click.UsageError, match="--baseline-uri is required"):
        resolve_baseline(None, env_name="test")


@pytest.mark.parametrize(
    "args",
    [
        [
            "catalog",
            "crawl",
            "--with-playwright",
            "--url",
            "https://example.edu",
            "--target-uri",
            UNIT_TEST_URI,
        ],
        [
            "catalog",
            "crawl",
            "status",
            "--url",
            "https://example.edu",
            "--run-id",
            "2026-09-17T14-20-01Z",
            "--target-uri",
            UNIT_TEST_URI,
        ],
        ["catalog", "clean", "--with-site-chrome-removal"],
        ["catalog", "markdown"],
        ["catalog", "image"],
        ["catalog", "discover", "--with-naive"],
        ["catalog", "extract", "--with-naive", "--class", "ceterms:Course"],
    ],
)
def test_azure_cli_commands_require_connection(args, tmp_path, monkeypatch):
    from xtra.cli import cli

    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "must-not-be-used")
    if args[1] != "crawl":
        args = [
            *args,
            "--catalog-id",
            "catalog-example-edu",
            "--crawl-run-id",
            "2026-09-17T14-20-01Z",
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            UNIT_TEST_URI,
        ]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 2, result.output + str(result.exception)
    assert "--azure-storage-connection-string is required" in result.output
