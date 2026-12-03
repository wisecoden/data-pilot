from decimal import Decimal

import pandas as pd

from src.metrics import (
    average_ticket_value,
    calculate_kpis,
    cancellation_rate,
    completed_orders,
    monthly_revenue,
    products_sold,
    total_orders,
    total_revenue,
    unique_clients,
)


def _sample_clean_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "cliente_id": "CLI-001",
                "quantidade": 1,
                "receita": 189.90,
                "status": "concluido",
                "mes": "2025-10",
            },
            {
                "pedido_id": "PED-0002",
                "cliente_id": "CLI-001",
                "quantidade": 3,
                "receita": 224.91,
                "status": "concluido",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0003",
                "cliente_id": "CLI-002",
                "quantidade": 2,
                "receita": 100.00,
                "status": "concluido",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0004",
                "cliente_id": "CLI-003",
                "quantidade": 5,
                "receita": 999.99,
                "status": "cancelado",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0005",
                "cliente_id": "CLI-004",
                "quantidade": 1,
                "receita": 350.00,
                "status": "enviado",
                "mes": "2025-03",
            },
        ]
    )


def test_completed_orders_filters_only_concluido() -> None:
    df = _sample_clean_df()
    result = completed_orders(df)

    assert len(result) == 3
    assert set(result["status"]) == {"concluido"}


def test_revenue_and_ticket_precision_with_decimal() -> None:
    df = _sample_clean_df()

    # 189.90 + 224.91 + 100.00 = 514.81 (sem artefatos binários de float)
    rev = total_revenue(df)
    ticket = average_ticket_value(df)

    assert rev == Decimal("514.81")
    assert str(rev) == "514.81"
    # 514.81 / 3 = 171.60333... -> 171.60
    assert ticket == Decimal("171.60")


def test_counts_orders_products_and_unique_clients() -> None:
    df = _sample_clean_df()

    assert total_orders(df) == 3
    assert products_sold(df) == 6
    assert unique_clients(df) == 2


def test_cancellation_rate() -> None:
    df = _sample_clean_df()
    # 1 cancelado em 5 pedidos válidos = 20.0%
    assert cancellation_rate(df) == 20.0


def test_monthly_revenue_groups_sorts_and_rounds() -> None:
    df = _sample_clean_df()
    monthly = monthly_revenue(df)

    assert list(monthly["mes"]) == ["2025-02", "2025-10"]
    assert list(monthly["receita"]) == [324.91, 189.90]


def test_metrics_handle_empty_and_no_completed_orders() -> None:
    only_cancelled = pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "cliente_id": "CLI-001",
                "quantidade": 2,
                "receita": 200.0,
                "status": "cancelado",
                "mes": "2025-01",
            }
        ]
    )

    assert total_revenue(only_cancelled) == Decimal("0.00")
    assert total_orders(only_cancelled) == 0
    assert products_sold(only_cancelled) == 0
    assert unique_clients(only_cancelled) == 0
    assert average_ticket_value(only_cancelled) == Decimal("0.00")
    assert cancellation_rate(only_cancelled) == 100.0

    empty_monthly = monthly_revenue(only_cancelled)
    assert empty_monthly.empty
    assert list(empty_monthly.columns) == ["mes", "receita"]

    empty_df = only_cancelled.iloc[0:0]
    assert cancellation_rate(empty_df) == 0.0


def test_calculate_kpis_returns_complete_summary_dict() -> None:
    kpis = calculate_kpis(_sample_clean_df())

    assert kpis == {
        "total_revenue": Decimal("514.81"),
        "total_orders": 3,
        "products_sold": 6,
        "unique_clients": 2,
        "average_ticket_value": Decimal("171.60"),
        "cancellation_rate": 20.0,
    }
