"""Shared Click options. Mirrors ceops/src/ceops/click.py for storage and limits."""

from __future__ import annotations

import re

import click

from common.clock import new_run_id, run_id_for_path
from common.storage_uri import normalize_storage_uri
from xtra.config.context import (
    resolve_baseline_uri,
    resolve_data_uri,
)
from xtra.config.environments import ENV_NAMES
from xtra.config.settings import ConfigNotFoundError

POSITIVE_INT = click.IntRange(min=1)

DEFAULT_MIN_INTERVAL_SECONDS = 180.0
MIN_INTERVAL_FLOOR_SECONDS = 10.0
DEFAULT_MAX_INTERVAL_SECONDS = 3600.0
DEFAULT_MAX_RETRIES = 5


def non_empty_string(ctx, param, value):
    if value is None:
        return value
    normalized = value.strip()
    if not normalized:
        raise click.BadParameter("Value cannot be empty")
    return normalized


# A run id passed in names a folder, so it is one path segment.
_RUN_FOLDER_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def run_folder_name(ctx, param, value):
    """A run id as its folder name, or None when none is passed.

    A timestamp typed with colons gets hyphens, as every run folder has.
    """
    if value is None:
        return None
    name = run_id_for_path(value.strip())
    if not _RUN_FOLDER_RE.fullmatch(name):
        raise click.BadParameter(
            f"{value!r} can't name a folder. Use letters, digits, '.', '_' "
            "and '-', starting with a letter or digit."
        )
    return name


def new_run_folder_name(ctx, param, value):
    """The same, and a new run named for now when none is passed."""
    return run_folder_name(ctx, param, value) or new_run_id()


def blank_as_unset(ctx, param, value):
    if value is None:
        return value
    normalized = value.strip()
    if not normalized:
        return None
    return normalized


def non_empty_strings(ctx, param, value):
    """The same, for a repeatable option, which arrives as a tuple."""
    if not value:
        return ()
    return tuple(
        non_empty_string(ctx, param, item) for item in value if item is not None
    )


def strategy_options(*names: str):
    """Mutually exclusive --with-<strategy> flags sharing dest `strategy`."""

    def decorator(func):
        for name in reversed(names):
            func = click.option(
                f"--with-{name}",
                "strategy",
                flag_value=name,
                help=f"Run this command with the {name} strategy.",
            )(func)
        return func

    return decorator


def require_strategy(strategy: str | None, *, example: str) -> str:
    if strategy:
        return strategy
    raise click.UsageError(f"Specify a strategy, for example {example}.")


def storage_connection_options():
    def decorator(func):
        return click.option(
            "--azure-storage-connection-string",
            required=False,
            help=(
                "Required when a source or target URI uses Azure. "
                "UseDevelopmentStorage=true for the Azurite emulator."
            ),
        )(func)

    return decorator


def env_option():
    return click.option(
        "--env",
        "env_name",
        type=click.Choice(ENV_NAMES, case_sensitive=False),
        default=None,
        help=(
            "Environment to read and write, overriding the one saved by "
            "'xtra environment set'. Ignored when a URI is given explicitly."
        ),
    )


def target_uri_option():
    return click.option(
        "--target-uri",
        required=False,
        callback=non_empty_string,
        help=(
            "Where to write this run. Not a pack folder and not a zip. "
            "Defaults to the active environment's data URI. Examples:\n"
            "  azure://https://account.blob.core.windows.net/xtra\n"
            "  https://account.blob.core.windows.net/xtra\n"
            "  azure://http://127.0.0.1:10000/devstoreaccount1/xtra\n"
            "  file:///tmp/xtra\n"
            "  ./.cache"
        ),
    )


def source_uri_option():
    return click.option(
        "--source-uri",
        required=False,
        callback=non_empty_string,
        help=(
            "Where to read the previous stage. Same URI schemes and same "
            "environment default as --target-uri."
        ),
    )


def baseline_uri_option():
    return click.option(
        "--baseline-uri",
        required=False,
        callback=non_empty_string,
        help=(
            "Where the baseline files to score against live. Same URI "
            "schemes as --target-uri. Defaults to the active environment's "
            "baseline URI."
        ),
    )


def resolve_uri(
    explicit: str | None, *, env_name: str | None, flag: str
) -> str:
    """Storage URI for `flag`, falling back to the selected environment."""
    try:
        return resolve_data_uri(explicit, env_name=env_name)
    except ConfigNotFoundError as exc:
        raise click.UsageError(f"{flag} is required. {exc}") from exc


def resolve_baseline(explicit: str | None, *, env_name: str | None) -> str:
    """Baseline-set URI, falling back to the selected environment."""
    try:
        return resolve_baseline_uri(explicit, env_name=env_name)
    except ConfigNotFoundError as exc:
        raise click.UsageError(f"--baseline-uri is required. {exc}") from exc


def resolve_connection(
    explicit: str | None,
    *uris: str,
    flag: str = "--azure-storage-connection-string",
) -> str | None:
    """Require a command argument for Azure; never resolve secrets implicitly."""
    connection = explicit if explicit and explicit.strip() else None
    if connection is None and any(
        normalize_storage_uri(uri).lower().startswith("azure://")
        for uri in uris
    ):
        raise click.UsageError(f"{flag} is required for Azure storage.")
    return connection


MAX_WORKERS = 1


def one_worker_for_now(
    ctx: click.Context, param: click.Parameter, value: int
) -> int:
    if value > MAX_WORKERS:
        raise click.BadParameter(
            f"{value} workers: only {MAX_WORKERS} for now."
        )
    return value


def crawl_pacing_options():
    """How fast a crawl may go and how hard it tries again.

    The minimum interval is both the gap between one worker's GETs and the
    first retry wait; retries double from there up to the maximum.
    """

    def decorator(func):
        options = [
            click.option(
                "--concurrency-limit",
                type=POSITIVE_INT,
                default=1,
                show_default=True,
                callback=one_worker_for_now,
                help=(
                    "Workers, each with its own browser and its own pacing "
                    f"clock. Only {MAX_WORKERS} for now"
                ),
            ),
            click.option(
                "--min-interval-in-seconds",
                type=click.FloatRange(min=MIN_INTERVAL_FLOOR_SECONDS),
                default=DEFAULT_MIN_INTERVAL_SECONDS,
                show_default=True,
                help=(
                    "Smallest gap between one worker's GETs, and the first "
                    "retry wait. Raised to robots.txt Crawl-delay when that "
                    "is larger. Every wait adds a random 0-25% on top, so "
                    "GETs never land on an exact beat."
                ),
            ),
            click.option(
                "--max-interval-in-seconds",
                type=click.FloatRange(min=0),
                default=DEFAULT_MAX_INTERVAL_SECONDS,
                show_default=True,
                help=(
                    "Cap on the exponential backoff between retries. The "
                    "random addition never goes past it."
                ),
            ),
            click.option(
                "--max-retries",
                type=POSITIVE_INT,
                default=DEFAULT_MAX_RETRIES,
                show_default=True,
                help=(
                    "Retries after the first attempt, for network errors, "
                    "timeouts, HTTP 429, HTTP 5xx, and bot-challenge pages "
                    "that were not waited out."
                ),
            ),
        ]
        for option in reversed(options):
            func = option(func)
        return func

    return decorator


def limit_option():
    return click.option(
        "--limit",
        type=POSITIVE_INT,
        required=False,
        help="Stop after this many pages are saved in the run. Use 5 while testing.",
    )


def openai_options(*, strategies=("openai", "deterministic")):
    """Opt-in LLM strategy; the absence of a flag keeps the current path."""

    def decorator(func):
        func = click.option(
            "--openai-timeout",
            type=POSITIVE_INT,
            default=120,
            show_default=True,
            help="OpenAI request timeout in seconds.",
        )(func)
        func = click.option(
            "--openai-model",
            "--model",
            default=None,
            help="OpenAI model supporting structured outputs (default: gpt-5-mini).",
        )(func)
        func = click.option(
            "--openai-api-key",
            "--api-key",
            help="OpenAI API key. Required with --with-openai.",
        )(func)
        return strategy_options(*strategies)(func)

    return decorator


def openai_reader(strategy, openai_api_key, openai_model, openai_timeout):
    """Resolve credentials only for the OpenAI strategy; never store the key."""
    if strategy != "openai":
        return None
    if not openai_api_key or not openai_api_key.strip():
        raise click.UsageError("--with-openai requires --openai-api-key.")
    from implementations.openai_llm import DEFAULT_MODEL, OpenAIReader

    model = openai_model or DEFAULT_MODEL
    if not model.strip():
        raise click.UsageError("--openai-model cannot be empty.")
    return OpenAIReader(openai_api_key.strip(), model.strip(), openai_timeout)


def claude_options():
    """Provider-specific options; only discover and extract expose these."""

    def decorator(func):
        func = click.option(
            "--claude-timeout",
            type=POSITIVE_INT,
            default=120,
            show_default=True,
            help="Claude request timeout in seconds.",
        )(func)
        func = click.option(
            "--claude-model",
            default=None,
            help="Claude model supporting structured outputs (default: claude-haiku-4-5-20251001).",
        )(func)
        return click.option(
            "--claude-api-key",
            help="Anthropic API key. Required with --with-claude.",
        )(func)

    return decorator


def claude_reader(strategy, claude_api_key, claude_model, claude_timeout):
    """Resolve the explicitly supplied credentials for Claude."""
    if strategy != "claude":
        return None
    if not claude_api_key or not claude_api_key.strip():
        raise click.UsageError("--with-claude requires --claude-api-key.")
    from implementations.claude_llm import DEFAULT_MODEL, ClaudeReader

    model = claude_model or DEFAULT_MODEL
    if not model.strip():
        raise click.UsageError("--claude-model cannot be empty.")
    return ClaudeReader(claude_api_key.strip(), model.strip(), claude_timeout)
