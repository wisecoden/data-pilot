from pathlib import Path

import pandas as pd

from src.load import load_csv


def test_load_csv_creates_directory_and_formats_brazilian_csv(tmp_path: Path) -> None:
    output_file = tmp_path / "subdir" / "sales_clean.csv"
    df = pd.DataFrame(
        [{"pedido_id": "PED-0001", "preco_unitario": 189.9, "receita": 379.8}]
    )

    saved_path = load_csv(df, output_file)

    assert saved_path == output_file
    assert output_file.is_file()

    content = output_file.read_text(encoding="utf-8")
    assert "pedido_id;preco_unitario;receita" in content
    assert "PED-0001;189,9;379,8" in content
