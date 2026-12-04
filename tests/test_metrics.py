from decimal import Decimal

import pandas as pd

from src.metrics import (
    average_revenue_per_client,
    average_ticket_value,
    calculate_kpis,
    cancellation_rate,
    completed_orders,
    monthly_revenue,
    products_sold,
    top_cities_revenue,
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
                "cidade": "São Paulo",
                "quantidade": 1,
                "receita": 189.90,
                "status": "concluido",
                "mes": "2025-10",
            },
            {
                "pedido_id": "PED-0002",
                "cliente_id": "CLI-001",
                "cidade": "Recife",
                "quantidade": 3,
                "receita": 224.91,
                "status": "concluido",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0003",
                "cliente_id": "CLI-002",
                "cidade": "São Paulo",
                "quantidade": 2,
                "receita": 100.00,
                "status": "concluido",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0004",
                "cliente_id": "CLI-003",
                "cidade": "Curitiba",
                "quantidade": 5,
                "receita": 999.99,
                "status": "cancelado",
                "mes": "2025-02",
            },
            {
                "pedido_id": "PED-0005",
                "cliente_id": "CLI-004",
                "cidade": "Brasília",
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


def test_revenue_ticket_and_revenue_per_client_precision_with_decimal() -> None:
    df = _sample_clean_df()

    # 189.90 + 224.91 + 100.00 = 514.81 (sem artefatos binários de float)
    rev = total_revenue(df)
    ticket = average_ticket_value(df)
    rev_per_client = average_revenue_per_client(df)

    assert rev == Decimal("514.81")
    assert str(rev) == "514.81"
    # 514.81 / 3 = 171.60333... -> 171.60
    assert ticket == Decimal("171.60")
    # 514.81 / 2 clientes = 257.405 -> 257.41 (ROUND_HALF_UP)
    assert rev_per_client == Decimal("257.41")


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


def test_top_cities_revenue_sorts_descending_and_respects_limit() -> None:
    df = _sample_clean_df()
    # São Paulo = 289.90, Recife = 224.91 (Curitiba cancelado e Brasília enviado ignorados)
    top_all = top_cities_revenue(df, limit=5)
    assert list(top_all["cidade"]) == ["São Paulo", "Recife"]
    assert list(top_all["receita"]) == [289.90, 224.91]

    top_one = top_cities_revenue(df, limit=1)
    assert list(top_one["cidade"]) == ["São Paulo"]


def test_metrics_handle_empty_and_no_completed_orders() -> None:
    only_cancelled = pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "cliente_id": "CLI-001",
                "cidade": "São Paulo",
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
    assert average_revenue_per_client(only_cancelled) == Decimal("0.00")
    assert cancellation_rate(only_cancelled) == 100.0

    empty_monthly = monthly_revenue(only_cancelled)
    assert empty_monthly.empty
    assert list(empty_monthly.columns) == ["mes", "receita"]

    empty_cities = top_cities_revenue(only_cancelled)
    assert empty_cities.empty
    assert list(empty_cities.columns) == ["cidade", "receita"]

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
        "average_revenue_per_client": Decimal("257.41"),
        "cancellation_rate": 20.0,
    }
