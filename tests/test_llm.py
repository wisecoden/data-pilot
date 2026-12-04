from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
from openrouter import OpenRouter

from src.llm import (
    TOOLS,
    ask_openrouter,
    build_data_context,
    build_prompt,
    execute_tool,
    run_agent,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "cliente_id": "CLI-001",
                "cidade": "São Paulo",
                "categoria": "Móveis",
                "quantidade": 2,
                "receita": 300.00,
                "status": "concluido",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0002",
                "cliente_id": "CLI-002",
                "cidade": "Recife",
                "categoria": "Acessórios",
                "quantidade": 1,
                "receita": 150.00,
                "status": "cancelado",
                "mes": "2025-02",
            },
        ]
    )


def test_tools_definitions_have_valid_function_names() -> None:
    expected_names = {
        "sales_summary",
        "monthly_revenue",
        "cancellation_rate",
        "category_summary",
        "top_cities",
    }
    actual_names = {tool["function"]["name"] for tool in TOOLS}
    assert actual_names == expected_names


def test_execute_tool_returns_clean_keys_and_values() -> None:
    df = _sample_df()

    summary = execute_tool("sales_summary", df)
    assert summary == {
        "completed_orders": 1,
        "total_revenue": 300.0,
        "total_orders": 1,
        "products_sold": 2,
        "unique_clients": 1,
        "average_ticket_value": 300.0,
        "average_revenue_per_client": 300.0,
        "cancellation_rate": 50.0,
    }

    cities = execute_tool("top_cities", df)
    assert cities == {"top_cities": [{"cidade": "São Paulo", "receita": 300.0}]}

    monthly = execute_tool("monthly_revenue", df)
    assert monthly == {"monthly_revenue": [{"mes": "2025-02", "receita": 300.0}]}

    cancel = execute_tool("cancellation_rate", df)
    assert cancel == {"cancellation_rate": 50.0}

    categories = execute_tool("category_summary", df)
    assert "categories" in categories
    assert len(cast(list[object], categories["categories"])) == 2

    unknown = execute_tool("inexistente", df)
    assert "error" in unknown


def test_build_data_context_and_prompt() -> None:
    df = _sample_df()
    ctx = build_data_context(df)

    assert ctx["products_sold"] == 2
    assert ctx["average_ticket_value"] == 300.0
    assert ctx["cancellation_rate"] == 50.0
    assert "monthly_revenue" in ctx
    assert "categories" in ctx

    prompt = build_prompt("Qual a receita?", ctx)
    assert "Qual a receita?" in prompt
    assert '"total_revenue": 300.0' in prompt


class _FakeAssistantMessage:
    def __init__(
        self,
        content: str | None = None,
        tool_calls: list[Any] | None = None,
    ) -> None:
        self.role = "assistant"
        self.content = content
        self.tool_calls = tool_calls

    def model_dump(self, exclude_none: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls is not None:
            data["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in self.tool_calls
            ]
        if exclude_none:
            return {k: v for k, v in data.items() if v is not None}
        return data


def test_run_agent_executes_tool_calls_and_preserves_history() -> None:
    recorded_calls: list[list[dict[str, Any]]] = []

    tool_call = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name="sales_summary", arguments=""),
    )
    responses = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=_FakeAssistantMessage(content=None, tool_calls=[tool_call])
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=_FakeAssistantMessage(
                        content="A receita concluída foi de R$ 300,00."
                    )
                )
            ]
        ),
    ]

    def _fake_send(**kwargs: Any) -> Any:
        recorded_calls.append(list(kwargs["messages"]))
        return responses.pop(0)

    fake_client = cast(
        OpenRouter, SimpleNamespace(chat=SimpleNamespace(send=_fake_send))
    )
    history = [
        {"role": "user", "content": "Olá"},
        {"role": "assistant", "content": "Oi! Como posso ajudar?"},
    ]

    answer = run_agent(
        fake_client,
        "Qual foi a receita total?",
        _sample_df(),
        history=history,
    )

    assert answer == "A receita concluída foi de R$ 300,00."
    assert len(recorded_calls) == 2

    second_round_messages = recorded_calls[1]
    roles = [m["role"] for m in second_round_messages]
    assert roles == ["system", "user", "assistant", "user", "assistant", "tool"]

    tool_payload = json.loads(second_round_messages[-1]["content"])
    assert tool_payload["total_revenue"] == 300.0


def test_ask_openrouter_without_api_key_returns_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.llm.load_dotenv", lambda **_kwargs: False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    msg = ask_openrouter("Qual a receita?", _sample_df())
    assert "OPENROUTER_API_KEY" in msg


def test_ask_openrouter_falls_back_when_model_lacks_tool_support(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.llm.load_dotenv", lambda **_kwargs: False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    class _FakeOpenRouterContext:
        def __init__(self, api_key: str) -> None:
            self.api_key = api_key
            self.chat = SimpleNamespace(send=self._send)

        def __enter__(self) -> _FakeOpenRouterContext:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def _send(self, **kwargs: Any) -> Any:
            if "tools" in kwargs:
                raise RuntimeError("No endpoints found that support tool use")
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=_FakeAssistantMessage(
                            content="Resposta via fallback de contexto."
                        )
                    )
                ]
            )

    monkeypatch.setattr("src.llm.OpenRouter", _FakeOpenRouterContext)

    answer = ask_openrouter("Resumo das vendas", _sample_df())
    assert answer == "Resposta via fallback de contexto."
