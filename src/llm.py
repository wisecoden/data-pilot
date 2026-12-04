from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import cast

import pandas as pd
from dotenv import load_dotenv
from openrouter import OpenRouter, errors
from openrouter.components import (
    ChatFunctionToolFunctionTypedDict,
    ChatMessagesTypedDict,
    ChatResult,
)

from src.metrics import (
    calculate_kpis,
    cancellation_rate,
    completed_orders,
    monthly_revenue,
    top_cities_revenue,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-4o-mini"
DEFAULT_MAX_TOKENS = 800
MAX_TOOL_ROUNDS = 3
MAX_HISTORY_MESSAGES = 10

TOOLS: list[ChatFunctionToolFunctionTypedDict] = [
    {
        "type": "function",
        "function": {
            "name": "sales_summary",
            "description": (
                "Retorna todos os indicadores gerais consolidados das vendas: "
                "receita total, total de pedidos concluídos, itens vendidos, "
                "clientes únicos, ticket médio por pedido, receita média por cliente "
                "e taxa de cancelamento."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "monthly_revenue",
            "description": "Retorna a receita de pedidos concluídos agrupada por mês.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancellation_rate",
            "description": "Retorna a taxa de cancelamento dos pedidos, em percentual.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "category_summary",
            "description": (
                "Retorna os indicadores de vendas agrupados por categoria de produto "
                "(receita total, pedidos, itens vendidos, clientes únicos, ticket médio, "
                "receita média por cliente e taxa de cancelamento)."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "top_cities",
            "description": "Retorna as 5 cidades com maior receita em pedidos concluídos.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def _category_summary(df: pd.DataFrame) -> list[dict[str, object]]:
    """Calcula indicadores resumidos por categoria de produto."""
    if df.empty or "categoria" not in df.columns:
        return []

    rows: list[dict[str, object]] = []
    for category in sorted(df["categoria"].dropna().unique()):
        subset = df[df["categoria"] == category]
        kpis = calculate_kpis(subset)
        rows.append(
            {
                "categoria": str(category),
                "total_revenue": float(kpis["total_revenue"]),
                "total_orders": kpis["total_orders"],
                "products_sold": kpis["products_sold"],
                "unique_clients": kpis["unique_clients"],
                "average_ticket_value": float(kpis["average_ticket_value"]),
                "average_revenue_per_client": float(
                    kpis["average_revenue_per_client"]
                ),
                "cancellation_rate": kpis["cancellation_rate"],
            }
        )
    return rows


def execute_tool(name: str, df: pd.DataFrame) -> dict[str, object]:
    """Executa uma ferramenta analítica sobre o DataFrame de vendas."""

    def _sales_summary() -> dict[str, object]:
        kpis = calculate_kpis(df)
        return {
            "completed_orders": len(completed_orders(df)),
            "total_revenue": float(kpis["total_revenue"]),
            "total_orders": kpis["total_orders"],
            "products_sold": kpis["products_sold"],
            "unique_clients": kpis["unique_clients"],
            "average_ticket_value": float(kpis["average_ticket_value"]),
            "average_revenue_per_client": float(kpis["average_revenue_per_client"]),
            "cancellation_rate": kpis["cancellation_rate"],
        }

    tools: dict[str, Callable[[], dict[str, object]]] = {
        "sales_summary": _sales_summary,
        "monthly_revenue": lambda: {
            "monthly_revenue": monthly_revenue(df).to_dict(orient="records"),
        },
        "cancellation_rate": lambda: {
            "cancellation_rate": cancellation_rate(df),
        },
        "category_summary": lambda: {
            "categories": _category_summary(df),
        },
        "top_cities": lambda: {
            "top_cities": top_cities_revenue(df, limit=5).to_dict(orient="records"),
        },
    }
    tool = tools.get(name)
    return tool() if tool else {"error": f"Ferramenta desconhecida: {name}"}


def _append_chat_history(
    messages: list[ChatMessagesTypedDict],
    history: Sequence[Mapping[str, object]] | None,
) -> None:
    """Adiciona as últimas mensagens válidas do histórico da conversa."""
    if not history:
        return

    for item in history[-MAX_HISTORY_MESSAGES:]:
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            messages.append(
                cast(ChatMessagesTypedDict, {"role": role, "content": content})
            )


def _resolve_model() -> str:
    model = (os.getenv("OPENROUTER_MODEL") or "").strip()
    return model or DEFAULT_MODEL


def run_agent(
    client: OpenRouter,
    question: str,
    df: pd.DataFrame,
    history: Sequence[Mapping[str, object]] | None = None,
) -> str:
    """Executa o loop de tool-calling do agente mantendo o histórico do chat."""
    messages: list[ChatMessagesTypedDict] = [
        {
            "role": "system",
            "content": (
                "Você é um agente de análise de vendas do painel DataPilot. "
                "Responda em português do Brasil de forma clara e objetiva, sem inventar dados. "
                "Use as ferramentas disponíveis sempre que precisar consultar números; "
                "elas são a única fonte permitida. Sempre consulte 'sales_summary' antes de "
                "afirmar que um indicador geral não está disponível."
            ),
        },
    ]
    _append_chat_history(messages, history)
    messages.append({"role": "user", "content": question})

    model = _resolve_model()

    for _ in range(MAX_TOOL_ROUNDS):
        response = cast(
            ChatResult,
            client.chat.send(
                model=model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=DEFAULT_MAX_TOKENS,
            ),
        )
        if not response.choices:
            return "O modelo não retornou uma resposta válida."

        assistant_msg = response.choices[0].message
        tool_calls = assistant_msg.tool_calls or []

        if not tool_calls:
            return (
                assistant_msg.content
                if isinstance(assistant_msg.content, str) and assistant_msg.content.strip()
                else "O modelo não retornou uma resposta válida."
            )

        messages.append(
            cast(
                ChatMessagesTypedDict,
                cast(object, assistant_msg.model_dump(exclude_none=True)),
            )
        )
        for tool_call in tool_calls:
            raw_args = (tool_call.function.arguments or "").strip()
            try:
                if raw_args:
                    json.loads(raw_args)
            except json.JSONDecodeError:
                result: dict[str, object] = {
                    "error": "Argumentos inválidos para a ferramenta."
                }
            else:
                result = execute_tool(tool_call.function.name, df)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(
                        result, ensure_ascii=False, default=_json_default
                    ),
                }
            )

    return "Não foi possível concluir a análise no número permitido de consultas."


def build_data_context(df: pd.DataFrame) -> dict[str, object]:
    """Monta um dicionário consolidado de contexto (usado como fallback sem tools)."""
    kpis = calculate_kpis(df)
    return {
        "completed_orders": len(completed_orders(df)),
        "total_revenue": float(kpis["total_revenue"]),
        "total_orders": kpis["total_orders"],
        "products_sold": kpis["products_sold"],
        "unique_clients": kpis["unique_clients"],
        "average_ticket_value": float(kpis["average_ticket_value"]),
        "average_revenue_per_client": float(kpis["average_revenue_per_client"]),
        "cancellation_rate": kpis["cancellation_rate"],
        "monthly_revenue": monthly_revenue(df).to_dict(orient="records"),
        "top_cities": top_cities_revenue(df, limit=5).to_dict(orient="records"),
        "categories": _category_summary(df),
    }


def build_prompt(question: str, data_context: dict[str, object]) -> str:
    """Constrói um prompt autocontido com os dados pré-calculados."""
    data = json.dumps(data_context, ensure_ascii=False, default=_json_default)
    return (
        "Você é um assistente de dados de vendas.\n"
        "Responda em português do Brasil, de forma clara e sem inventar dados.\n"
        "Use apenas os dados calculados abaixo. Se não forem suficientes para responder, "
        "diga que não é possível afirmar com base nos dados disponíveis.\n\n"
        f"Pergunta: {question}\n"
        f"Dados calculados: {data}"
    )


def ask_openrouter(
    question: str,
    df: pd.DataFrame,
    history: Sequence[Mapping[str, object]] | None = None,
) -> str:
    """Envia a pergunta ao OpenRouter usando o agente com ferramentas (e fallback direto)."""
    _ = load_dotenv(override=True)
    api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    if not api_key:
        return "Defina OPENROUTER_API_KEY no arquivo .env para conversar com os dados."

    try:
        with OpenRouter(api_key=api_key) as client:
            try:
                return run_agent(client, question, df, history=history)
            except errors.PaymentRequiredResponseError:
                raise
            except Exception as tool_exc:
                # Fallback automático caso o modelo configurado não suporte tool calling
                if "tool" not in str(tool_exc).lower():
                    raise
                logger.warning(
                    "Modelo sem suporte a tools; usando fallback de contexto direto: %s",
                    tool_exc,
                )
                fallback_messages: list[ChatMessagesTypedDict] = []
                _append_chat_history(fallback_messages, history)
                fallback_messages.append(
                    {
                        "role": "user",
                        "content": build_prompt(question, build_data_context(df)),
                    }
                )
                response = cast(
                    ChatResult,
                    client.chat.send(
                        model=_resolve_model(),
                        messages=fallback_messages,
                        max_tokens=DEFAULT_MAX_TOKENS,
                    ),
                )
                if response.choices and isinstance(
                    response.choices[0].message.content, str
                ):
                    return response.choices[0].message.content
                return "O modelo não retornou uma resposta válida. Tente novamente."
    except errors.PaymentRequiredResponseError:
        logger.warning("Saldo de créditos insuficiente no OpenRouter.")
        return (
            "Créditos insuficientes na sua conta do OpenRouter para usar este modelo. "
            "Adicione créditos no painel do OpenRouter ou altere OPENROUTER_MODEL no .env "
            "para um modelo gratuito (ex.: openrouter/free)."
        )
    except Exception:
        logger.exception("Erro ao conectar ao OpenRouter.")
        return "Não foi possível conectar ao OpenRouter. Verifique sua chave/modelo e tente novamente."


def _json_default(value: object) -> str:
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Unsupported value: {type(value).__name__}")
