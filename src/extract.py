from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "pedido_id",
    "data",
    "produto",
    "categoria",
    "cliente_id",
    "cidade",
    "canal",
    "quantidade",
    "preco_unitario",
    "status",
)


def extract_sales(file_path: Path | str) -> pd.DataFrame:
    """Lê o CSV bruto de vendas e valida a presença das colunas obrigatórias."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de entrada não encontrado: {path}")

    df = pd.read_csv(path, encoding="utf-8")

    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing_columns:
        raise ValueError(
            f"Colunas obrigatórias ausentes no arquivo {path.name}: {missing_columns}"
        )

    logger.info("Extração concluída: %d registros lidos de '%s'.", len(df), path)
    return df
