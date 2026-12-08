# Arquitetura da solução

```mermaid
flowchart LR
    A[generate_dataset.py<br/>simulação diária FEFO] --> B[(data/*.csv)]
    B --> C[data_validation.py<br/>41 checagens]
    B --> D[demand_forecast.py<br/>previsão + FEFO por lote]
    D --> E[(prev_*.csv<br/>parametros.csv)]
    B --> F[load_to_postgres.py]
    E --> F
    F --> G[(PostgreSQL<br/>tabelas dim_* / fato_* / prev_*)]
    G --> H[[Views analíticas<br/>classificação · lotes · reposição · KPIs]]
    H --> K[export_snapshot.py] --> L[(dashboard_snapshot.json)] --> I[Streamlit + Plotly<br/>dashboard principal 6 abas]
    H --> J[build_html_dashboard.py<br/>HTML complementar]
```

## Decisões técnicas
| Decisão | Motivo |
|---|---|
| Simulação **dia a dia** em vez de números aleatórios | Garante por construção que estoque = compras − vendas − perdas em cada lote. |
| Previsão e FEFO em **Python**; classificação, risco agregado e recomendações em **SQL** | O FEFO diário é mais claro em Python; as regras de negócio em views ficam auditáveis e são a única fonte dos indicadores exibidos. |
| Classificação **duplicada** em pandas (só conferência) | Prova cruzada: view SQL × Python deram 0 divergências. |
| Parâmetros em `param_regras` | Limites de negócio ajustáveis sem editar a view. |
| Streamlit lê um **snapshot JSON** das views | Publicação gratuita no Streamlit Community Cloud sem expor banco de dados; nenhum indicador é recalculado no app. |
| HTML complementar em arquivo único, sem CDN | Abre offline; complementa o app Streamlit. |
| Sem ferramentas pagas | PostgreSQL, Python, pandas, numpy, psycopg2, Streamlit e Plotly. |

## Camadas
1. **Dados brutos simulados** (`data/*.csv`) → 2. **Banco** (`database/create_tables.sql`, carga) → 3. **Inteligência** (`demand_forecast.py` + views) → 4. **Consumo** (Streamlit / HTML).

## Modelo de dados (estrela)
```mermaid
erDiagram
    dim_produtos ||--o{ fato_vendas : vende
    dim_produtos ||--o{ fato_estoque_lotes : "lote de"
    dim_produtos ||--o{ fato_compras : compra
    dim_lojas ||--o{ fato_vendas : ""
    dim_lojas ||--o{ fato_estoque_lotes : ""
    dim_lojas ||--o{ fato_compras : ""
    dim_calendario ||--o{ fato_vendas : data
    fato_compras ||--o| fato_estoque_lotes : "gera"
    fato_estoque_lotes ||--o{ fato_perda : baixa
    fato_estoque_lotes ||--o| prev_lotes : "projeção FEFO"
    dim_produtos ||--o{ prev_produto_loja : prevê
```
