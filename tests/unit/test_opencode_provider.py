"""Тесты OpenCode Zen провайдера и композитного маршрутизатора.

Проверенные эмпирически ограничения Zen (curl), которые зафиксированы здесь:
- базовый URL `https://opencode.ai/zen/v1`;
- эндпоинта эмбеддингов нет (`/embeddings` → 404), поэтому `embed` живёт
  в композитном клиенте и всегда идёт в Ollama;
- ошибки приходят JSON-ом и превращаются в понятный `RuntimeError`
  (402 — нет средств, 403 — free-tier, 401 — ключ).
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from src.features.chat.providers.composite import CompositeLLMClient
from src.features.chat.providers.opencode import OpenCodeClient


def _settings(**overrides):
    base = {
        "opencode_key": "oc_sk_test",
        "opencode_url": "https://opencode.ai/zen/v1",
        "opencode_model": "space-bunny-free",
        "opencode_timeout_sec": 30.0,
        "opencode_reasoning_effort": "low",
        "llm_structured_output": False,
        "langsmith_tracing": False,
        "langsmith_project": "tech-interview-agent",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _resp(status: int = 200, body=None, text: str | None = None, json_raises: bool = False):
    if body is None:
        body = {"choices": [{"message": {"content": "ok"}}]}

    def _json():
        if json_raises:
            raise ValueError("Expecting value: line 1 column 1 (char 0)")
        return body

    return SimpleNamespace(
        status_code=status,
        json=_json,
        text=text if text is not None else json.dumps(body),
        raise_for_status=lambda: None,
    )


# --- Конструкция --------------------------------------------------------------


class TestConstruction:
    def test_base_url_trailing_slash_stripped(self) -> None:
        client = OpenCodeClient(_settings(opencode_url="https://opencode.ai/zen/v1/"))
        assert client._base_url == "https://opencode.ai/zen/v1"

    def test_authorization_header_set(self) -> None:
        client = OpenCodeClient(_settings(opencode_key="oc_sk_abc"))
        assert client._http.headers["Authorization"] == "Bearer oc_sk_abc"

    def test_no_auth_header_when_key_empty(self) -> None:
        client = OpenCodeClient(_settings(opencode_key=""))
        assert "Authorization" not in client._http.headers

    def test_embed_is_not_implemented(self) -> None:
        """У Zen нет эндпоинта эмбеддингов — клиент не должен егоpretend'ить."""
        assert not hasattr(OpenCodeClient, "embed")


# --- ping ----------------------------------------------------------------------


class TestPing:
    def test_ping_true_on_200(self, monkeypatch) -> None:
        client = OpenCodeClient(_settings())
        monkeypatch.setattr(client._http, "get", AsyncMock(return_value=_resp(200, {"data": []})))
        assert asyncio.run(client.ping()) is True

    def test_ping_false_on_error(self, monkeypatch) -> None:
        client = OpenCodeClient(_settings())
        monkeypatch.setattr(client._http, "get", AsyncMock(side_effect=RuntimeError("boom")))
        assert asyncio.run(client.ping()) is False


# --- generate ------------------------------------------------------------------


class _FakeChatModel:
    def __init__(self, content: str = "ok") -> None:
        self._content = content
        self.invocations: list[list] = []

    async def ainvoke(self, messages):
        self.invocations.append(messages)
        return SimpleNamespace(content=self._content)


class TestGenerate:
    def _client(self, monkeypatch, content: str = "ok"):
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)
        client = OpenCodeClient(_settings())
        fake = _FakeChatModel(content)
        calls: list[tuple] = []

        def _get_model(temperature=None, max_tokens=None):
            calls.append((temperature, max_tokens))
            return fake

        monkeypatch.setattr(client, "_get_model", _get_model)
        return client, fake, calls

    def test_returns_content(self, monkeypatch) -> None:
        client, _, _ = self._client(monkeypatch)
        out = asyncio.run(client.generate([{"role": "user", "content": "hi"}]))
        assert out == "ok"

    def test_forwards_sampling_params(self, monkeypatch) -> None:
        client, _, calls = self._client(monkeypatch)
        asyncio.run(
            client.generate(
                [{"role": "user", "content": "hi"}], temperature=0.7, max_tokens=256
            )
        )
        assert calls == [(0.7, 256)]

    def test_converts_roles_to_langchain_messages(self, monkeypatch) -> None:
        from langchain_core.messages import HumanMessage, SystemMessage

        client, fake, _ = self._client(monkeypatch)
        asyncio.run(
            client.generate(
                [
                    {"role": "system", "content": "s"},
                    {"role": "user", "content": "u"},
                ]
            )
        )
        sent = fake.invocations[0]
        assert isinstance(sent[0], SystemMessage)
        assert isinstance(sent[1], HumanMessage)

    def test_empty_content_is_actionable_not_silent(self, monkeypatch) -> None:
        client, _, _ = self._client(monkeypatch, content="")
        with pytest.raises(RuntimeError, match="пустой ответ"):
            asyncio.run(client.generate([{"role": "user", "content": "hi"}], max_tokens=256))

    def test_whitespace_content_is_actionable(self, monkeypatch) -> None:
        client, _, _ = self._client(monkeypatch, content="   ")
        with pytest.raises(RuntimeError, match="пустой ответ"):
            asyncio.run(client.generate([{"role": "user", "content": "hi"}]))

    def test_reasoning_rejection_retries_without_param(self, monkeypatch) -> None:
        """Модель, отвергшая reasoning_effort, повторяется без параметра."""
        client = OpenCodeClient(_settings(opencode_reasoning_effort="low"))
        reasoning_flags: list[str] = []

        class FlakyModel:
            def __init__(self, reasoning: str) -> None:
                self._reasoning = reasoning

            async def ainvoke(self, messages):
                if self._reasoning:
                    raise RuntimeError("400 invalid reasoning_effort value")
                return SimpleNamespace(content="ok")

        def _get_model(temperature=None, max_tokens=None):
            reasoning_flags.append(client._reasoning_effort)
            return FlakyModel(client._reasoning_effort)

        monkeypatch.setattr(client, "_get_model", _get_model)
        out = asyncio.run(client.generate([{"role": "user", "content": "hi"}]))
        assert out == "ok"
        assert reasoning_flags == ["low", ""]

    def test_tracing_context_used(self, monkeypatch) -> None:
        monkeypatch.setenv("LANGSMITH_API_KEY", "sk-test")
        monkeypatch.setenv("LANGSMITH_TRACING", "false")
        client = OpenCodeClient(_settings(langsmith_tracing=True))
        monkeypatch.setattr(client, "_get_model", lambda *a, **k: _FakeChatModel("ok"))
        with patch("langsmith.tracing_context") as mock_trace:
            mock_trace.return_value.__enter__ = lambda s: s
            mock_trace.return_value.__exit__ = lambda s, *exc: None
            asyncio.run(client.generate(
                [{"role": "user", "content": "hi"}],
                metadata={"feature": "chat"}, tags=["answer"],
            ))
            assert mock_trace.called


class TestModelConstruction:
    """Проверки того, как из настроек собирается ChatOpenAI-клиент."""

    def _capture(self, monkeypatch):
        captured: dict = {}

        class FakeChat:
            def __init__(self, **kwargs):
                captured.update(kwargs)

        monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChat)
        return captured

    def test_model_kwargs(self, monkeypatch) -> None:
        captured = self._capture(monkeypatch)
        OpenCodeClient(_settings())._get_model(0.7, 256)
        assert captured["model"] == "space-bunny-free"
        assert captured["base_url"] == "https://opencode.ai/zen/v1"
        assert captured["api_key"] == "oc_sk_test"
        assert captured["temperature"] == 0.7
        assert captured["model_kwargs"]["max_tokens"] == 1024
        assert captured["reasoning_effort"] == "low"

    def test_large_max_tokens_not_clamped_down(self, monkeypatch) -> None:
        captured = self._capture(monkeypatch)
        OpenCodeClient(_settings())._get_model(None, 4096)
        assert captured["model_kwargs"]["max_tokens"] == 4096

    def test_no_optional_keys_without_kwargs(self, monkeypatch) -> None:
        captured = self._capture(monkeypatch)
        OpenCodeClient(_settings())._get_model(None, None)
        assert "temperature" not in captured
        assert captured["model_kwargs"]["max_tokens"] == 1024

    def test_reasoning_effort_omitted_when_blank(self, monkeypatch) -> None:
        captured = self._capture(monkeypatch)
        OpenCodeClient(_settings(opencode_reasoning_effort=""))._get_model(None, None)
        assert "reasoning_effort" not in captured

    def test_model_cached_by_sampling_params(self, monkeypatch) -> None:
        created: list[dict] = []

        class FakeChat:
            def __init__(self, **kwargs):
                created.append(kwargs)

        monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChat)
        client = OpenCodeClient(_settings())
        first = client._get_model(0.7, 256)
        second = client._get_model(0.7, 256)
        third = client._get_model(0.2, 256)
        assert first is second
        assert first is not third
        assert len(created) == 2


# --- generate_structured -------------------------------------------------------


class _FakeChain:
    def __init__(self, result):
        self._result = result

    async def ainvoke(self, messages):
        return self._result


class _StructuredModel:
    def __init__(self, chain):
        self._chain = chain
        self.schema = None
        self.method = None

    def with_structured_output(self, schema, method=None):
        self.schema = schema
        self.method = method
        return self._chain


class TestGenerateStructured:
    def _client(self, monkeypatch, chain):
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)
        client = OpenCodeClient(_settings())
        model = _StructuredModel(chain)
        monkeypatch.setattr(client, "_get_model", lambda *a, **k: model)
        return client, model

    def test_returns_model_on_success(self, monkeypatch) -> None:
        expected = SimpleNamespace(score_percent=90)
        client, model = self._client(monkeypatch, _FakeChain(expected))
        out = asyncio.run(client.generate_structured(
            [{"role": "user", "content": "u"}], schema=object(), tags=["scoring"],
        ))
        assert out is expected
        assert model.method == "json_schema"

    def test_returns_none_on_failure(self, monkeypatch) -> None:
        class Broken:
            async def ainvoke(self, messages):
                raise RuntimeError("no model")

        client, _ = self._client(monkeypatch, Broken())
        assert asyncio.run(client.generate_structured(
            [{"role": "user", "content": "u"}], schema=object(),
        )) is None

    def test_chain_cached_by_schema(self, monkeypatch) -> None:
        schema = object()
        count = 0

        class CountingModel:
            def with_structured_output(self, schema, method=None):
                nonlocal count
                count += 1
                return _FakeChain(None)

        client = OpenCodeClient(_settings())
        monkeypatch.setattr(client, "_get_model", lambda *a, **k: CountingModel())
        for _ in range(2):
            asyncio.run(client.generate_structured(
                [{"role": "user", "content": "u"}], schema=schema,
            ))
        assert count == 1


# --- CompositeLLMClient --------------------------------------------------------


class _FakeLLM:
    def __init__(self):
        self.generate_calls = []
        self.structured_calls = []
        self.embed_calls = []
        self.closed = False
        self.ping_result = True

    async def ping(self):
        return self.ping_result

    async def generate(self, messages, **kwargs):
        self.generate_calls.append({"messages": messages, "kwargs": kwargs})
        return "gen"

    async def generate_structured(self, messages, *, schema, **kwargs):
        self.structured_calls.append({"schema": schema, "kwargs": kwargs})
        return "structured"

    async def embed(self, texts):
        self.embed_calls.append(list(texts))
        return [[0.1]]

    async def close(self):
        self.closed = True


class TestComposite:
    def test_routes_generate_to_llm(self) -> None:
        llm, emb = _FakeLLM(), _FakeLLM()
        c = CompositeLLMClient(llm, emb)
        assert asyncio.run(c.generate([{"role": "user", "content": "hi"}], tags=["answer"])) == "gen"
        assert len(llm.generate_calls) == 1
        assert llm.generate_calls[0]["kwargs"]["tags"] == ["answer"]
        assert emb.generate_calls == []

    def test_routes_structured_to_llm(self) -> None:
        llm, emb = _FakeLLM(), _FakeLLM()
        c = CompositeLLMClient(llm, emb)
        assert asyncio.run(c.generate_structured([], schema=object())) == "structured"
        assert len(llm.structured_calls) == 1

    def test_routes_embed_to_embedder_not_llm(self) -> None:
        """Ключевая проверка: эмбеддинги уходят в Ollama, а не в Zen."""
        llm, emb = _FakeLLM(), _FakeLLM()
        c = CompositeLLMClient(llm, emb)
        assert asyncio.run(c.embed(["текст"])) == [[0.1]]
        assert emb.embed_calls == [["текст"]]
        assert llm.embed_calls == []

    def test_ping_uses_llm(self) -> None:
        llm, emb = _FakeLLM(), _FakeLLM()
        llm.ping_result = False
        assert asyncio.run(CompositeLLMClient(llm, emb).ping()) is False

    def test_close_closes_both_when_distinct(self) -> None:
        llm, emb = _FakeLLM(), _FakeLLM()
        asyncio.run(CompositeLLMClient(llm, emb).close())
        assert llm.closed and emb.closed

    def test_close_does_not_double_close_same_instance(self) -> None:
        shared = _FakeLLM()
        asyncio.run(CompositeLLMClient(shared, shared).close())
        assert shared.closed


# --- close ---------------------------------------------------------------------


class TestClose:
    def test_close_calls_aclose(self) -> None:
        client = OpenCodeClient(_settings())
        with patch.object(client._http, "aclose", new_callable=AsyncMock) as mock_close:
            asyncio.run(client.close())
            mock_close.assert_awaited_once()