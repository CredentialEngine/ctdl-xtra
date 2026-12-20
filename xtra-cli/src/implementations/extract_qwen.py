"""The `qwen` strategy: a course's requisites read by the fine-tuned requisite model, as structured profiles.

The model (Qwen2.5-3B-Instruct + LoRA, served as a Q8_0 GGUF by llama.cpp) reads a course block's requisite lines
and writes one expression, e.g. `prerequisite: PHYS 2114 OR [permission of instructor]; coPrerequisite: MATH 2924`.
The copied parser (implementations.requires_model) turns it into the project's JSON: up to six requisite properties
(prerequisite, corequisite, coPrerequisite, requires, recommends, entryCondition), each a ConditionProfile with
targetLearningOpportunity, condition, alternativeCondition, requiredNumber and description.

The request is the one the model was trained and evaluated with: its system prompt, the course's normalized
requisite lines, greedy decoding. --qwen-url picks where it runs:

  http(s)://host:port     an OpenAI-compatible chat server, e.g. a local `llama-server -m model.gguf --jinja`
  sagemaker://<endpoint>  a SageMaker endpoint serving the same model, called with the caller's AWS credentials
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from implementations.extract_run import ExtractionError, Extractor, Reading
from implementations.requires_model.block_text import text_of
from implementations.requires_model.normalize import model_input
from implementations.requires_model.prompt_format import SYSTEM_PROMPT
from implementations.requires_model.requisite_expr import (
    ExpressionError,
    parse_expression,
)

STRATEGY = "qwen"
MODEL = "qwen2.5-3b-instruct-coreq-wording-q8_0"
PROJECT_COMMIT = "f43f317"
# sha256 of requires_model.prompt_format.SYSTEM_PROMPT as trained; a test fails if the copy changes.
PROMPT_SHA256 = (
    "757c5118e0d1d9cf310035d58f5ce8e82c39c7edce2b0bfb290e6416d6df1db2"
)
SAGEMAKER = "sagemaker://"
MAX_TOKENS = 512  # the project's trainer.MAX_NEW_TOKENS


@dataclass(frozen=True)
class QwenReader:
    """Sends one chat request to wherever the model runs and returns its answer."""

    url: str
    send: Callable[[dict[str, Any]], dict[str, Any]] = field(
        repr=False, compare=False
    )
    transport: str = "http"
    model: str = MODEL

    def complete(self, messages: list[dict[str, str]]) -> str:
        body = {
            "messages": messages,
            "temperature": 0,
            "max_tokens": MAX_TOKENS,
        }
        return self.send(body)["choices"][0]["message"]["content"].strip()


def qwen_client(url: str, timeout: int = 120) -> QwenReader:
    """A QwenReader for an http(s):// server or a sagemaker://<endpoint>."""
    if url.startswith(SAGEMAKER):
        return QwenReader(
            url, _sagemaker_send(url[len(SAGEMAKER) :], timeout), "sagemaker"
        )
    if url.startswith(("http://", "https://")):
        return QwenReader(
            url, _http_send(url.rstrip("/") + "/v1/chat/completions", timeout)
        )
    raise ValueError(
        f"--qwen-url must start with http://, https:// or {SAGEMAKER}: {url}"
    )


def _http_send(
    endpoint: str, timeout: int
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def send(body: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except (urllib.error.URLError, OSError) as exc:
            raise ExtractionError(
                f"The qwen model at {endpoint} did not answer ({exc}). "
                "Is llama-server running with the requisite model?"
            ) from exc

    return send


def _sagemaker_send(
    endpoint_name: str, timeout: int
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise ExtractionError(
            "--qwen-url sagemaker:// needs boto3: uv pip install boto3"
        ) from exc
    client = boto3.client(
        "sagemaker-runtime", config=Config(read_timeout=timeout)
    )

    def send(body: dict[str, Any]) -> dict[str, Any]:
        try:
            response = client.invoke_endpoint(
                EndpointName=endpoint_name,
                ContentType="application/json",
                Body=json.dumps(body),
            )
        except (
            Exception
        ) as exc:  # botocore errors: endpoint down, no credentials, throttled
            raise ExtractionError(
                f"SageMaker endpoint {endpoint_name} did not answer ({exc}). Is the model up?"
            ) from exc
        return json.loads(response["Body"].read())

    return send


def messages_for(block_text: str) -> tuple[str, list[dict[str, str]]]:
    """The model's input for a course block, and the chat messages that carry it."""
    user = model_input(block_text)
    return user, [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def qwen_reader():
    """Bind the qwen strategy to a class, like extract_openai.openai_reader. The context is a QwenReader."""

    def bind(prop, ctdl_class, reader: QwenReader):
        def read(occurrence, page):
            user, messages = messages_for(text_of(occurrence.element))
            answer = reader.complete(messages)
            strategy = f"{STRATEGY}:{reader.model}"
            try:
                value = parse_expression(answer)
            except ExpressionError:
                return Reading(
                    None,
                    f"{user}\n\nanswer: {answer}",
                    strategy,
                    occurrence.css_path,
                    "invalid_answer",
                )
            if not value:  # the model answered `none`
                return Reading(
                    None, user, strategy, occurrence.css_path, "no_candidate"
                )
            return Reading(value, user, strategy, occurrence.css_path)

        return Extractor(
            prop,
            (ctdl_class,),
            read,
            {
                "strategy": STRATEGY,
                "model": reader.model,
                "transport": reader.transport,
                "prompt_sha256": PROMPT_SHA256,
                "project_commit": PROJECT_COMMIT,
            },
            False,
        )

    return bind
