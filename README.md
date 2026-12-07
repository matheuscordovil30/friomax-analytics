# 🧊 FRIOMAX Analytics — Inteligência de Estoque, Giro e Prevenção de Perdas

> **Projeto de portfólio de BI / Análise de Dados.** Solução ponta a ponta (Python → PostgreSQL/SQL → Streamlit / Power BI) que mostra a um gestor
> **onde está o dinheiro parado em estoque, o que vai vencer, o que precisa ser comprado e qual ação tomar** — com drill-down até o lote.
>
> ⚠️ **Todos os dados são fictícios**, gerados por simulação. A empresa FRIOMAX DISTRIBUIDORA não existe. Nenhum resultado representa uma empresa real.

![Python](https://img.shields.io/badge/Python-3.10+-blue) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14+-336791) ![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B) ![Power BI](https://img.shields.io/badge/Power%20BI-Desktop-F2C811) ![License](https://img.shields.io/badge/License-MIT-green)

## Sumário
1. [Descrição executiva](#1-descrição-executiva)
2. [Problema empresarial](#2-problema-empresarial)
3. [Objetivos](#3-objetivos)
4. [Tecnologias](#4-tecnologias-utilizadas)
5. [Arquitetura](#5-arquitetura-da-solução)
6. [Modelo de dados](#6-modelo-de-dados)
7. [Regras de negócio](#7-regras-de-negócio)
8. [Indicadores](#8-indicadores-desenvolvidos)
9. [Metodologia de previsão](#9-metodologia-de-previsão)
10. [Estrutura de pastas](#10-estrutura-de-pastas)
11. [Como executar](#11-como-executar)
12. [Conectar ao PostgreSQL e atualizar o Power BI](#12-conectar-ao-postgresql-e-atualizar-o-power-bi)
13. [Principais análises](#13-principais-análises)
14. [Recomendações de negócio](#14-recomendações-de-negócio)
15. [Limitações e premissas](#15-limitações-e-premissas)
16. [Prints do dashboard](#16-prints-do-dashboard)
17. [Validação](#17-validação)
18. [Créditos e aviso](#18-créditos-e-aviso)

## 1. Descrição executiva
A FRIOMAX DISTRIBUIDORA (fictícia) vende frios, queijos, laticínios, carnes, pescados e vegetais congelados em **3 lojas** abastecidas por **1 centro de distribuição**.
O projeto simula 24 meses de operação (dez/2024–nov/2026; **78 mil vendas, 7,5 mil lotes**, 40 produtos) e constrói uma camada analítica que calcula **giro, previsão de demanda, risco de vencimento por lote (FEFO), classificação automática dos produtos e recomendações de ação**.

## 2. Problema empresarial
Falta de controle estratégico do estoque: compras acima da demanda, produtos que vencem antes de serem vendidos, capital parado, perdas por vencimento, rupturas, compras sem olhar o histórico e nenhuma visibilidade do giro.

## 3. Objetivos
- Medir o **capital imobilizado** (a custo de aquisição) por produto, categoria e loja.
- **Projetar quanto de cada lote será vendido até a validade** e quanto vai vencer (valor em risco).
- Classificar cada produto×loja em **CRÍTICO, ATENÇÃO, SAUDÁVEL, REPOSIÇÃO ou SEM GIRO**, sem contradições.
- Indicar **o que comprar, quanto e quando**, e o que suspender.
- Entregar um dashboard executivo com navegação até o **lote individual**.

## 4. Tecnologias utilizadas
| Camada | Ferramenta | Uso |
|---|---|---|
| Dados | **Python** (pandas, numpy) | Simulação diária, validação, previsão, FEFO |
| Armazenamento | **PostgreSQL** | Modelo relacional, views, regras de negócio |
| Consulta | **SQL** (CTEs, window functions, FILTER, ROLLUP) | 12 consultas de negócio + 9 views |
| Visualização | **Power BI Desktop** + DAX | Dashboard principal (5 páginas) |
| App web | **Streamlit** + **Plotly** | Dashboard interativo com filtros, detalhamento por lote e recomendações |
| Complemento | **HTML/CSS/JS** | Dashboard offline complementar e página de portfólio (GitHub Pages) |
| Ferramentas | Git/GitHub, Mermaid | Versionamento e diagramas |

## 5. Arquitetura da solução
```mermaid
flowchart LR
    A[generate_dataset.py] --> B[(CSVs)] --> C[data_validation.py]
    B --> D[demand_forecast.py] --> E[(prev_*.csv)]
    B & E --> F[load_to_postgres.py] --> G[(PostgreSQL)] --> H[[Views]] --> I[Power BI]
    H --> J[HTML complementar] --> K[export_snapshot.py] --> L[(dashboard_snapshot.json)] --> M[Streamlit]
```
Detalhes e decisões: [`documentation/architecture.md`](documentation/architecture.md).

## 6. Modelo de dados
Esquema estrela: `dim_produtos`, `dim_lojas`, `dim_calendario` + `fato_vendas`, `fato_compras`, `fato_estoque_lotes`, `fato_perda`, e tabelas de saída analítica `prev_produto_loja`, `prev_demanda_mensal`, `prev_lotes`, `param_regras`.
Dicionário completo e relacionamentos: [`documentation/data_dictionary.md`](documentation/data_dictionary.md).

## 7. Regras de negócio
Classificação avaliada **em ordem de prioridade** (a primeira regra verdadeira vence, evitando contradições):

| # | Classe | Regra resumida |
|---|---|---|
| 1 | SEM GIRO | Nenhuma venda em Set–Nov/2026 |
| 2 | CRÍTICO | Valor em risco de vencimento ≥ R$ 1.000 **e** ≥ 25% do estoque |
| 3 | REPOSIÇÃO | Estoque + em trânsito ≤ demanda do prazo de reposição + mínimo |
| 4 | ATENÇÃO | Algum risco de vencimento, **ou** queda ≥ 20% vs. 2025, **ou** cobertura > 90 dias |
| 5 | SAUDÁVEL | Demais casos |

Regras completas: [`documentation/business_rules.md`](documentation/business_rules.md).

## 8. Indicadores desenvolvidos
Valor do estoque (custo) total/categoria/produto · participação % · giro médio mensal (Set–Nov/26 × Set–Nov/25) · variação % · demanda prevista (30/60/90 dias e 6 meses) · venda prevista até a validade por lote · quantidade e valor em risco · valor excedente · valor saudável · valor com risco de ruptura · cobertura em dias · quantidade e valor de compra recomendada · perdas realizadas por motivo/loja.
Medidas DAX: [`powerbi/medidas_dax.md`](powerbi/medidas_dax.md).

## 9. Metodologia de previsão
Simples e explicável: **nível** = giro médio de Set–Nov/2026; **sazonalidade** por categoria (ano anterior); **tendência amortecida** (metade da variação anual); projeção diária por produto×loja. A demanda é distribuída entre os lotes em **FEFO** — vendas só consomem o que existe, lote a lote, e a sobra no vencimento vira "quantidade em risco" (com fator conservador 0,90).
Detalhes, premissas e limites: [`documentation/methodology.md`](documentation/methodology.md).

## 10. Estrutura de pastas
```
FRIOMAX_ANALYTICS/
├── README.md · LICENSE · requirements.txt · .env.example · .gitignore
├── streamlit_app.py  app Streamlit (lê data/dashboard_snapshot.json)
├── .streamlit/       config.toml (tema)
├── database/        create_tables.sql · load_data.sql · analytical_views.sql · analysis_queries.sql
├── data/            produtos · lojas · calendario · vendas · estoque_lotes · compras · perdas (.csv)
│                    prev_*.csv · parametros.csv · classificacao_python.csv · cenarios_simulacao.csv
│                    dashboard_snapshot.json (saída das views SQL usada pelo Streamlit)
├── python/          generate_dataset.py · data_validation.py · demand_forecast.py
│                    load_to_postgres.py · build_html_dashboard.py · dashboard_template.html · export_snapshot.py
├── powerbi/         medidas_dax.md · dashboard_guide.md · friomax_theme.json
├── html/            friomax_dashboard.html (complementar)
├── portfolio/       página estática de apresentação (index.html · style.css · script.js · img/)
└── documentation/   business_rules · data_dictionary · methodology · business_insights · architecture
                     execution_guide · project_presentation · delivery_checklist · screenshots/
```

## 11. Como executar
```bash
pip install -r requirements.txt
cp .env.example .env                       # edite PGPASSWORD
python python/generate_dataset.py          # (opcional) regera os CSVs — SEED=42
python python/demand_forecast.py           # previsão, FEFO, classificação
python python/data_validation.py           # 41 checagens → "41/41 checagens OK"
# crie o banco:  CREATE DATABASE friomax;
python python/load_to_postgres.py          # tabelas + carga + views
psql -d friomax -f database/analysis_queries.sql
python python/build_html_dashboard.py      # (opcional) HTML complementar
python python/export_snapshot.py           # snapshot das views para o Streamlit
```

### Aplicação Streamlit
Não precisa de PostgreSQL: o app lê `data/dashboard_snapshot.json` (saída das views SQL; nenhum indicador é recalculado).
```bash
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Abas: visão executiva · risco de vencimento · giro e demanda · reposição · produto e lotes · recomendações. Filtros por loja, categoria e produto. Sem filtros, o app confere automaticamente os KPIs com `vw_kpis_executivos`.

**Streamlit Community Cloud:** New app → repositório `friomax-analytics` → branch `main` → main file `streamlit_app.py`.
Guia completo e solução de problemas: [`documentation/execution_guide.md`](documentation/execution_guide.md).

## 12. Conectar ao PostgreSQL e atualizar o Power BI
1. Configure `.env` (host, porta, banco, usuário, senha) — **nunca** suba esse arquivo.
2. Power BI Desktop → **Obter dados → PostgreSQL** → `localhost:5432` / `friomax` → modo *Importar* → selecione as tabelas/views listadas em [`powerbi/dashboard_guide.md`](powerbi/dashboard_guide.md).
3. Importe o tema `powerbi/friomax_theme.json`, crie as relações e cole as medidas DAX.
4. Após rodar novamente os scripts: **Página Inicial → Atualizar**.

## 13. Principais análises
*(valores desta execução simulada, SEED=42 — detalhes em [`documentation/business_insights.md`](documentation/business_insights.md))*

| Indicador | Resultado |
|---|---|
| Capital em estoque (custo) | **R$ 300.066** |
| Estoque saudável | **18,2%** do valor |
| Valor em risco de vencimento (FEFO) | **R$ 62.916** (21% do estoque) |
| Itens CRÍTICOS / produtos | 11 itens / 6 produtos (R$ 54.053 em risco) |
| Itens em REPOSIÇÃO | 18 itens — compra estimada **R$ 67.910** |
| Concentração | Pescados = 44% do capital; Salmão Posta = 26% |
| Demanda Set–Nov/26 vs. 25 | volume **−0,3%**, receita **+4,0%** |

## 14. Recomendações de negócio
Suspender compras dos itens críticos e de cobertura > 90 dias · agir comercialmente nos lotes que vencem em ≤ 15 dias · emitir compra de reposição para os 18 itens · dimensionar compras pelo histórico (ponto de pedido + validade) · revisar itens sem giro.
As recomendações por produto×loja são geradas pela view `vw_classificacao_produto_loja` a partir dos cálculos (coluna `recomendacao`).

## 15. Limitações e premissas
- **Dados simulados**; cenários de excesso, vencimento, ruptura e sem giro foram desenhados intencionalmente.
- Previsão simples (nível + sazonalidade de 1 ano + tendência amortecida), **sem backtest** e sem promoções/feriados móveis.
- Vendas em ruptura censuram a demanda real; prazo de reposição e custos constantes; sem transferência entre lojas.
- O arquivo `.pbix` **não foi gerado automaticamente**: o dashboard é construído seguindo `powerbi/dashboard_guide.md`. Um dashboard HTML complementar (testado) acompanha o projeto.

## 16. Prints do dashboard
### Aplicação Streamlit (capturas reais)
![Visão executiva](documentation/screenshots/streamlit_01_visao_executiva.png)
![Risco de vencimento](documentation/screenshots/streamlit_02_risco_vencimento.png)
![Giro e demanda](documentation/screenshots/streamlit_03_giro_demanda.png)
![Reposição](documentation/screenshots/streamlit_04_reposicao.png)
![Produto e lotes](documentation/screenshots/streamlit_05_produto_lotes.png)
![Recomendações](documentation/screenshots/streamlit_06_recomendacoes.png)

### Dashboard HTML complementar (capturas reais)
![HTML visão geral](documentation/screenshots/html_dashboard_visao_geral.png)
![HTML detalhe do produto](documentation/screenshots/html_dashboard_detalhe_produto.png)

> Prints do Power BI: capturar seguindo [`documentation/screenshots/README.md`](documentation/screenshots/README.md) (o `.pbix` não é gerado automaticamente).

### Página de portfólio
Página estática em [`portfolio/`](portfolio/) publicada via GitHub Pages em repositório público separado (apenas apresentação e imagens).

## 17. Validação
`python python/data_validation.py` executa 41 checagens (integridade referencial, datas, valores, **conservação de estoque lote×vendas×perdas×compras**, recálculo independente do giro, previsão × validade, coerência das classes).
A classificação das views SQL foi comparada com uma réplica em Python: **0 divergências em 120 itens**.

## 18. Créditos e aviso
Projeto de portfólio desenvolvido para fins educacionais e de demonstração, com apoio do Claude (Anthropic) na construção do código e da documentação.
**Aviso:** empresa, marcas, produtos, preços, vendas e estoques são **fictícios**; qualquer semelhança com a realidade é coincidência. Licença MIT.
