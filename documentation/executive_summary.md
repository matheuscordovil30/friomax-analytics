# Resumo executivo (GitHub Pages)

> Empresa e dados fictícios. As recomendações são **sugestões baseadas nos dados**, não ações executadas.

**Página:** https://matheuscordovil30.github.io/friomax-analytics/resumo-executivo/
**Dashboard completo:** https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/

## Arquitetura

```
views SQL ──► data/dashboard_snapshot.json ──┬──► streamlit_app.py           (dashboard completo)
                                             └──► python/export_executive_summary.py
data/produtos.csv, prev_produto_loja.csv ───────►        │
                                                         ▼
                                       docs/data/resumo_executivo.json ──► docs/resumo-executivo/ (HTML/CSS/JS estático)
```

- O Streamlit e o resumo executivo leem **o mesmo snapshot** das views SQL. Nenhum indicador existente é recalculado.
- O exportador **confere** os KPIs com `vw_kpis_executivos` (mesma checagem do Streamlit) e interrompe a geração se houver divergência.
- O JavaScript apenas filtra, soma e conta valores já calculados.

## Listas

| Lista | Nível | Origem |
|---|---|---|
| Saudáveis | produto × loja | itens `SAUDÁVEL`; demanda até o vencimento = Σ venda prevista FEFO dos lotes |
| Reposição | produto × loja | itens `REPOSIÇÃO`; quantidade e valor sugeridos da view |
| Críticos | lote | lotes com quantidade em risco dos itens `CRÍTICO` (cada lote uma vez); custo unitário = valor ÷ quantidade do lote |

KPIs de produtos usam a **classe mais severa entre as lojas** (regra de `business_rules.md`), para que nenhum produto seja contado duas vezes.

## Campos derivados (únicos cálculos novos)

| Campo | Fórmula | Observação |
|---|---|---|
| Data estimada de ruptura | data de referência + cobertura em dias | cobertura = estoque ÷ demanda diária prevista (view); não considera a data de chegada do trânsito |
| Receita potencial não realizada | max(0, demanda no prazo de reposição − estoque − trânsito) × preço de venda | é faturamento, **não lucro**; supõe que o trânsito chega a tempo |
| Transferência entre lojas | unidades em risco numa loja alocadas à compra recomendada de outra loja do mesmo produto | cada unidade em risco é alocada uma única vez; sem custo de frete no dataset |
| Promoção | saldo em risco não alocado a transferência, lotes com validade > 0 dias | impacto = teto de perda evitável a custo |

Conferência: promoção + transferência + lotes que vencem na data de referência = valor total em risco de vencimento.

## Prioridades de ação
1. Excesso de estoque → reduzir/suspender compras (impacto: valor excedente a custo).
2. Transferência entre lojas / promoção → evitar vencimento.
3. Reposição → evitar ruptura (investimento a custo + receita potencial não realizada).
4. Valor comprometido por risco de vencimento, por categoria.
5. Atenção prioritária: itens CRÍTICOS com lote vencendo em até 30 dias, ou itens em REPOSIÇÃO cuja cobertura é menor que o prazo de reposição.

Totais de impacto são apresentados **separados por tipo** (custo × receita) e não devem ser somados entre blocos
(excedente e risco de vencimento se sobrepõem).

## Como atualizar os dados

**Automático (GitHub Actions):** `.github/workflows/resumo-executivo.yml` roda a cada push em `main` que altere `data/**`
ou o exportador (ou manualmente em *Actions → Atualizar resumo executivo → Run workflow*). Usa só a biblioteca padrão,
regenera o JSON e faz commit apenas se o conteúdo mudar. O GitHub Pages publica em seguida.

**Manual:**
```bash
python python/export_snapshot.py             # se as views SQL foram reprocessadas (requer PostgreSQL local)
python python/export_executive_summary.py    # gera docs/data/resumo_executivo.json
git add data docs/data && git commit -m "Atualiza dados" && git push
```
