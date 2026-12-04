from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from src.app import format_brl

MAIN_SCRIPT = Path(__file__).resolve().parent.parent / "main.py"


def _run_chat_page() -> None:
    from src.app import data_chat

    data_chat()


def test_format_brl_formats_brazilian_currency() -> None:
    assert format_brl(Decimal("166027.79")) == "R$ 166.027,79"
    assert format_brl(Decimal("0.00")) == "R$ 0,00"
    assert format_brl(2000.33) == "R$ 2.000,33"


def test_app_renders_kpis_and_filters_by_category() -> None:
    at = AppTest.from_file(MAIN_SCRIPT).run()

    assert not at.exception
    assert len(at.metric) == 7

    initial_values = [m.value for m in at.metric]
    assert initial_values == [
        "R$ 166.027,79",
        "83",
        "R$ 2.000,33",
        "264",
        "61",
        "R$ 2.721,77",
        "13,95%",
    ]

    category_filter = at.button_group(key="categories")
    category_filter.select("Móveis")
    at.run()

    assert not at.exception
    filtered_values = [m.value for m in at.metric]
    assert filtered_values == [
        "R$ 44.386,35",
        "15",
        "R$ 2.959,09",
        "42",
        "13",
        "R$ 3.414,33",
        "16,00%",
    ]


def test_data_chat_sends_conversation_history_to_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_histories: list[list[dict[str, Any]]] = []

    def _fake_ask(question: str, df: Any, history: Any = None) -> str:
        captured_histories.append(list(history or []))
        return f"Resposta para: {question}"

    monkeypatch.setattr("src.app.ask_openrouter", _fake_ask)

    at = AppTest.from_function(_run_chat_page).run()
    assert not at.exception

    at.chat_input[0].set_value("Qual a receita total?").run()
    assert not at.exception
    assert captured_histories[0] == []

    at.chat_input[0].set_value("E o ticket médio?").run()
    assert not at.exception
    assert len(captured_histories[1]) == 2
    assert captured_histories[1][0]["content"] == "Qual a receita total?"
    assert captured_histories[1][1]["content"] == "Resposta para: Qual a receita total?"
