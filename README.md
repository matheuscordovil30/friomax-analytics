# 🧊 FRIOMAX Analytics — Inteligência de Estoque, Giro e Prevenção de Perdas

> **Projeto de portfólio de Dados / BI / Analytics.** Solução ponta a ponta (Python → PostgreSQL/SQL → Streamlit) que mostra a um gestor
> **onde está o dinheiro parado em estoque, o que vai vencer, o que precisa ser comprado e qual ação tomar** — com detalhamento até o lote.
>
> ⚠️ **Empresa e dados fictícios.** A FRIOMAX DISTRIBUIDORA não existe; todos os dados foram gerados por simulação (SEED = 42). Nenhum resultado representa uma empresa real.

[![Demo Streamlit](https://img.shields.io/badge/Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/)
[![Portfólio](https://img.shields.io/badge/Apresentação-GitHub%20Pages-1F5FAD)](https://matheuscordovil30.github.io/friomax-analytics/)
![Python](https://img.shields.io/badge/Python-3.10+-blue) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14+-336791) ![License](https://img.shields.io/badge/License-MIT-green)

| 🔗 Link | |
|---|---|
| **Dashboard online (Streamlit)** | https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/ |
| **Resumo executivo (GitHub Pages)** | https://matheuscordovil30.github.io/friomax-analytics/resumo-executivo/ |
| **Página de apresentação (GitHub Pages)** | https://matheuscordovil30.github.io/friomax-analytics/ |

## Sumário
1. [Apresentação](#1-apresentação) · 2. [Problema empresarial](#2-problema-empresarial) · 3. [Objetivos](#3-objetivos) · 4. [Tecnologias e bibliotecas](#4-tecnologias-e-bibliotecas)
5. [Arquitetura](#5-arquitetura) · 6. [Metodologia](#6-metodologia) · 7. [Indicadores](#7-indicadores) · 8. [Resultados e aplicações práticas](#8-resultados-e-aplicações-práticas)
9. [Prints do dashboard](#9-prints-do-dashboard) · 10. [Estrutura dos arquivos](#10-estrutura-dos-arquivos) · 11. [Como executar](#11-como-executar) · 12. [Validação](#12-validação) · 13. [Limitações](#13-limitações-e-premissas)

## 1. Apresentação
A FRIOMAX DISTRIBUIDORA (fictícia) vende frios, queijos, laticínios, carnes, pescados e vegetais congelados em **3 lojas** abastecidas por **1 centro de distribuição**.
O projeto simula 24 meses de operação (dez/2024–nov/2026; **≈78 mil vendas, 7,5 mil lotes, 40 produtos**) e constrói uma camada analítica que calcula
**giro, previsão de demanda, risco de vencimento por lote (FEFO), classificação automática dos produtos e recomendações de ação**, publicada como app web em Streamlit.

## 2. Problema empresarial
Falta de controle estratégico do estoque de perecíveis: compras acima da demanda, produtos que vencem antes de serem vendidos, capital parado,
perdas por vencimento, rupturas convivendo com excesso e compras feitas sem olhar o histórico nem o giro.

## 3. Objetivos
- Medir o **capital imobilizado** (a custo de aquisição) por produto, categoria e loja.
- **Projetar quanto de cada lote será vendido até a validade** e quanto vai vencer (valor em risco).
- Classificar cada produto×loja em **CRÍTICO, ATENÇÃO, SAUDÁVEL, REPOSIÇÃO ou SEM GIRO**, sem contradições.
- Indicar **o que comprar, quanto e quando**, e o que suspender.
- Entregar um dashboard executivo com navegação até o **lote individual**.

## 4. Tecnologias e bibliotecas
| Camada | Ferramenta | Uso no projeto |
|---|---|---|
| Linguagem | **Python 3.10+** | Simulação, validação, previsão, FEFO, exportação e app |
| Análise de dados | **pandas** | Leitura/transformação dos CSVs, agregações, giro, classificação de conferência, filtros do app |
| Cálculo numérico | **NumPy** | Simulação estocástica reprodutível (SEED), vetores de demanda diária |
| Banco de dados | **psycopg2** + **PostgreSQL** | Criação das tabelas, carga, views analíticas e exportação do snapshot |
| Consulta | **SQL** (CTEs, window functions, `FILTER`, `ROLLUP`) | 12 consultas de negócio + 9 views com as regras de classificação e recomendação |
| App web | **Streamlit** | Dashboard interativo publicado no Streamlit Community Cloud |
| Visualização | **Plotly Express** | Gráficos interativos do app |
| Biblioteca padrão | `json`, `pathlib`, `datetime`, `collections.deque`, `math`, `re`, `os` | Snapshot JSON, caminhos, calendário, janela móvel de histórico na simulação |
| Front-end | **HTML / CSS / JavaScript** | Dashboard HTML offline complementar e página de apresentação (GitHub Pages) |
| Versionamento | **Git / GitHub** | Código, documentação e publicação |

## 5. Arquitetura
```mermaid
flowchart LR
    A[generate_dataset.py] --> B[(CSVs)] --> C[data_validation.py]
    B --> D[demand_forecast.py] --> E[(prev_*.csv)]
    B & E --> F[load_to_postgres.py] --> G[(PostgreSQL)] --> H[[Views SQL]]
    H --> K[export_snapshot.py] --> L[(dashboard_snapshot.json)] --> M[App Streamlit]
    H --> J[build_html_dashboard.py] --> N[HTML complementar]
```
Modelo estrela: `dim_produtos`, `dim_lojas`, `dim_calendario` + `fato_vendas`, `fato_compras`, `fato_estoque_lotes`, `fato_perda` e tabelas analíticas `prev_*` / `param_regras`.
O app Streamlit **não recalcula indicadores**: lê o snapshot das views SQL. Detalhes: [`documentation/architecture.md`](documentation/architecture.md) · [`documentation/data_dictionary.md`](documentation/data_dictionary.md).

## 6. Metodologia
1. **Simulação diária** coerente: todo estoque nasce de uma compra (lote) e sai por venda FEFO ou perda.
2. **Previsão de demanda** simples e explicável: **nível** (giro médio Set–Nov/2026) × **sazonalidade** por categoria (ano anterior, limitada a [0,6; 1,6]) × **tendência amortecida** (metade da variação anual).
3. **Projeção FEFO por lote**: a demanda diária prevista (× 0,90, conservador) consome os lotes por ordem de validade; a sobra no vencimento é a *quantidade em risco*.
4. **Classificação em ordem de prioridade** (a primeira regra verdadeira vence):

| # | Classe | Regra resumida |
|---|---|---|
| 1 | SEM GIRO | Nenhuma venda em Set–Nov/2026 |
| 2 | CRÍTICO | Valor em risco de vencimento ≥ R$ 1.000 **e** ≥ 25% do estoque |
| 3 | REPOSIÇÃO | Estoque + em trânsito ≤ demanda do prazo de reposição + mínimo |
| 4 | ATENÇÃO | Algum risco de vencimento, **ou** queda ≥ 20% vs. 2025, **ou** cobertura > 90 dias |
| 5 | SAUDÁVEL | Demais casos |

5. **Recomendações textuais** geradas pela view `vw_classificacao_produto_loja` a partir dos cálculos.
6. **Validação** automática e conferência cruzada SQL × Python (seção 12).

Mais em [`documentation/methodology.md`](documentation/methodology.md) e [`documentation/business_rules.md`](documentation/business_rules.md).

## 7. Indicadores
Valor do estoque (custo) total/categoria/produto/loja · participação % · giro médio mensal (Set–Nov/26 × Set–Nov/25) e variação % ·
demanda prevista (30/60/90 dias, prazo de reposição e 6 meses) · venda prevista até a validade por lote · quantidade e valor em risco ·
valor excedente · valor saudável · cobertura em dias · quantidade e valor de compra recomendada · perdas realizadas por motivo/loja.

## 8. Resultados e aplicações práticas
*Valores da execução simulada (SEED = 42) — servem para demonstrar o método, não descrevem uma empresa real. Detalhes em [`documentation/business_insights.md`](documentation/business_insights.md).*

| Indicador | Resultado |
|---|---|
| Capital em estoque (custo) | **R$ 300.066** |
| Estoque saudável | **18,2%** do valor |
| Valor em risco de vencimento (FEFO) | **R$ 62.916** (21% do estoque) |
| Itens CRÍTICOS / produtos | 11 itens / 6 produtos (R$ 54.053 em risco) |
| Itens em REPOSIÇÃO | 18 itens — compra estimada **R$ 67.910** |
| Concentração | Pescados = 44% do capital; Salmão Posta = 26% |
| Demanda Set–Nov/26 vs. 25 | volume **−0,3%**, receita **+4,0%** |

**Decisões que a solução suporta:** suspender compras dos itens críticos e com cobertura > 90 dias · ação comercial nos lotes que vencem em ≤ 15 dias ·
emitir compra de reposição para os itens sinalizados · dimensionar compras pelo histórico (ponto de pedido + validade) · revisar itens sem giro.

## 9. Prints do dashboard
Capturas reais do app Streamlit ([abrir demo](https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/)):

| Visão executiva | Risco de vencimento |
|---|---|
| ![Visão executiva](documentation/screenshots/streamlit_01_visao_executiva.png) | ![Risco de vencimento](documentation/screenshots/streamlit_02_risco_vencimento.png) |
| **Giro e demanda** | **Reposição** |
| ![Giro e demanda](documentation/screenshots/streamlit_03_giro_demanda.png) | ![Reposição](documentation/screenshots/streamlit_04_reposicao.png) |
| **Produto e lotes** | **Recomendações** |
| ![Produto e lotes](documentation/screenshots/streamlit_05_produto_lotes.png) | ![Recomendações](documentation/screenshots/streamlit_06_recomendacoes.png) |

Dashboard HTML complementar (offline): [`html/friomax_dashboard.html`](html/friomax_dashboard.html)
![HTML visão geral](documentation/screenshots/html_dashboard_visao_geral.png)

## 10. Estrutura dos arquivos
```
friomax-analytics/
├── README.md · LICENSE · requirements.txt · .env.example · .gitignore
├── streamlit_app.py   app Streamlit (lê data/dashboard_snapshot.json)
├── .streamlit/        config.toml (tema)
├── data/              CSVs simulados (produtos, lojas, calendario, vendas, estoque_lotes, compras, perdas)
│                      prev_*.csv · parametros.csv · classificacao_python.csv · cenarios_simulacao.csv
│                      dashboard_snapshot.json (saída das views SQL usada pelo Streamlit)
├── database/          create_tables.sql · load_data.sql · analytical_views.sql · analysis_queries.sql
├── python/            generate_dataset.py · data_validation.py · demand_forecast.py · load_to_postgres.py
│                      export_snapshot.py · export_executive_summary.py · build_html_dashboard.py · dashboard_template.html
├── html/              friomax_dashboard.html (dashboard complementar offline)
├── docs/              GitHub Pages: apresentação (index.html) · resumo-executivo/ · data/resumo_executivo.json
├── .github/workflows/ resumo-executivo.yml (regenera o JSON do resumo executivo)
└── documentation/     business_rules · data_dictionary · methodology · business_insights · architecture
                       execution_guide · project_presentation · delivery_checklist · screenshots/
```

## 11. Como executar
### Apenas o app Streamlit (não precisa de PostgreSQL)
```bash
git clone https://github.com/matheuscordovil30/friomax-analytics.git
cd friomax-analytics
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Abas: visão executiva · risco de vencimento · giro e demanda · reposição · produto e lotes · recomendações. Filtros por loja, categoria e produto.

### Pipeline completo (com PostgreSQL)
```bash
cp .env.example .env                       # edite as credenciais do seu PostgreSQL local (nunca versione o .env)
python python/generate_dataset.py          # (opcional) regera os CSVs — SEED=42
python python/demand_forecast.py           # previsão, FEFO, classificação
python python/data_validation.py           # 41 checagens → "41/41 checagens OK"
# crie o banco:  CREATE DATABASE friomax;
python python/load_to_postgres.py          # tabelas + carga + views
psql -d friomax -f database/analysis_queries.sql
python python/export_snapshot.py           # snapshot das views para o Streamlit
python python/build_html_dashboard.py      # (opcional) HTML complementar
python python/export_executive_summary.py  # JSON do resumo executivo (também roda no GitHub Actions)
```
Resumo executivo, prioridades de ação e regras financeiras: [`documentation/executive_summary.md`](documentation/executive_summary.md).
Guia completo e solução de problemas: [`documentation/execution_guide.md`](documentation/execution_guide.md).

## 12. Validação
`python python/data_validation.py` executa **41 checagens** (integridade referencial, datas, valores, conservação de estoque lote × vendas × perdas × compras, recálculo independente do giro, previsão × validade, coerência das classes).
A classificação das views SQL foi comparada com uma réplica em Python: **0 divergências em 120 itens**. Sem filtros, o app confere seus KPIs com `vw_kpis_executivos`.

## 13. Limitações e premissas
- **Dados simulados**; cenários de excesso, vencimento, ruptura e sem giro foram desenhados intencionalmente.
- Previsão simples, **sem backtest** e sem promoções/feriados móveis.
- Vendas em ruptura censuram a demanda real; prazo de reposição e custos constantes.
- Transferências entre lojas são apenas sugeridas no resumo executivo (sem custo de frete no dataset); receita não realizada ≠ lucro perdido.

## Créditos e aviso
Projeto de portfólio desenvolvido para fins educacionais e de demonstração.
**Aviso:** empresa, marcas, produtos, preços, vendas e estoques são **fictícios**; qualquer semelhança com a realidade é coincidência. Licença MIT.
