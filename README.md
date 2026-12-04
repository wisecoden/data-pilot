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
│  Metrics          │  Calcula KPIs com precisão Decimal e agrega receita mensal
│  (src/metrics.py) │  em 'monthly_revenue.csv'
└────┬─────────┬────┘
     │         │
     ▼         ▼
┌───────────────────┐   ┌───────────────────┐
│  Dashboard UI     │   │  Agente de Dados  │  Chat multi-turno via OpenRouter
│   (src/app.py)    │   │   (src/llm.py)    │  com tool calling sobre as métricas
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

## Métricas, Dashboard e Chat com IA

- **KPIs consolidados (`calculate_kpis` em `src/metrics.py`):**
  - **Receita total (`total_revenue`)** e **Ticket médio (`average_ticket_value`)** calculados sobre pedidos concluídos usando `Decimal` (sem erros de ponto flutuante);
  - **Total de pedidos (`total_orders`)**, **Itens vendidos (`products_sold`)** e **Clientes únicos (`unique_clients`)**;
  - **Taxa de cancelamento (`cancellation_rate`)** sobre o total de pedidos válidos e **Receita mensal (`monthly_revenue`)**.
- **Painel Streamlit (`main.py` e `src/app.py`):**
  - Navegação lateral entre **Painel** e **Converse com os dados** (`st.navigation`);
  - Filtro multi-seleção por `categoria` (`st.pills`), cartões de destaque + faixa secundária de indicadores no padrão brasileiro e gráfico mensal em Plotly;
  - Execução automática do pipeline caso `data_processed/sales_clean.csv` ainda não exista em um novo clone e tema escuro em `.streamlit/config.toml`.
- **Agente de Dados (`src/llm.py`):**
  - Integração com **OpenRouter** usando *tool calling* (`sales_summary`, `monthly_revenue`, `cancellation_rate` e `category_summary`) como fonte única de verdade (sem inventar números);
  - Preservação do histórico recente da conversa para perguntas de continuação e *fallback* automático para modelos sem suporte a *tools*.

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
│   ├── app.py                  # Painel interativo e página de chat (Streamlit + Plotly)
│   ├── extract.py              # Leitura e validação de colunas
│   ├── llm.py                  # Agente OpenRouter, ferramentas e contexto do chat
│   ├── load.py                 # Persistência em CSV (padrão PT-BR: ';' e ',')
│   ├── metrics.py              # Cálculo de KPIs e agregação mensal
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

A suíte executa 26 testes cobrindo as camadas de ETL, regras de qualidade, precisão das métricas, fluxo ponta a ponta, agente LLM (com *mocks*) e interações do dashboard/chat via `AppTest`.
