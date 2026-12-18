from click.testing import CliRunner

from xtra.cli import cli


def test_markdown_command_help():
    result = CliRunner().invoke(cli, ["catalog", "markdown", "--help"])
    assert result.exit_code == 0
    assert "--crawl-run-id" in result.output
    assert "--source-uri" in result.output
    assert "--target-uri" in result.output
