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
     │
     ▼
┌───────────────────┐
│  Metrics          │  Calcula KPIs de vendas (receita, ticket médio, clientes,
│  (src/metrics.py) │  taxa de cancelamento) e gera 'monthly_revenue.csv'
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  Dashboard UI     │  Painel interativo em Streamlit + Plotly com filtro
│   (src/app.py)    │  por categorias, KPIs consolidados e evolução mensal
└───────────────────┘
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
│   ├── sales_rejected.csv      # Registros em quarentena com motivo_rejeicao
│   └── monthly_revenue.csv     # Receita mensal agregada (pedidos concluídos)
├── src/
│   ├── app.py                  # Dashboard interativo (Streamlit + Plotly)
│   ├── extract.py              # Leitura e validação de colunas
│   ├── transform.py            # Limpeza, regras de qualidade e enriquecimento
│   ├── metrics.py              # Cálculo de KPIs e agregação mensal
│   ├── load.py                 # Persistência em CSV (padrão PT-BR: ';' e ',')
│   └── pipeline.py             # Orquestração e logging
├── tests/                      # Testes unitários, E2E e de interface (pytest)
├── main.py                     # Ponto de entrada do Streamlit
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

Os arquivos processados serão gerados em `data_processed/sales_clean.csv`, `data_processed/sales_rejected.csv` e `data_processed/monthly_revenue.csv`, além da exibição dos KPIs consolidados no log.

### 3. Abrir o painel interativo (Streamlit)

```powershell
streamlit run main.py
```

### 4. Executar os testes automatizados

```powershell
pytest -v
```
