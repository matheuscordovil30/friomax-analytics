# Regras de negócio

> Dados 100% fictícios (simulados). Data de referência: **01/12/2026** (vendas e estoque fechados em 30/11/2026).
> Todos os limites abaixo ficam na tabela `param_regras` (origem: `python/demand_forecast.py`) e são lidos pelas views.

## 1. Definições

| Conceito | Regra |
|---|---|
| **Capital em estoque** | Σ `quantidade_atual × custo_unitario` dos lotes com status `Ativo` (custo de aquisição, nunca preço de venda). |
| **Giro médio mensal atual** | Quantidade vendida de 01/09/2026 a 30/11/2026 ÷ 3. |
| **Giro médio do ano anterior** | Quantidade vendida de 01/09/2025 a 30/11/2025 ÷ 3. |
| **Variação %** | `giro atual / giro anterior − 1` (vazio se o anterior for 0). |
| **Tendência** | CRESCIMENTO se variação ≥ +10%; QUEDA se ≤ −10%; ESTÁVEL; SEM GIRO se não houve venda em Set–Nov/2026. |
| **FEFO** | First Expired, First Out: a demanda prevista consome primeiro o lote de vencimento mais próximo. |
| **Venda prevista até a validade (lote)** | Quantidade do lote que a demanda diária prevista (× fator conservador 0,90) consegue consumir antes do vencimento, na ordem FEFO. |
| **Quantidade em risco (lote)** | `quantidade_atual − venda prevista até a validade` (o que sobra e vence). Valor em risco = quantidade em risco × custo do lote. |
| **Dias restantes** | `data_validade − 01/12/2026`. Lote com 0 dia vence na própria data de referência (não é mais vendável em 01/12). |
| **Em trânsito** | Compras feitas até 30/11 com recebimento previsto em/após 01/12/2026 (ainda não são lotes). |
| **Cobertura (dias)** | `estoque / (demanda prevista de 90 dias / 90)`. |
| **Quantidade excedente** | `max(qtd em risco de vencimento, estoque − demanda prevista de 90 dias, 0)`; valor excedente a custo médio do estoque. |
| **Demanda no prazo de reposição** | Demanda diária prevista somada ao longo dos `prazo_reposicao_dias` do produto. |
| **Estoque mínimo** | Unidades mínimas **por loja** (campo de `dim_produtos`). |

## 2. Classificação (produto × loja) — ordem de prioridade

A classificação é calculada por **produto × loja** (os lotes de cada loja são independentes) e usa o risco **por lote** agregado. Regras avaliadas **em ordem**; a primeira que for verdadeira vence — isso impede classificações contraditórias.

| Prioridade | Classe | Condição |
|---|---|---|
| 1 | **SEM GIRO** | Nenhuma venda em Set–Nov/2026 (com ou sem estoque). |
| 2 | **CRÍTICO** | Valor em risco de vencimento ≥ **R$ 1.000** **e** ≥ **25%** da quantidade em estoque. |
| 3 | **REPOSIÇÃO** | `estoque + em trânsito ≤ demanda prevista no prazo de reposição + estoque mínimo`. |
| 4 | **ATENÇÃO** | Qualquer quantidade em risco de vencimento (abaixo do limite crítico) **ou** queda de giro ≤ −20% vs. ano anterior **ou** cobertura > 90 dias. |
| 5 | **SAUDÁVEL** | Nenhuma das anteriores. |

Consequências documentadas:
- Um item CRÍTICO nunca é REPOSIÇÃO ao mesmo tempo (se há excesso vencendo, a ação é suspender compras).
- **Visão por produto** (todas as lojas): usa-se a classe mais severa entre as lojas (CRÍTICO > REPOSIÇÃO > ATENÇÃO > SAUDÁVEL); SEM GIRO só aparece se *todas* as lojas estiverem sem giro.
- Excesso de capital **sem** risco de vencimento (produto congelado de validade longa com cobertura > 90 dias) é **ATENÇÃO**, não CRÍTICO: o dinheiro está parado, mas o produto não vence dentro da cobertura.

## 3. Indicadores financeiros do estoque

| Indicador | Definição |
|---|---|
| Valor total do estoque | Σ valor dos lotes ativos a custo. |
| Valor em risco de vencimento | Σ valor em risco dos lotes (projeção FEFO). |
| Valor excedente | Σ valor excedente (sobrepõe-se ao valor em risco; não somar os dois). |
| Valor saudável | Valor em estoque dos itens SAUDÁVEL. |
| Valor com risco de ruptura | Valor em estoque dos itens REPOSIÇÃO. |
| Participação do produto | Valor do produto ÷ valor total. |

O valor por **classificação** soma exatamente o valor total (cada item tem uma única classe).

## 4. Recomendação de compra (itens REPOSIÇÃO)

`qtd recomendada = ⌈ demanda prevista em (prazo de reposição + dias de cobertura-alvo) + estoque mínimo − estoque − em trânsito ⌉`
com cobertura-alvo = menor entre 30 dias e 40% do prazo de validade médio do produto (evita comprar mais do que cabe na validade).
Valor estimado = quantidade × custo unitário atual do cadastro.

## 5. Recomendações automáticas
Textos gerados na view `vw_classificacao_produto_loja` (coluna `recomendacao`) a partir de classe + números do item
(quantidade/valor em risco, dias para vencer, cobertura, demanda do lead time, quantidade a comprar). Não há texto aleatório.

## 6. Regras de coerência dos dados simulados
- Todo estoque nasce de uma compra recebida (lote) e é consumido por vendas (FEFO) ou perdas.
- Lote vencido é baixado integralmente na data de validade e gera perda `Vencimento`; demais perdas (avaria etc.) são pequenas e aleatórias.
- Nenhuma venda após 30/11/2026. Vendas limitadas ao estoque disponível (rupturas geram venda perdida *não registrada*).
- O Centro de Distribuição existe em `dim_lojas` (`tipo_unidade`), mas as compras são recebidas diretamente pelas lojas; o CD não possui lotes nem vendas.
