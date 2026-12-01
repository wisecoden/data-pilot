from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

VALID_STATUSES: frozenset[str] = frozenset(
    {"concluido", "cancelado", "enviado", "em processamento"}
)


def clean_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Remove espaços extras nas colunas de texto e padroniza status e canal."""
    cleaned = df.copy()
    text_columns = cleaned.select_dtypes(include=["object", "str", "string"]).columns

    for col in text_columns:
        cleaned[col] = cleaned[col].astype("string").str.strip().replace("", pd.NA)

    for lower_col in ("status", "canal"):
        if lower_col in cleaned.columns:
            cleaned[lower_col] = cleaned[lower_col].astype("string").str.lower()

    return cleaned


def transform_sales(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Limpa, valida e enriquece os pedidos, separando registros inválidos em quarentena.

    Retorna:
        Tupla `(df_clean, df_rejected)`.
    """
    cleaned = clean_strings(df)
    cleaned = cleaned.drop_duplicates().reset_index(drop=True)

    if cleaned.empty:
        df_clean = cleaned.copy()
        df_clean["mes"] = pd.Series(dtype="string")
        df_clean["receita"] = pd.Series(dtype="float64")
        df_rejected = cleaned.copy()
        df_rejected["motivo_rejeicao"] = pd.Series(dtype="string")
        return df_clean, df_rejected

    missing_id = cleaned["pedido_id"].isna()
    duplicate_id = (~missing_id) & cleaned["pedido_id"].duplicated(keep="first")

    parsed_date = pd.to_datetime(cleaned["data"], errors="coerce")
    invalid_date = parsed_date.isna()

    parsed_qty = pd.to_numeric(cleaned["quantidade"], errors="coerce")
    invalid_qty = parsed_qty.isna() | (parsed_qty <= 0) | ((parsed_qty % 1) != 0)

    parsed_price = pd.to_numeric(cleaned["preco_unitario"], errors="coerce")
    invalid_price = parsed_price.isna() | (parsed_price < 0)

    invalid_status = cleaned["status"].isna() | (~cleaned["status"].isin(VALID_STATUSES))

    checks: list[tuple[pd.Series, str]] = [
        (missing_id, "pedido_id_ausente"),
        (duplicate_id, "pedido_id_duplicado"),
        (invalid_date, "data_invalida"),
        (invalid_qty, "quantidade_invalida"),
        (invalid_price, "preco_unitario_invalido"),
        (invalid_status, "status_invalido"),
    ]

    reason_lists: list[list[str]] = [[] for _ in range(len(cleaned))]
    for mask, label in checks:
        for idx in cleaned.index[mask.fillna(True)]:
            reason_lists[idx].append(label)

    reasons = pd.Series(
        ["; ".join(items) for items in reason_lists],
        index=cleaned.index,
        dtype="string",
    )

    is_rejected = reasons != ""

    df_rejected = cleaned.loc[is_rejected].copy()
    df_rejected["motivo_rejeicao"] = reasons.loc[is_rejected]
    df_rejected = df_rejected.reset_index(drop=True)

    valid_mask = ~is_rejected
    valid_dates = parsed_date.loc[valid_mask]

    df_clean = cleaned.loc[valid_mask].copy()
    df_clean["data"] = valid_dates
    df_clean["quantidade"] = parsed_qty.loc[valid_mask].astype("int64")
    df_clean["preco_unitario"] = parsed_price.loc[valid_mask].astype("float64").round(2)
    df_clean["mes"] = valid_dates.dt.to_period("M").astype("string")
    df_clean["receita"] = (df_clean["quantidade"] * df_clean["preco_unitario"]).round(2)
    df_clean = df_clean.reset_index(drop=True)

    logger.info(
        "Transformação concluída: %d válidos, %d rejeitados.",
        len(df_clean),
        len(df_rejected),
    )
    return df_clean, df_rejected
