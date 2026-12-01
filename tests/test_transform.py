import pandas as pd

from src.transform import clean_strings, transform_sales


def _make_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "pedido_id": "PED-0001",
        "data": "2025-02-27",
        "produto": "Cadeira Ergo",
        "categoria": "Móveis",
        "cliente_id": "CLI-014",
        "cidade": "Recife",
        "canal": "aplicativo",
        "quantidade": 3,
        "preco_unitario": 1259.9,
        "status": "Concluido",
    }
    base.update(overrides)
    return base


def test_clean_strings_strips_whitespace_and_normalizes_case() -> None:
    df = pd.DataFrame(
        [
            _make_row(
                produto=" Suporte para Notebook ",
                cliente_id=" CLI-085 ",
                canal=" Loja Física ",
                status=" CONCLUIDO ",
            )
        ]
    )

    result = clean_strings(df)

    assert result.loc[0, "produto"] == "Suporte para Notebook"
    assert result.loc[0, "cliente_id"] == "CLI-085"
    assert result.loc[0, "canal"] == "loja física"
    assert result.loc[0, "status"] == "concluido"


def test_transform_sales_calculates_revenue_without_float_artifacts_and_month() -> None:
    # 3 * 1259.9 em float puro gera 3779.7000000000003 sem round(2)
    df = pd.DataFrame([_make_row(quantidade=3, preco_unitario=1259.9, data="2025-02-27")])

    df_clean, df_rejected = transform_sales(df)

    assert df_rejected.empty
    assert len(df_clean) == 1
    assert df_clean.loc[0, "mes"] == "2025-02"
    assert df_clean.loc[0, "receita"] == 3779.70
    assert str(df_clean.loc[0, "receita"]) == "3779.7"


def test_transform_sales_quarantines_invalid_rows_with_reasons() -> None:
    df = pd.DataFrame(
        [
            _make_row(pedido_id="PED-OK"),
            _make_row(pedido_id="PED-BAD-DATE", data=" data-invalida"),
            _make_row(pedido_id="PED-BAD-QTY", quantidade=0),
            _make_row(pedido_id="PED-BAD-PRICE", preco_unitario=-10.0),
            _make_row(pedido_id="PED-BAD-STATUS", status="desconhecido"),
            _make_row(pedido_id="", data="invalida", quantidade=-2),
        ]
    )

    df_clean, df_rejected = transform_sales(df)

    assert list(df_clean["pedido_id"]) == ["PED-OK"]
    assert len(df_rejected) == 5

    reasons_by_id = dict(
        zip(
            df_rejected["pedido_id"].fillna("MISSING"),
            df_rejected["motivo_rejeicao"],
            strict=True,
        )
    )
    assert reasons_by_id["PED-BAD-DATE"] == "data_invalida"
    assert reasons_by_id["PED-BAD-QTY"] == "quantidade_invalida"
    assert reasons_by_id["PED-BAD-PRICE"] == "preco_unitario_invalido"
    assert reasons_by_id["PED-BAD-STATUS"] == "status_invalido"
    assert (
        reasons_by_id["MISSING"]
        == "pedido_id_ausente; data_invalida; quantidade_invalida"
    )


def test_transform_sales_deduplicates_exact_rows_and_quarantines_duplicate_id() -> None:
    df = pd.DataFrame(
        [
            # Duas linhas equivalentes após limpeza textual -> deve restar apenas 1 limpa
            _make_row(pedido_id="PED-0001", canal=" site", status="CONCLUIDO"),
            _make_row(pedido_id="PED-0001", canal="site", status=" concluido "),
            # Mesmo pedido_id, mas conteúdo divergente -> segunda vai para quarentena
            _make_row(pedido_id="PED-0001", quantidade=5, status="enviado"),
        ]
    )

    df_clean, df_rejected = transform_sales(df)

    assert len(df_clean) == 1
    assert df_clean.loc[0, "pedido_id"] == "PED-0001"
    assert df_clean.loc[0, "quantidade"] == 3

    assert len(df_rejected) == 1
    assert df_rejected.loc[0, "pedido_id"] == "PED-0001"
    assert df_rejected.loc[0, "motivo_rejeicao"] == "pedido_id_duplicado"


def test_transform_sales_handles_empty_dataframe() -> None:
    empty_df = pd.DataFrame(columns=list(_make_row().keys()))

    df_clean, df_rejected = transform_sales(empty_df)

    assert df_clean.empty
    assert "mes" in df_clean.columns
    assert "receita" in df_clean.columns
    assert df_rejected.empty
    assert "motivo_rejeicao" in df_rejected.columns
