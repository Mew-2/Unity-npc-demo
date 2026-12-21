import asyncio
import copy
import json
from typing import ClassVar

import pytest

import llm

MESSAGES = [
    {"role": "system", "content": "你是鲸鲸。"},
    {"role": "user", "content": "讲个睡前故事"},
]


class _FakeResponse:
    def __init__(self, content):
        self._content = content

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


class _FakeAsyncClient:
    calls: ClassVar[list[dict[str, object]]] = []
    responses: ClassVar[list[str]] = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, headers=None, json=None):
        self.__class__.calls.append(
            {
                "url": url,
                "headers": dict(headers or {}),
                "json": copy.deepcopy(json),
            }
        )
        return _FakeResponse(self.__class__.responses.pop(0))


@pytest.fixture
def fake_client(monkeypatch):
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.responses = []
    monkeypatch.setattr(llm.httpx, "AsyncClient", _FakeAsyncClient)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    return _FakeAsyncClient


def test_retry_resends_original_messages_without_parse_error_prompt(fake_client):
    fake_client.responses = [
        "not json",
        json.dumps({"say": "好，鲸鲸讲一个。", "commands": []}, ensure_ascii=False),
    ]

    result = asyncio.run(llm.call_llm(MESSAGES))

    assert result == {"say": "好，鲸鲸讲一个。", "commands": []}
    assert len(fake_client.calls) == 2
    assert fake_client.calls[0]["json"]["messages"] == MESSAGES
    assert fake_client.calls[1]["json"]["messages"] == MESSAGES
    assert fake_client.calls[1]["json"] == fake_client.calls[0]["json"]
    serialized = json.dumps(fake_client.calls[1]["json"], ensure_ascii=False)
    assert "无法解析" not in serialized
    assert "请只返回合法 JSON" not in serialized


def test_two_invalid_outputs_raise_without_modifying_request(fake_client):
    fake_client.responses = ["not json", "still not json"]

    with pytest.raises(llm.LLMError):
        asyncio.run(llm.call_llm(MESSAGES))

    assert len(fake_client.calls) == 2
    assert fake_client.calls[0]["json"]["messages"] == MESSAGES
    assert fake_client.calls[1]["json"]["messages"] == MESSAGES


def test_first_valid_output_does_not_retry(fake_client):
    fake_client.responses = [
        json.dumps({"say": "晚安。", "commands": []}, ensure_ascii=False)
    ]

    result = asyncio.run(llm.call_llm(MESSAGES))

    assert result == {"say": "晚安。", "commands": []}
    assert len(fake_client.calls) == 1
    request = fake_client.calls[0]
    assert request["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer test-key"
    payload = request["json"]
    assert payload["model"] == "deepseek-flash"
    assert payload["temperature"] == 0.7
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"] == MESSAGES
