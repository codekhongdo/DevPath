"""Test AI client `complete_json`: cấu hình, retry, parse/validate, không lộ secret."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.ai.client import complete_json, resolve_llm_config
from app.ai.errors import LlmCallError, LlmNotConfigured
from app.config import Settings

SECRET = "sk-super-secret-key-123"


class SampleOut(BaseModel):
    answer: str
    score: int


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "llm_base_url": "https://llm.example/v1",
        "llm_api_key": SECRET,
        "llm_model": "main-model",
    }
    values.update(overrides)
    # _env_file=None: test không đọc file .env thật.
    return Settings(_env_file=None, **values)


def empty_settings() -> Settings:
    # Ghi đè rõ None để không dính biến môi trường OS (LLM_*) khi chạy test.
    return Settings(
        _env_file=None,
        llm_base_url=None,
        llm_api_key=None,
        llm_model=None,
    )


def chat_response(content: str, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code,
        json={
            "choices": [
                {"message": {"role": "assistant", "content": content}}
            ]
        },
    )


def handler_returning(responses: list[httpx.Response | Exception]):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        item = responses[min(len(calls) - 1, len(responses) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    return handler, calls


def run_complete_json(responses, **kwargs: Any):
    handler, calls = handler_returning(responses)
    result = complete_json(
        "Trả JSON {answer, score}",
        SampleOut,
        system="Bạn là trợ lý chấm bài.",
        settings=make_settings(),
        transport=httpx.MockTransport(handler),
        **kwargs,
    )
    return result, calls


def test_missing_all_env_reports_variable_names_without_values():
    with pytest.raises(LlmNotConfigured) as exc_info:
        resolve_llm_config(empty_settings())

    err = exc_info.value
    assert err.code == "llm_not_configured"
    assert err.status_code == 503
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        assert name in err.message
    assert SECRET not in err.message


def test_missing_one_env_only_lists_missing_name():
    settings = make_settings(llm_api_key="  ")
    with pytest.raises(LlmNotConfigured) as exc_info:
        resolve_llm_config(settings)

    message = exc_info.value.message
    assert "LLM_API_KEY" in message
    assert "LLM_BASE_URL" not in message
    assert "LLM_MODEL" not in message
    assert exc_info.value.detail == {"missing_env": ["LLM_API_KEY"]}


def test_invalid_base_url_scheme_is_reported_as_config_error():
    with pytest.raises(LlmNotConfigured) as exc_info:
        resolve_llm_config(make_settings(llm_base_url="localhost:11434/v1"))

    err = exc_info.value
    assert err.code == "llm_not_configured"
    assert "LLM_BASE_URL" in err.message
    assert "http://" in err.message and "https://" in err.message
    assert SECRET not in err.message
    assert err.detail == {"invalid_env": ["LLM_BASE_URL"]}


def test_success_first_call_sends_openai_compatible_request():
    result, calls = run_complete_json(
        [chat_response(json.dumps({"answer": "42", "score": 3}))]
    )

    assert result.data == SampleOut(answer="42", score=3)
    assert result.model == "main-model"
    assert len(calls) == 1
    request = calls[0]
    assert str(request.url) == "https://llm.example/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {SECRET}"
    assert request.headers["Content-Type"] == "application/json"
    body = json.loads(request.content)
    assert body["model"] == "main-model"
    assert body["messages"][0] == {
        "role": "system",
        "content": "Bạn là trợ lý chấm bài.",
    }
    assert body["messages"][1]["role"] == "user"


def test_model_override_and_prompt_version_are_returned():
    result, calls = run_complete_json(
        [chat_response('{"answer": "ok", "score": 1}')],
        model="small-model",
        prompt_version="prove_tasks.v1",
    )

    assert result.model == "small-model"
    assert result.prompt_version == "prove_tasks.v1"
    assert json.loads(calls[0].content)["model"] == "small-model"


def test_accepts_json_wrapped_in_code_fence():
    content = '```json\n{"answer": "có", "score": 2}\n```'
    result, calls = run_complete_json([chat_response(content)])

    assert result.data == SampleOut(answer="có", score=2)
    assert len(calls) == 1


def test_retries_once_on_http_500_then_succeeds():
    result, calls = run_complete_json(
        [
            httpx.Response(500, json={"error": "boom"}),
            chat_response('{"answer": "ok", "score": 2}'),
        ]
    )

    assert result.data.answer == "ok"
    assert len(calls) == 2


def test_retries_once_on_timeout_then_succeeds():
    result, calls = run_complete_json(
        [
            httpx.ReadTimeout("slow"),
            chat_response('{"answer": "ok", "score": 1}'),
        ]
    )

    assert result.data.score == 1
    assert len(calls) == 2


def test_retries_once_on_invalid_json_then_succeeds():
    result, calls = run_complete_json(
        [
            chat_response("không phải json"),
            chat_response('{"answer": "ok", "score": 1}'),
        ]
    )

    assert result.data.answer == "ok"
    assert len(calls) == 2


def test_retries_once_on_schema_mismatch_then_succeeds():
    result, calls = run_complete_json(
        [
            chat_response('{"answer": "ok"}'),
            chat_response('{"answer": "ok", "score": 5}'),
        ]
    )

    assert result.data.score == 5
    assert len(calls) == 2


def test_fails_after_exactly_two_attempts_on_invalid_output():
    handler, calls = handler_returning([chat_response("không phải json")])
    with pytest.raises(LlmCallError) as exc_info:
        complete_json(
            "prompt",
            SampleOut,
            settings=make_settings(),
            transport=httpx.MockTransport(handler),
        )

    assert len(calls) == 2
    err = exc_info.value
    assert err.code == "ai_error"
    assert err.status_code == 502
    assert SECRET not in err.message
    assert "không phải json" not in err.message


def test_http_401_does_not_retry_and_does_not_leak_secret():
    handler, calls = handler_returning(
        [httpx.Response(401, json={"error": f"bad key {SECRET}"})]
    )
    with pytest.raises(LlmCallError) as exc_info:
        complete_json(
            "prompt",
            SampleOut,
            settings=make_settings(),
            transport=httpx.MockTransport(handler),
        )

    assert len(calls) == 1
    err = exc_info.value
    assert "401" in err.message
    assert "LLM_API_KEY" in err.message
    assert SECRET not in err.message
    assert SECRET not in json.dumps(err.detail or {}, ensure_ascii=False)


def test_retries_once_when_choices_missing_or_content_empty():
    handler, calls = handler_returning(
        [
            httpx.Response(200, json={"choices": []}),
            httpx.Response(200, json={"choices": [{"message": {"content": ""}}]}),
        ]
    )
    with pytest.raises(LlmCallError):
        complete_json(
            "prompt",
            SampleOut,
            settings=make_settings(),
            transport=httpx.MockTransport(handler),
        )

    assert len(calls) == 2


def test_retries_once_when_response_body_is_html():
    content = '{"answer": "ok", "score": 2}'
    handler, calls = handler_returning(
        [
            httpx.Response(200, text="<html>bad gateway</html>"),
            chat_response(content),
        ]
    )
    result = complete_json(
        "prompt",
        SampleOut,
        settings=make_settings(),
        transport=httpx.MockTransport(handler),
    )

    assert result.data.score == 2
    assert len(calls) == 2


def test_decodes_json_surrounded_by_leading_and_trailing_text():
    content = 'Đây là kết quả: {"answer": "ok", "score": 4} (xong [1])'
    result, calls = run_complete_json([chat_response(content)])

    assert result.data == SampleOut(answer="ok", score=4)
    assert len(calls) == 1


def test_network_error_retries_once_and_final_error_hides_secret():
    handler, calls = handler_returning([httpx.ConnectError("refused")])
    with pytest.raises(LlmCallError) as exc_info:
        complete_json(
            "prompt",
            SampleOut,
            settings=make_settings(),
            transport=httpx.MockTransport(handler),
        )

    assert len(calls) == 2
    assert SECRET not in exc_info.value.message
