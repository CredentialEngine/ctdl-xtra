from click.testing import CliRunner

from xtra.cli import cli


def test_clean_command_help():
    result = CliRunner().invoke(cli, ["clean", "crawl", "--help"])
    assert result.exit_code == 0
    assert "--crawl-run-id" in result.output
    assert "--cleaned-run-id" in result.output
    assert "--cleaning-run-id" not in result.output
    assert "--source-uri" in result.output
    assert "--target-uri" in result.output


def test_clean_help_lists_only_effective_filters():
    result = CliRunner().invoke(cli, ["clean", "crawl", "--help"])
    assert result.exit_code == 0
    for name in ("site-chrome-removal", "markdown", "openai"):
        assert f"--with-{name}" in result.output
    for name in (
        "deterministic",
        "asset-removal",
        "landmark-removal",
        "control-removal",
        "empty-container-removal",
    ):
        assert f"--with-{name}" not in result.output


def test_clean_rejects_removed_deterministic_flag():
    result = CliRunner().invoke(cli, ["clean", "crawl", "--with-deterministic"])
    assert result.exit_code != 0
    assert "No such option" in result.output
