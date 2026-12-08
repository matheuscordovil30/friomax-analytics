# Dicionário de dados

Dados 100% fictícios. Banco PostgreSQL `friomax`; nomes de tabelas e colunas idênticos nos CSVs (`data/`), no SQL e no Python.

## Dimensões

### `dim_produtos` (`produtos.csv`) — 40 linhas
| Coluna | Tipo | Descrição |
|---|---|---|
| id_produto | int PK | Identificador |
| sku | varchar | Código SKU (`FMX-<CAT>-<nnn>`) |
| nome_produto, categoria, subcategoria, marca | texto | Cadastro (marcas fictícias) |
| unidade_medida | texto | `UN` |
| custo_unitario | numeric | Custo de aquisição **atual** (01/12/2026) |
| preco_venda | numeric | Preço de venda atual |
| estoque_minimo | int | Unidades mínimas **por loja** |
| prazo_validade_medio_dias | int | Validade média do produto |
| status_produto | texto | `Ativo` ou `Em descontinuação` |
| prazo_reposicao_dias | int | *(extra)* Lead time de compra |

### `dim_lojas` (`lojas.csv`) — 4 linhas
`id_loja`, `nome_unidade`, `tipo_unidade` (*extra*: `Loja` / `Centro de Distribuição`), `cidade`, `estado`, `regiao`.

### `dim_calendario` (`calendario.csv`) — 01/11/2024 a 31/12/2027
`data` PK, `dia`, `mes`, `ano`, `nome_mes`, `trimestre`, `ano_mes` (`AAAA-MM`), `dia_semana` (1=seg), `periodo_analise` (*extra*: `Atual (Set-Nov/2026)` / `Anterior (Set-Nov/2025)` / `Outros`).

## Fatos

### `fato_vendas` (`vendas.csv`) — 1 linha por produto × loja × dia com venda
`id_venda` PK, `data_venda`, `id_produto`, `id_loja`, `quantidade_vendida`, `preco_unitario_venda`,
`custo_unitario` (custo médio ponderado dos lotes consumidos, 4 casas), `receita` (= qtd × preço),
`custo_total_mercadoria_vendida` (soma exata dos custos dos lotes consumidos).

### `fato_estoque_lotes` (`estoque_lotes.csv`) — 1 linha por lote (histórico completo)
`id_lote` PK, `id_compra` (*extra*, FK), `id_produto`, `id_loja`, `data_entrada`, `data_fabricacao`, `data_validade`,
`quantidade_inicial`, `quantidade_atual` (saldo em 30/11/2026), `custo_unitario`, `valor_total_estoque` (= atual × custo),
`status_lote` (`Ativo` = saldo > 0; `Esgotado` = vendido; `Vencido` = baixado por validade).

### `fato_compras` (`compras.csv`)
`id_compra` PK, `data_compra`, `id_produto`, `id_loja`, `quantidade_comprada`, `custo_unitario`, `valor_total_compra`,
`data_prevista_recebimento`, `status_recebimento` (*extra*: `Recebida` / `Em trânsito`). Compras recebidas geram exatamente um lote com a mesma quantidade e custo.

### `fato_perda` (`perdas.csv`)
`id_perda` PK, `id_produto`, `id_lote` (FK), `id_loja`, `data_ocorrencia`, `quantidade_perdida`,
`motivo_perda` (`Vencimento`, `Avaria no transporte`, `Quebra da cadeia de frio`, `Embalagem danificada`), `valor_financeiro_perda` (= qtd × custo do lote).

## Saídas analíticas (geradas por `python/demand_forecast.py`)
| Tabela / CSV | Grão | Conteúdo |
|---|---|---|
| `prev_produto_loja` | produto × loja | vendas e giro (atual/anterior), variação, tendência, demanda prevista 30/60/90 dias, no prazo de reposição e no horizonte de compra |
| `prev_demanda_mensal` | produto × loja × mês | previsão mensal (Dez/2026–Mai/2027) |
| `prev_lotes` | lote ativo | dias restantes, venda prevista até a validade (FEFO), quantidade/valor/% em risco, `status_risco` (`SEM RISCO`, `RISCO PARCIAL` < 50%, `RISCO ALTO` ≥ 50%) |
| `param_regras` | parâmetro | datas e limites de negócio |
| `classificacao_python.csv` | produto × loja | réplica da classificação, só para conferência com o SQL |
| `cenarios_simulacao.csv` | produto × loja | cenário desenhado na simulação (só para conferência) |

## Views (consumidas pelo snapshot do Streamlit e pelo dashboard HTML)
| View | Grão | Uso |
|---|---|---|
| `vw_param` | 1 linha | parâmetros |
| `vw_giro_produto_loja` | produto × loja | giro atual/anterior, variação, receita, última venda |
| **`vw_classificacao_produto_loja`** | produto × loja | **visão principal**: estoque, valor, risco, excedente, cobertura, classe, compra recomendada, recomendação |
| `vw_lotes_analise` | lote ativo | FEFO, faixa de vencimento, risco por lote |
| `vw_classificacao_produto` | produto | consolidado de todas as lojas (classe mais severa) |
| `vw_reposicao` | produto × loja | apenas itens REPOSIÇÃO |
| `vw_vendas_previsao_mensal` | produto × loja × mês | realizado + previsto |
| `vw_perdas_resumo` | mês × loja × produto × motivo | perdas realizadas |
| `vw_kpis_executivos` | 1 linha | KPIs da visão executiva |

### Relacionamentos
```
dim_produtos 1─* fato_vendas / fato_compras / fato_estoque_lotes / fato_perda / prev_* / views
dim_lojas    1─* fato_vendas / fato_compras / fato_estoque_lotes / fato_perda / prev_* / views
dim_calendario 1─* fato_vendas.data_venda, fato_compras.data_compra, fato_perda.data_ocorrencia
fato_compras 1─1 fato_estoque_lotes (id_compra) ; fato_estoque_lotes 1─* fato_perda ; fato_estoque_lotes 1─1 prev_lotes
```
