from pathlib import Path

import pandas as pd

from src.pipeline import run_pipeline


def test_run_pipeline_end_to_end(tmp_path: Path) -> None:
    raw_path = tmp_path / "raw" / "sales.csv"
    clean_path = tmp_path / "processed" / "sales_clean.csv"
    rejected_path = tmp_path / "processed" / "sales_rejected.csv"

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "data": "2025-02-25",
                "produto": "Luminária Smart",
                "categoria": "Casa Inteligente",
                "cliente_id": "CLI-058",
                "cidade": "São Paulo",
                "canal": " site",
                "quantidade": 4,
                "preco_unitario": 189.9,
                "status": "CONCLUIDO",
            },
            {
                "pedido_id": "PED-0002",
                "data": " data-invalida",
                "produto": " Suporte para Notebook",
                "categoria": "Utilidades",
                "cliente_id": " CLI-085",
                "cidade": "Belo Horizonte",
                "canal": "marketplace",
                "quantidade": 5,
                "preco_unitario": 146.9,
                "status": "cancelado",
            },
        ]
    ).to_csv(raw_path, index=False)

    metrics = run_pipeline(
        input_path=raw_path,
        clean_output_path=clean_path,
        rejected_output_path=rejected_path,
    )

    assert metrics == {"extracted": 2, "clean": 1, "rejected": 1}
    assert clean_path.is_file()
    assert rejected_path.is_file()

    df_clean = pd.read_csv(clean_path, sep=";", decimal=",")
    assert len(df_clean) == 1
    assert df_clean.loc[0, "canal"] == "site"
    assert df_clean.loc[0, "mes"] == "2025-02"
    assert df_clean.loc[0, "receita"] == 759.6

    df_rejected = pd.read_csv(rejected_path, sep=";", decimal=",")
    assert len(df_rejected) == 1
    assert df_rejected.loc[0, "pedido_id"] == "PED-0002"
    assert df_rejected.loc[0, "motivo_rejeicao"] == "data_invalida"
