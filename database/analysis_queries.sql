-- FRIOMAX DISTRIBUIDORA - 12 consultas de negócio (dados SIMULADOS; data de referência 01/12/2026)
-- Pré-requisito: views de analytical_views.sql. Cada consulta é independente.

-- =============================================================================================
-- 1. Produtos com maior valor financeiro em estoque (custo de aquisição) e participação no total
-- =============================================================================================
SELECT nome_produto, categoria, estoque_qtd, valor_estoque,
       ROUND(100 * participacao_valor_total, 1) AS pct_do_total,
       ROUND(100 * SUM(participacao_valor_total) OVER (ORDER BY valor_estoque DESC), 1) AS pct_acumulado,
       classificacao
FROM vw_classificacao_produto
WHERE valor_estoque > 0
ORDER BY valor_estoque DESC
LIMIT 10;

-- =============================================================================================
-- 2. Produtos com MAIOR giro (média mensal Set-Nov/2026, todas as lojas)
-- =============================================================================================
SELECT nome_produto, categoria, ROUND(giro_medio_atual) AS giro_mensal_un, ROUND(giro_medio_anterior) AS giro_mensal_2025,
       ROUND(100 * variacao_pct, 1) AS variacao_pct
FROM vw_classificacao_produto
ORDER BY giro_medio_atual DESC
LIMIT 10;

-- =============================================================================================
-- 3. Produtos com MENOR giro (inclui os sem vendas)
-- =============================================================================================
SELECT nome_produto, categoria, ROUND(giro_medio_atual, 1) AS giro_mensal_un, estoque_qtd, valor_estoque
FROM vw_classificacao_produto
ORDER BY giro_medio_atual ASC, valor_estoque DESC
LIMIT 10;

-- =============================================================================================
-- 4. Produtos com EXCESSO de estoque (cobertura acima do limite ou quantidade em risco de vencer)
--    Excedente = maior entre (qtd em risco de vencimento) e (estoque - demanda prevista de 90 dias)
-- =============================================================================================
SELECT nome_produto, nome_unidade, estoque_qtd, cobertura_dias, qtd_excedente, valor_excedente, classificacao
FROM vw_classificacao_produto_loja
WHERE qtd_excedente > 0 AND classificacao IN ('CRÍTICO', 'ATENÇÃO')
ORDER BY valor_excedente DESC
LIMIT 15;

-- =============================================================================================
-- 5. Lotes próximos do vencimento (<= 30 dias) e quanto deles NÃO será vendido a tempo (FEFO)
-- =============================================================================================
SELECT nome_produto, nome_unidade, id_lote, data_validade, dias_restantes, quantidade_atual,
       venda_prevista_ate_validade, qtd_em_risco, valor_em_risco, status_risco
FROM vw_lotes_analise
WHERE dias_restantes <= 30
ORDER BY dias_restantes, valor_em_risco DESC;

-- =============================================================================================
-- 6. Quanto dinheiro está em risco de perda? (valor projetado por classificação e total)
-- =============================================================================================
SELECT classificacao, COUNT(*) AS itens, SUM(valor_estoque) AS valor_estoque,
       SUM(valor_risco) AS valor_em_risco_vencimento,
       ROUND(100 * SUM(valor_risco) / NULLIF(SUM(valor_estoque), 0), 1) AS pct_do_estoque
FROM vw_classificacao_produto_loja
GROUP BY ROLLUP (classificacao)
ORDER BY classificacao NULLS LAST;

-- =============================================================================================
-- 7. Produtos que precisam de reposição (estoque + trânsito <= demanda do lead time + mínimo)
-- =============================================================================================
SELECT nome_produto, nome_unidade, estoque_disponivel, em_transito, ROUND(demanda_prevista_lead_time) AS dem_lead_time,
       estoque_minimo, prazo_reposicao_dias, qtd_compra_recomendada, valor_reposicao
FROM vw_reposicao
ORDER BY valor_reposicao DESC;

-- =============================================================================================
-- 8. Categorias que concentram maior capital investido em estoque
-- =============================================================================================
SELECT categoria, SUM(valor_estoque) AS valor_estoque,
       ROUND(100 * SUM(valor_estoque) / SUM(SUM(valor_estoque)) OVER (), 1) AS pct_total,
       SUM(valor_risco) AS valor_em_risco, SUM(valor_excedente) AS valor_excedente
FROM vw_classificacao_produto_loja
GROUP BY categoria
ORDER BY valor_estoque DESC;

-- =============================================================================================
-- 9. Crescimento ou redução de vendas vs. ano anterior (Set-Nov/2026 x Set-Nov/2025), por produto
-- =============================================================================================
SELECT nome_produto, categoria, giro_medio_anterior AS giro_2025, giro_medio_atual AS giro_2026,
       ROUND(100 * variacao_pct, 1) AS variacao_pct,
       CASE WHEN variacao_pct >= 0.10 THEN 'CRESCIMENTO' WHEN variacao_pct <= -0.10 THEN 'QUEDA'
            WHEN variacao_pct IS NULL THEN 'SEM BASE' ELSE 'ESTÁVEL' END AS tendencia
FROM vw_classificacao_produto
ORDER BY variacao_pct DESC NULLS LAST;

-- =============================================================================================
-- 10. Lojas com maior risco de perdas: risco projetado (FEFO) + perdas realizadas nos últimos 12 meses
-- =============================================================================================
WITH risco AS (
    SELECT id_loja, nome_unidade, SUM(valor_estoque) AS valor_estoque, SUM(valor_risco) AS valor_risco_projetado
    FROM vw_classificacao_produto_loja GROUP BY id_loja, nome_unidade
),
real AS (
    SELECT f.id_loja, SUM(f.valor_financeiro_perda) AS perdas_12m,
           SUM(f.valor_financeiro_perda) FILTER (WHERE f.motivo_perda = 'Vencimento') AS perdas_vencimento_12m
    FROM fato_perda f CROSS JOIN vw_param p
    WHERE f.data_ocorrencia > p.data_ref - INTERVAL '12 months'
    GROUP BY f.id_loja
)
SELECT r.nome_unidade, r.valor_estoque, r.valor_risco_projetado,
       ROUND(100 * r.valor_risco_projetado / r.valor_estoque, 1) AS pct_estoque_em_risco,
       COALESCE(x.perdas_12m, 0) AS perdas_realizadas_12m, COALESCE(x.perdas_vencimento_12m, 0) AS perdas_vencimento_12m
FROM risco r LEFT JOIN real x USING (id_loja)
ORDER BY r.valor_risco_projetado DESC;

-- =============================================================================================
-- 11. Produtos sem vendas nos últimos 3 meses fechados (Set-Nov/2026) e capital parado
-- =============================================================================================
SELECT c.nome_produto, c.nome_unidade, c.estoque_qtd, c.valor_estoque, c.proxima_validade,
       g.ultima_venda, p.status_produto
FROM vw_classificacao_produto_loja c
JOIN vw_giro_produto_loja g USING (id_produto, id_loja)
JOIN dim_produtos p USING (id_produto)
WHERE c.vendas_3m_atual = 0
ORDER BY c.valor_estoque DESC;

-- =============================================================================================
-- 12. Prioridades de ação para Compras: o que COMPRAR e o que SUSPENDER, ordenado por valor
-- =============================================================================================
SELECT CASE WHEN classificacao = 'REPOSIÇÃO' THEN '1-COMPRAR' ELSE '2-SUSPENDER COMPRAS' END AS acao,
       nome_produto, nome_unidade, classificacao,
       CASE WHEN classificacao = 'REPOSIÇÃO' THEN valor_reposicao ELSE valor_excedente END AS valor_envolvido,
       recomendacao
FROM vw_classificacao_produto_loja
WHERE classificacao IN ('REPOSIÇÃO', 'CRÍTICO', 'SEM GIRO')
   OR (classificacao = 'ATENÇÃO' AND valor_excedente >= 1000)
ORDER BY acao, valor_envolvido DESC
LIMIT 30;
