from pathlib import Path

import pandas as pd
import pytest

from src.extract import extract_sales


def test_extract_sales_valid_csv(tmp_path: Path) -> None:
    csv_file = tmp_path / "sales.csv"
    pd.DataFrame(
        [
            {
                "pedido_id": "PED-0001",
                "data": "2025-02-25",
                "produto": "Luminária Smart",
                "categoria": "Casa Inteligente",
                "cliente_id": "CLI-001",
                "cidade": "São Paulo",
                "canal": "site",
                "quantidade": 2,
                "preco_unitario": 189.90,
                "status": "CONCLUIDO",
            }
        ]
    ).to_csv(csv_file, index=False)

    df = extract_sales(csv_file)

    assert len(df) == 1
    assert df.loc[0, "pedido_id"] == "PED-0001"


def test_extract_sales_file_not_found(tmp_path: Path) -> None:
    missing_path = tmp_path / "nao_existe.csv"
    with pytest.raises(FileNotFoundError, match="Arquivo de entrada não encontrado"):
        extract_sales(missing_path)


def test_extract_sales_missing_required_columns(tmp_path: Path) -> None:
    csv_file = tmp_path / "incomplete.csv"
    pd.DataFrame([{"pedido_id": "PED-0001", "data": "2025-02-25"}]).to_csv(
        csv_file, index=False
    )

    with pytest.raises(ValueError, match="Colunas obrigatórias ausentes"):
        extract_sales(csv_file)
