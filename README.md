# DataPilot

O **DataPilot** é uma aplicação ponta a ponta de Engenharia e Análise de Dados para e-commerce/varejo construída em Python. O projeto processa registros brutos de vendas por meio de um **pipeline ETL modular com quarentena de dados inválidos**, consolida indicadores financeiros de precisão exata (`Decimal`), apresenta a operação em um **dashboard interativo (Streamlit + Plotly)** e integra um **agente de IA via OpenRouter** capaz de conversar com os dados usando *function calling* sem inventar números.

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
│  Metrics          │  Centraliza KPIs em 'calculate_kpis' (incluindo receita
│  (src/metrics.py) │  média por cliente), 'monthly_revenue' e 'top_cities_revenue'
└────┬─────────┬────┘
     │         │
     ▼         ▼
┌───────────────────┐   ┌───────────────────┐
│  Dashboard UI     │   │  Agente de Dados  │  Chat multi-turno via OpenRouter
│   (src/app.py)    │   │   (src/llm.py)    │  com tools ('sales_summary', 'top_cities'...)
└───────────────────┘   └───────────────────┘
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

## Motor de Métricas, Visualização e Agente de IA

### 1. Consolidação com `calculate_kpis` e Receita Média por Cliente (`src/metrics.py`)
A função **`calculate_kpis(df)`** atua como fonte única de verdade (*single source of truth*) consumida simultaneamente pelo log do pipeline, pelos cartões do painel e pelo agente de IA, garantindo que todos exibam exatamente os mesmos valores:

| Indicador | Função | Destaque de Negócio |
| :--- | :--- | :--- |
| **Receita total** | `total_revenue` | Soma exata em `Decimal` dos pedidos concluídos (sem ruído de ponto flutuante). |
| **Receita média por cliente** | `average_revenue_per_client` | Razão `total_revenue / unique_clients` em `Decimal` (`ROUND_HALF_UP`), evidenciando o valor médio gerado por cliente e a recorrência frente ao ticket médio. |
| **Ticket médio** | `average_ticket_value` | Valor médio por pedido concluído (`total_revenue / total_orders`). |
| **Pedidos / Itens / Clientes** | `total_orders`, `products_sold`, `unique_clients` | Volume operacional e alcance da base ativa. |
| **Taxa de cancelamento** | `cancellation_rate` | Percentual de pedidos cancelados sobre o total de pedidos válidos. |

### 2. Ranking Geográfico (`top_cities_revenue`) e Gráfico Top 5 Cidades (`src/app.py`)
- **Função `top_cities_revenue(df, limit=5)`:** filtra pedidos concluídos, agrega a receita por `cidade` com arredondamento monetário e ordena de forma decrescente para extrair os principais polos de faturamento.
- **Painel Interativo (`dashboard`):**
  - Exibe **7 cartões de KPIs** alimentados por `calculate_kpis` (com destaque para **Receita / cliente** na faixa de indicadores operacionais) e filtro dinâmico por `categoria` na barra lateral (`st.pills`);
  - Apresenta lado a lado o gráfico de área **Receita por mês** e o **gráfico de barras horizontais Top 5 cidades** em Plotly, com a cidade líder posicionada no topo e recálculo imediato ao filtrar categorias.

### 3. Agente Conversacional e Tool `top_cities` (`src/llm.py`)
- Página **Converse com os dados** integrada via `st.navigation` com memória das últimas interações do chat;
- Agente conectado ao **OpenRouter** com *tool calling* sobre `sales_summary` (que expõe inclusive `average_revenue_per_client`), `monthly_revenue`, `cancellation_rate`, `category_summary` e **`top_cities`** (conectada diretamente a `top_cities_revenue`), além de *fallback* automático para modelos gratuitos sem suporte a *tools*.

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
│   ├── app.py                  # Painel interativo (7 KPIs + Top 5 cidades) e chat
│   ├── extract.py              # Leitura e validação de colunas
│   ├── llm.py                  # Agente OpenRouter e tools ('sales_summary', 'top_cities'...)
│   ├── load.py                 # Persistência em CSV (padrão PT-BR: ';' e ',')
│   ├── metrics.py              # 'calculate_kpis', 'average_revenue_per_client' e 'top_cities_revenue'
│   ├── pipeline.py             # Orquestração e logging
│   └── transform.py            # Limpeza, regras de qualidade e enriquecimento
├── tests/                      # Testes unitários, E2E, agente LLM e interface (pytest)
├── .env.example                # Modelo das variáveis de ambiente do OpenRouter
├── main.py                     # Ponto de entrada e navegação do Streamlit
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

### 2. Configurar variáveis de ambiente (para o Chat com IA)

Crie um arquivo `.env` na raiz a partir do `.env.example` e informe sua chave do OpenRouter:

```powershell
Copy-Item .env.example .env
```

```env
OPENROUTER_API_KEY=sua_chave_aqui
OPENROUTER_MODEL=openai/gpt-4o-mini
```

### 3. Executar o pipeline ETL

```powershell
python -m src.pipeline
```

Os arquivos processados serão gerados em `data_processed/sales_clean.csv`, `data_processed/sales_rejected.csv` e `data_processed/monthly_revenue.csv`, além da exibição dos KPIs consolidados no log.

### 4. Abrir o painel e o chat (Streamlit)

```powershell
streamlit run main.py
```

### 5. Executar os testes automatizados

```powershell
pytest -v
```

A suíte executa 27 testes cobrindo as camadas de ETL, regras de qualidade, precisão das métricas (`calculate_kpis`, `average_revenue_per_client` e `top_cities_revenue`), fluxo ponta a ponta, agente LLM e interações do dashboard/chat via `AppTest`.
