from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


def load_csv(
    df: pd.DataFrame,
    output_path: Path | str,
    sep: str = ";",
    decimal: str = ",",
) -> Path:
    """Grava o DataFrame em CSV garantindo a criação do diretório de destino."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(path, index=False, sep=sep, decimal=decimal, encoding="utf-8")
    logger.info("Carga concluída: %d registros salvos em '%s'.", len(df), path)
    return path
