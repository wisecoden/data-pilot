from decimal import Decimal
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.app import format_brl

MAIN_SCRIPT = Path(__file__).resolve().parent.parent / "main.py"


def test_format_brl_formats_brazilian_currency() -> None:
    assert format_brl(Decimal("166027.79")) == "R$ 166.027,79"
    assert format_brl(Decimal("0.00")) == "R$ 0,00"
    assert format_brl(2000.33) == "R$ 2.000,33"


def test_app_renders_kpis_and_filters_by_category() -> None:
    at = AppTest.from_file(MAIN_SCRIPT).run()

    assert not at.exception
    assert len(at.metric) == 6

    initial_values = [m.value for m in at.metric]
    assert initial_values == [
        "R$ 166.027,79",
        "83",
        "R$ 2.000,33",
        "264",
        "61",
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
        "16,00%",
    ]
