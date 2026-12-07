# Medidas DAX — FRIOMAX Analytics

> Dados 100% fictícios. Medidas escritas para o modelo descrito em [`dashboard_guide.md`](dashboard_guide.md).
> **Renomeie as tabelas no Power Query** (clique direito → Renomear) para que as medidas funcionem sem alteração:

| Origem (PostgreSQL)              | Nome no Power BI |
|----------------------------------|------------------|
| `dim_produtos`                   | `Produtos`       |
| `dim_lojas`                      | `Lojas`          |
| `dim_calendario`                 | `Calendario`     |
| `fato_vendas`                    | `Vendas`         |
| `fato_perda`                     | `Perdas`         |
| `vw_classificacao_produto_loja`  | `Classificacao`  |
| `vw_lotes_analise`               | `Lotes`          |
| `vw_reposicao`                   | `Reposicao`      |
| `vw_vendas_previsao_mensal`      | `VendasPrev`     |

Crie uma tabela vazia `_Medidas` (Inserir dados → nome `_Medidas`) e guarde todas as medidas nela.

**Regra de ouro do modelo:** o estoque, o risco e a classificação são uma *foto* em 01/12/2026
(vêm de `Classificacao` e `Lotes`). Os filtros de **período** (Calendario) afetam *vendas e perdas*,
não a foto do estoque. As janelas de giro (Set–Nov/2026 × Set–Nov/2025) são fixas e ignoram o seletor de período.

---

## 1. Estoque e capital investido (custo de aquisição)

```dax
Valor Estoque = SUM ( Classificacao[valor_estoque] )

Qtd Estoque = SUM ( Classificacao[estoque_qtd] )

Produtos em Estoque =
CALCULATE ( DISTINCTCOUNT ( Classificacao[id_produto] ), Classificacao[estoque_qtd] > 0 )

Participacao no Estoque % =
DIVIDE ( [Valor Estoque], CALCULATE ( [Valor Estoque], ALLSELECTED ( Produtos ) ) )

Cobertura Dias =
DIVIDE ( SUM ( Classificacao[estoque_qtd] ), SUM ( Classificacao[dem_prev_90d] ) / 90 )
```

## 2. Classificação, risco e excesso

```dax
Itens Criticos =
CALCULATE ( COUNTROWS ( Classificacao ), Classificacao[classificacao] = "CRÍTICO" )

Produtos Criticos =
CALCULATE ( DISTINCTCOUNT ( Classificacao[id_produto] ), Classificacao[classificacao] = "CRÍTICO" )

Valor em Risco = SUM ( Classificacao[valor_risco] )          -- vencimento projetado (FEFO)

Qtd em Risco = SUM ( Classificacao[qtd_risco] )

Valor Excedente = SUM ( Classificacao[valor_excedente] )

Valor Saudavel =
CALCULATE ( [Valor Estoque], Classificacao[classificacao] = "SAUDÁVEL" )

Pct Estoque Saudavel = DIVIDE ( [Valor Saudavel], CALCULATE ( [Valor Estoque], ALLSELECTED ( Classificacao ) ) )

Valor Risco Ruptura =
CALCULATE ( [Valor Estoque], Classificacao[classificacao] = "REPOSIÇÃO" )

Valor Sem Giro =
CALCULATE ( [Valor Estoque], Classificacao[classificacao] = "SEM GIRO" )

-- Classe do produto = a mais severa entre as lojas selecionadas (SEM GIRO só se todas)
Ordem Pior Classe = MIN ( Classificacao[ordem_classificacao] )

Classe Produto =
SWITCH ( [Ordem Pior Classe],
    1, "CRÍTICO", 2, "REPOSIÇÃO", 3, "ATENÇÃO", 4, "SAUDÁVEL", 5, "SEM GIRO", "—" )

Cor Classe =       -- usar em Formatação condicional > Valor do campo
SWITCH ( [Classe Produto],
    "CRÍTICO", "#C0392B", "REPOSIÇÃO", "#E67E22", "ATENÇÃO", "#F1C40F",
    "SAUDÁVEL", "#2E8B57", "SEM GIRO", "#7F8C8D", "#BDC3C7" )

Recomendacao =
CONCATENATEX (
    Classificacao,
    Classificacao[nome_unidade] & ": " & Classificacao[recomendacao],
    UNICHAR ( 10 ) & UNICHAR ( 10 ),
    Classificacao[ordem_classificacao], ASC
)
```

## 3. Vencimento e perdas (grão: lote)

```dax
Lotes Ativos = COUNTROWS ( Lotes )

Qtd Lote = SUM ( Lotes[quantidade_atual] )

Venda Prevista ate Validade = SUM ( Lotes[venda_prevista_ate_validade] )

Qtd Lote em Risco = SUM ( Lotes[qtd_em_risco] )

Valor Lote em Risco = SUM ( Lotes[valor_em_risco] )

Menor Prazo Validade = MIN ( Lotes[dias_restantes] )

Lotes com Risco =
CALCULATE ( COUNTROWS ( Lotes ), Lotes[status_risco] <> "SEM RISCO" )

Lotes Vencendo 30d =
CALCULATE ( COUNTROWS ( Lotes ), Lotes[dias_restantes] <= 30 )

Valor Vencendo 30d =
CALCULATE ( SUM ( Lotes[valor_total_estoque] ), Lotes[dias_restantes] <= 30 )

Perdas Realizadas = SUM ( Perdas[valor_financeiro_perda] )

Perdas por Vencimento =
CALCULATE ( [Perdas Realizadas], Perdas[motivo_perda] = "Vencimento" )
```

## 4. Vendas, giro e comparação anual

```dax
Qtd Vendida = SUM ( Vendas[quantidade_vendida] )

Receita = SUM ( Vendas[receita] )

CMV = SUM ( Vendas[custo_total_mercadoria_vendida] )

Margem Bruta % = DIVIDE ( [Receita] - [CMV], [Receita] )

-- janelas fixas (ignoram o seletor de período)
Qtd Set-Nov 2026 =
CALCULATE ( [Qtd Vendida], REMOVEFILTERS ( Calendario ), Calendario[periodo_analise] = "Atual (Set-Nov/2026)" )

Qtd Set-Nov 2025 =
CALCULATE ( [Qtd Vendida], REMOVEFILTERS ( Calendario ), Calendario[periodo_analise] = "Anterior (Set-Nov/2025)" )

Giro Medio Mensal 2026 = DIVIDE ( [Qtd Set-Nov 2026], 3 )

Giro Medio Mensal 2025 = DIVIDE ( [Qtd Set-Nov 2025], 3 )

Variacao Giro % = DIVIDE ( [Giro Medio Mensal 2026], [Giro Medio Mensal 2025] ) - 1

Receita Set-Nov 2026 =
CALCULATE ( [Receita], REMOVEFILTERS ( Calendario ), Calendario[periodo_analise] = "Atual (Set-Nov/2026)" )

Receita Set-Nov 2025 =
CALCULATE ( [Receita], REMOVEFILTERS ( Calendario ), Calendario[periodo_analise] = "Anterior (Set-Nov/2025)" )

Variacao Receita % = DIVIDE ( [Receita Set-Nov 2026], [Receita Set-Nov 2025] ) - 1

Qtd Vendida Ano Anterior =       -- linha de comparação na evolução mensal (Calendario marcada como tabela de datas)
CALCULATE ( [Qtd Vendida], SAMEPERIODLASTYEAR ( Calendario[data] ) )

Tendencia Demanda =
SWITCH ( TRUE (),
    ISBLANK ( [Variacao Giro %] ), "SEM BASE",
    [Variacao Giro %] >= 0.10, "CRESCIMENTO",
    [Variacao Giro %] <= -0.10, "QUEDA",
    "ESTÁVEL" )
```

## 5. Previsão de demanda

```dax
Qtd Prevista =
CALCULATE ( SUM ( VendasPrev[quantidade] ), VendasPrev[tipo] = "Previsto" )

Qtd Realizada =
CALCULATE ( SUM ( VendasPrev[quantidade] ), VendasPrev[tipo] = "Realizado" )

Demanda Prevista 90d = SUM ( Classificacao[dem_prev_90d] )
```
> Para o gráfico "Realizado × Previsto" use `VendasPrev[ano_mes]` no eixo e `VendasPrev[tipo]` na legenda com a medida `Quantidade = SUM(VendasPrev[quantidade])`.

## 6. Compras e reposição

```dax
Itens Reposicao =
CALCULATE ( COUNTROWS ( Classificacao ), Classificacao[classificacao] = "REPOSIÇÃO" )

Produtos Reposicao =
CALCULATE ( DISTINCTCOUNT ( Classificacao[id_produto] ), Classificacao[classificacao] = "REPOSIÇÃO" )

Qtd Compra Recomendada = SUM ( Classificacao[qtd_compra_recomendada] )

Valor Reposicao = SUM ( Classificacao[valor_reposicao] )

Demanda Lead Time = SUM ( Classificacao[dem_prev_lead] )

Estoque Disponivel = SUM ( Classificacao[estoque_qtd] ) + SUM ( Classificacao[em_transito] )
```

## 7. Textos dinâmicos para cartões

```dax
Titulo Produto = SELECTEDVALUE ( Produtos[nome_produto], "Selecione um produto" )
    & IF ( HASONEVALUE ( Produtos[sku] ), "  |  " & SELECTEDVALUE ( Produtos[sku] ), "" )

Resumo Executivo =
"Capital em estoque: R$ " & FORMAT ( [Valor Estoque], "#,##0" ) &
" | Em risco de vencer: R$ " & FORMAT ( [Valor em Risco], "#,##0" ) &
" | Compra recomendada: R$ " & FORMAT ( [Valor Reposicao], "#,##0" )
```
