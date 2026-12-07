# Principais análises e insights

> **Dados simulados.** Os números abaixo vêm de uma execução com `SEED = 42` e são reproduzíveis
> (`python/generate_dataset.py` → `demand_forecast.py` → PostgreSQL → `database/analysis_queries.sql`).
> Os cenários foram desenhados na simulação para que os problemas apareçam; os insights demonstram o método.

## 1. Onde está o dinheiro parado
- Capital em estoque (a custo): **R$ 300.066** em 191 lotes ativos.
- Só **18,2%** (R$ 54.669) está SAUDÁVEL. 41,6% (R$ 124.792) está em ATENÇÃO e 37,4% (R$ 112.307) em CRÍTICO.
- **Concentração:** Pescados Congelados = 44,0% do capital (R$ 132.123). Só **Salmão Posta 500g** = R$ 78.068 (**26%** do total); com Coxa e Sobrecoxa (R$ 43.163) e Camarão Cinza (R$ 41.436), três produtos somam 54%.
- Valor excedente (acima de 90 dias de demanda ou vencendo): R$ 88.428.

## 2. O que vai vencer
- Valor em risco de vencimento (projeção FEFO): **R$ 62.916 (21,0% do estoque)**.
- 86% disso (R$ 54.053) está em 11 itens produto×loja CRÍTICOS (6 produtos). O Salmão Posta responde por R$ 36.200 nas três lojas (cobertura de 168 a 228 dias; lotes vencem em ~76–79 dias).
- Perecíveis de validade curta (Peito de Peru, Lasanha Fresca, Iogurte Grego, Queijo Minas Frescal) têm lotes com risco nos próximos 30 dias: **46 lotes vencem em até 30 dias; 51 dos 191 lotes têm algum risco**.
- Perdas **realizadas** nos últimos 12 meses: R$ 24.888, **90% por vencimento** (R$ 22.389). Os campeões de perda são os mesmos perecíveis: Peito de Peru (R$ 5.643), Queijo Minas Frescal (R$ 5.075) e Iogurte Grego (R$ 3.504) — o problema é recorrente, não pontual.

## 3. O que falta (ruptura) — ao mesmo tempo em que sobra
- **18 itens produto×loja (11 produtos) precisam de reposição**; compra estimada de **R$ 67.910**. 12 desses 18 já estão com estoque zero.
- Maiores compras: Carne Moída Bovina (R$ 16.502 nas lojas Centro e Curitiba), Merluza Filé (R$ 18.018 nas 3 lojas), Batata Palito Pré-Frita (R$ 9.709) e Peito de Frango (R$ 7.810).
- Contraste central do projeto: R$ 88 mil de excesso convivendo com R$ 68 mil de compras urgentes → o capital está nos produtos errados; compras não seguem o histórico de vendas.

## 4. Demanda: estável no total, mas com mix muito diferente
- Volume Set–Nov/2026 vs. 2025: **−0,3%** (38.453 vs. 38.587 un./mês). Receita: **+4,0%** (R$ 1,81 mi vs. R$ 1,74 mi — efeito de preço). Margem bruta no período de 24 meses: 40,3%.
- **Crescimento (≥ +10%):** Linguiça Toscana +50,6%, Picanha +47,2%, Iogurte Integral +41,2%, Empanado de Peixe +36,0%, Batata Palito +32,6%, Requeijão +22,6%, Carne Moída +17,8%, Salada Higienizada +14,3%. Quatro deles (Carne Moída, Batata Palito, Linguiça Toscana e Salada Higienizada) aparecem em REPOSIÇÃO em pelo menos uma loja — a demanda cresce mais do que as compras acompanham.
- **Queda (≤ −10%):** Linguiça Suína −37,4%, Bacon −34,0%, Cream Cheese −33,4%, Brócolis −32,6%, Milho Verde −13,7%.
- **Sem giro (0 vendas em Set–Nov/2026):** Provolone, Nata Fresca, Costela Suína, Bacalhau e Espinafre — 15 itens produto×loja, R$ 4.464 parados em estoque (Provolone e Nata Fresca já estão zerados nas 3 lojas).

## 5. Lojas
| Loja | Estoque | Risco projetado | % em risco | Perdas 12m |
|---|---|---|---|---|
| Centro | R$ 131.477 | R$ 25.212 | 19,2% | R$ 11.269 |
| Campinas | R$ 109.022 | R$ 18.436 | 16,9% | R$ 7.078 |
| Curitiba | R$ 59.568 | R$ 19.269 | **32,3%** | R$ 6.541 |

Curitiba é a menor loja e tem a maior proporção de estoque em risco; vale investigar o dimensionamento das compras de perecíveis nessa unidade.

## 6. Recomendações de negócio
1. **Suspender compras** de Salmão Posta, Peito de Peru, Iogurte Grego, Queijo Minas Frescal, Lasanha, Salame (CRÍTICOS) e de Coxa e Sobrecoxa/Camarão (cobertura > 90 dias) até a cobertura normalizar.
2. **Ação comercial imediata** nos lotes com vencimento em até 15 dias (promoção, combos, transferência entre lojas) — priorizar a tabela da página 2 por valor em risco.
3. **Emitir compra de reposição** para os 18 itens em REPOSIÇÃO (R$ 67.910), começando por Carne Moída, Merluza e Queijo Prato (estoque zero, demanda crescente ou estável).
4. **Dimensionar compras pelo histórico**: ponto de pedido = demanda do prazo de reposição + mínimo, limitado a 40% da validade (regra usada neste projeto).
5. **Revisar o portfólio sem giro**: liquidar/devolver o estoque remanescente e decidir sobre a descontinuação (já sinalizados como "Em descontinuação").
6. **Investigar o dimensionamento das compras em Curitiba** (32,3% do estoque em risco): ajustar lotes de perecíveis ao porte da loja.

## 7. Limites deste conjunto de insights
Dados simulados; previsão sem backtest; o risco de vencimento depende da hipótese de demanda e do fator conservador (0,90) — ver `methodology.md`.
