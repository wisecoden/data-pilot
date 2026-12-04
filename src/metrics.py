from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

import pandas as pd


def completed_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra apenas os pedidos com status concluído."""
    return df[df["status"] == "concluido"].copy()


def total_revenue(df: pd.DataFrame) -> Decimal:
    """Soma a receita total dos pedidos concluídos com precisão decimal."""
    valid = completed_orders(df)
    return sum(
        (Decimal(f"{val:.2f}") for val in valid["receita"].dropna()),
        start=Decimal("0.00"),
    )


def total_orders(df: pd.DataFrame) -> int:
    """Conta o total de pedidos únicos concluídos."""
    return int(completed_orders(df)["pedido_id"].nunique())


def products_sold(df: pd.DataFrame) -> int:
    """Soma o total de unidades vendidas em pedidos concluídos."""
    return int(completed_orders(df)["quantidade"].sum())


def unique_clients(df: pd.DataFrame) -> int:
    """Conta o número de clientes únicos com pedidos concluídos."""
    return int(completed_orders(df)["cliente_id"].nunique())


def average_ticket_value(df: pd.DataFrame) -> Decimal:
    """Calcula o ticket médio (receita total / pedidos concluídos)."""
    orders = total_orders(df)
    if orders == 0:
        return Decimal("0.00")
    return (total_revenue(df) / Decimal(orders)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def average_revenue_per_client(df: pd.DataFrame) -> Decimal:
    """Calcula a receita média gerada por cliente único em pedidos concluídos."""
    clients = unique_clients(df)
    if clients == 0:
        return Decimal("0.00")
    return (total_revenue(df) / Decimal(clients)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def cancellation_rate(df: pd.DataFrame) -> float:
    """Calcula o percentual de pedidos cancelados sobre o total de pedidos válidos."""
    total = int(df["pedido_id"].nunique())
    if total == 0:
        return 0.0
    cancelled = int(df.loc[df["status"] == "cancelado", "pedido_id"].nunique())
    return round(cancelled / total * 100, 2)


def monthly_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega a receita mensal dos pedidos concluídos ordenada cronologicamente."""
    valid = completed_orders(df)
    if valid.empty:
        return pd.DataFrame(
            {"mes": pd.Series(dtype="string"), "receita": pd.Series(dtype="float64")}
        )

    grouped = valid.groupby("mes", as_index=False)[["receita"]].sum()
    grouped["receita"] = grouped["receita"].round(2)
    return grouped.sort_values(by="mes").reset_index(drop=True)


def top_cities_revenue(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    """Retorna as top N cidades com maior receita em pedidos concluídos."""
    valid = completed_orders(df)
    if valid.empty or "cidade" not in valid.columns:
        return pd.DataFrame(
            {"cidade": pd.Series(dtype="string"), "receita": pd.Series(dtype="float64")}
        )

    grouped = valid.groupby("cidade", as_index=False)[["receita"]].sum()
    grouped["receita"] = grouped["receita"].round(2)
    return (
        grouped.sort_values(by=["receita", "cidade"], ascending=[False, True])
        .head(limit)
        .reset_index(drop=True)
    )


def calculate_kpis(df: pd.DataFrame) -> dict[str, Decimal | int | float]:
    """Consolida os principais KPIs de vendas a partir da base limpa."""
    return {
        "total_revenue": total_revenue(df),
        "total_orders": total_orders(df),
        "products_sold": products_sold(df),
        "unique_clients": unique_clients(df),
        "average_ticket_value": average_ticket_value(df),
        "average_revenue_per_client": average_revenue_per_client(df),
        "cancellation_rate": cancellation_rate(df),
    }
