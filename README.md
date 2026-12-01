# Data Pilot 

## Arquitetura do Pipeline

```text
data/sales.csv
      │
      ▼
┌───────────────────┐
│  Extract          │  Valida existência do arquivo e schema mínimo obrigatório
│  (src/extract.py) │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  Transform        │  Padroniza strings, deduplica, valida regras de negócio,
│ (src/transform.py)│  calcula 'mes' e 'receita' e separa registros inválidos
└────┬─────────┬────┘
     │         │
     ▼         ▼
sales_clean   sales_rejected
   (.csv)         (.csv + motivo_rejeicao)
```

## Regras de Limpeza e Qualidade de Dados

1. **Higienização textual:** remoção de espaços extras (`strip`) em todas as colunas de texto e padronização de `status` e `canal` para letras minúsculas.
2. **Deduplicação:**
   - Linhas 100% idênticas após a padronização textual são consolidadas;
   - Ocorrências posteriores com `pedido_id` repetido e dados divergentes vão para quarentena (`pedido_id_duplicado`).
3. **Validação e Quarentena (`sales_rejected.csv`):** registros que falham em qualquer regra não contaminam a base analítica e são salvos com a coluna `motivo_rejeicao`:
   - `pedido_id_ausente`: identificador nulo ou vazio;
   - `pedido_id_duplicado`: chave de negócio duplicada;
   - `data_invalida`: data ausente ou impossível de converter;
   - `quantidade_invalida`: valor não numérico, zero, negativo ou fracionário;
   - `preco_unitario_invalido`: valor não numérico ou negativo;
   - `status_invalido`: fora do domínio permitido (`concluido`, `cancelado`, `enviado`, `em processamento`).
4. **Enriquecimento (`sales_clean.csv`):**
   - `mes`: período no formato `YYYY-MM`;
   - `receita`: `quantidade * preco_unitario` arredondado em 2 casas decimais.

## Estrutura do Projeto

```text
data-pilot/
├── data/
│   └── sales.csv               # Base bruta de entrada
├── data_processed/             # Saídas geradas pelo pipeline (ignoradas no Git)
│   ├── sales_clean.csv         # Base limpa pronta para análise/BI
│   └── sales_rejected.csv      # Registros em quarentena com motivo_rejeicao
├── src/
│   ├── extract.py              # Leitura e validação de colunas
│   ├── transform.py            # Limpeza, regras de qualidade e enriquecimento
│   ├── load.py                 # Persistência em CSV (padrão PT-BR: ';' e ',')
│   └── pipeline.py             # Orquestração e logging
├── tests/                      # Testes unitários e ponta a ponta (pytest)
├── pyproject.toml              # Configuração do pytest
└── requirements.txt            # Dependências do projeto
```

## Como Executar

### 1. Criar ambiente virtual e instalar dependências

```powershell
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
```

### 2. Executar o pipeline ETL

```powershell
python -m src.pipeline
```

Os arquivos processados serão gerados em `data_processed/sales_clean.csv` e `data_processed/sales_rejected.csv`.

### 3. Executar os testes automatizados

```powershell
pytest -v
```
