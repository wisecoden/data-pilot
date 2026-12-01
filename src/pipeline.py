from __future__ import annotations

import logging
from pathlib import Path

from src.extract import extract_sales
from src.load import load_csv
from src.transform import transform_sales

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_PATH = BASE_DIR / "data" / "sales.csv"
DEFAULT_CLEAN_PATH = BASE_DIR / "data_processed" / "sales_clean.csv"
DEFAULT_REJECTED_PATH = BASE_DIR / "data_processed" / "sales_rejected.csv"


def run_pipeline(
    input_path: Path | str = DEFAULT_INPUT_PATH,
    clean_output_path: Path | str = DEFAULT_CLEAN_PATH,
    rejected_output_path: Path | str = DEFAULT_REJECTED_PATH,
) -> dict[str, int]:
    """Executa o fluxo completo Extract -> Transform -> Load e retorna métricas."""
    logger.info("Iniciando pipeline ETL...")

    df_raw = extract_sales(input_path)
    df_clean, df_rejected = transform_sales(df_raw)

    load_csv(df_clean, clean_output_path)
    load_csv(df_rejected, rejected_output_path)

    metrics = {
        "extracted": len(df_raw),
        "clean": len(df_clean),
        "rejected": len(df_rejected),
    }
    logger.info("Pipeline finalizado com sucesso: %s", metrics)
    return metrics


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    run_pipeline()
