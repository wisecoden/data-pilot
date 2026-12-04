from __future__ import annotations

import logging
from pathlib import Path

from src.extract import extract_sales
from src.load import load_csv
from src.metrics import calculate_kpis, monthly_revenue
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
    monthly_output_path: Path | str | None = None,
) -> dict[str, object]:
    """Executa o fluxo completo Extract -> Transform -> Metrics -> Load."""
    logger.info("Iniciando pipeline ETL...")

    df_raw = extract_sales(input_path)
    df_clean, df_rejected = transform_sales(df_raw)
    df_monthly = monthly_revenue(df_clean)
    kpis = calculate_kpis(df_clean)

    resolved_monthly_path = (
        Path(monthly_output_path)
        if monthly_output_path is not None
        else Path(clean_output_path).parent / "monthly_revenue.csv"
    )

    load_csv(df_clean, clean_output_path)
    load_csv(df_rejected, rejected_output_path)
    load_csv(df_monthly, resolved_monthly_path)

    summary: dict[str, object] = {
        "extracted": len(df_raw),
        "clean": len(df_clean),
        "rejected": len(df_rejected),
        "kpis": kpis,
    }
    logger.info(
        "KPIs de vendas (concluídos): receita=%s | pedidos=%d | itens=%d | clientes=%d | ticket_medio=%s | receita_cliente=%s | taxa_cancelamento=%.2f%%",
        kpis["total_revenue"],
        kpis["total_orders"],
        kpis["products_sold"],
        kpis["unique_clients"],
        kpis["average_ticket_value"],
        kpis["average_revenue_per_client"],
        kpis["cancellation_rate"],
    )
    logger.info("Pipeline finalizado com sucesso.")
    return summary


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    run_pipeline()
