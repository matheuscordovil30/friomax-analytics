# Metodologia

> Dados simulados. A previsão é propositalmente simples e explicável — adequada a um primeiro projeto de BI, não a uma operação real.

## 1. Geração dos dados (`python/generate_dataset.py`)
Simulação **dia a dia** de 01/12/2024 a 30/11/2026 para 40 produtos × 3 lojas (120 séries):
1. **Demanda diária** = `venda_base × porte_da_loja × sazonalidade(categoria, mês) × dia_da_semana × tendência`, sorteada por Poisson.
2. **Política de compra** (semanal): se o saldo (estoque + em trânsito) cai abaixo do ponto de pedido (`prazo de reposição + 4 dias` de demanda), compra até cobrir `prazo + 7 + 4 dias`. A taxa de demanda é a média das últimas 8 semanas ajustada pela sazonalidade do mês futuro.
3. **Lotes**: cada compra recebida vira um lote com fabricação, validade (± 5% do prazo médio) e custo próprios. Vendas consomem lotes em FEFO; no dia da validade o saldo é baixado como perda.
4. **Cenários intencionais** (apenas a partir de out–nov/2026, exceto demanda): `EXC` compra ~120 dias de cobertura; `VENC` compra até 2× a validade; `RUPT` para de comprar em 05/11; `SEMG` tem demanda zerada a partir de meados de agosto; `CRESC`/`QUEDA` alteram a demanda em até ±45% vs. 2025; `SAUD` segue a política normal. Cada cenário de estoque vale para ~85% das lojas do produto. O mapa produto×loja → cenário está em `data/cenarios_simulacao.csv` (usado só para conferência).
5. Preços/custos sobem ~10% ao longo dos 24 meses (inflação simulada). Custo de venda = custo médio ponderado dos lotes consumidos.

Reprodutível: `SEED = 42`.

## 2. Giro e variação
`giro atual = Σ vendas(set–nov/2026) / 3`, `giro anterior = Σ vendas(set–nov/2025) / 3`, `variação = atual/anterior − 1`.
Calculado em Python (`prev_produto_loja.csv`) e recalculado de forma independente em SQL (`vw_giro_produto_loja`) e em `data_validation.py`.

## 3. Previsão de demanda (por produto × loja)
Horizonte diário de 420 dias a partir de 01/12/2026.

```
demanda_dia(t) = giro_atual × S[categoria, mês(t)] / dias_do_mês(t) × (1 + 0,5 × g × t/365)
```
- **Nível** = `giro_atual` (média mensal de Set–Nov/2026: histórico recente).
- **Sazonalidade `S`**: por **categoria** (mais estável que por produto). `S[mês] = vendas da categoria no mês (ciclo Dez/2024–Nov/2025) ÷ média mensal de Set–Nov/2025`, limitada a [0,6; 1,6]. Usa o ano anterior como referência do padrão sazonal.
- **Tendência `g`** = variação % vs. mesmo período do ano anterior, limitada a ±50%; **amortecida** — projeta-se só metade do crescimento/queda anual, de forma linear (evita extrapolar tendências).
- Produtos sem venda em Set–Nov/2026 têm previsão **zero**.
- Saídas: `prev_demanda_mensal.csv` (6 meses), `prev_produto_loja.csv` (30/60/90 dias, prazo de reposição, horizonte de compra).

## 4. Projeção de vencimento por lote (FEFO)
Para cada produto × loja, com os lotes ativos ordenados por validade:
```
para cada dia k = 0 … 419 após 01/12/2026:
    1. lotes com (dias_restantes ≤ k) vencem: o saldo restante é "quantidade em risco"
    2. demanda do dia = demanda_dia(k) × 0,90      # fator conservador
    3. a demanda consome os lotes na ordem de validade (FEFO)
```
- A demanda prevista **não é tratada como venda garantida**: ela só consome o que existe, lote a lote, e a sobra de um lote que vence **não** é redistribuída para trás (só lotes ainda válidos recebem a demanda seguinte).
- `venda_prevista_ate_validade` = o que cada lote consegue vender antes de vencer; `qtd_em_risco = qtd_atual − venda_prevista`.
- O **fator conservador 0,90** reduz a demanda em 10% só nesta análise, porque errar para menos custa pouco (alerta antecipado) e errar para mais esconde perda.

## 5. Premissas
1. O padrão sazonal do ano anterior se repete; promoções, feriados móveis (Páscoa), clima e preço de concorrentes não são modelados.
2. A demanda é a mesma em todos os dias do mês (sem efeito dia da semana na previsão).
3. Vendas históricas = demanda; **rupturas censuram a demanda** (itens em ruptura em nov/2026 podem ter demanda real maior que a medida).
4. Prazo de reposição e custo constantes; recebimento no prazo.
5. Compras em trânsito entram no cálculo de reposição, mas **não** na projeção de vencimento (ainda não são lotes).
6. Validade do lote é conhecida e fixa; sem transferência entre lojas.

## 6. Limitações
- **Sem backtest**: a acurácia da previsão não foi medida (próximo passo natural: prever Set–Nov/2026 com dados até Ago/2026 e medir WAPE/viés).
- Sazonalidade estimada com **um** ciclo anual; categorias com picos pontuais (ex.: Pescados na Páscoa) ficam sensíveis a esse ano.
- Previsão pontual, sem intervalo de confiança.
- Os limites de classificação (R$ 1.000, 25%, 90 dias, −20%) são ajustáveis, mas não foram calibrados por otimização.
- Como os dados são simulados com cenários desenhados para aparecerem, os resultados **demonstram o método**, não descobertas sobre uma empresa real.

## 7. Validação (`python/data_validation.py`)
41 checagens: chaves/FKs, datas (sem vendas após 30/11/2026), valores (receita, CMV, perdas), **conservação do estoque**
(`Σ qtd inicial − Σ vendas − Σ perdas = Σ qtd atual` em todas as 120 combinações), compras × lotes, recálculo independente do giro,
venda prevista ≤ saldo do lote, soma das vendas previstas ≤ demanda acumulada, e coerência das classes (CRÍTICO realmente com risco,
REPOSIÇÃO realmente abaixo do ponto de pedido etc.). Além disso, a **classificação das views SQL foi comparada com a réplica em Python:
0 divergências em 120 itens** (classe, quantidade e valor de compra).
