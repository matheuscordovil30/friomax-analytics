-- FRIOMAX DISTRIBUIDORA - Views analíticas (consumidas pelo export_snapshot.py / Streamlit e pelo dashboard HTML). Dados SIMULADOS.
-- Ordem de precedência da classificação: SEM GIRO > CRÍTICO > REPOSIÇÃO > ATENÇÃO > SAUDÁVEL
-- (regras e limites em param_regras; detalhes em documentation/business_rules.md)

DROP VIEW IF EXISTS vw_kpis_executivos, vw_reposicao, vw_classificacao_produto, vw_lotes_analise,
                    vw_classificacao_produto_loja, vw_giro_produto_loja, vw_perdas_resumo,
                    vw_vendas_previsao_mensal, vw_param CASCADE;

CREATE OR REPLACE FUNCTION fmt_brl(n NUMERIC) RETURNS TEXT AS $$
    SELECT 'R$ ' || translate(to_char(COALESCE(n, 0), 'FM999,999,990.00'), ',.', '.,')
$$ LANGUAGE sql IMMUTABLE;

-- ---------------------------------------------------------------------------------------------
-- Parâmetros em uma única linha
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_param AS
SELECT MAX(CASE WHEN chave = 'data_referencia'   THEN valor END)::DATE    AS data_ref,
       MAX(CASE WHEN chave = 'janela_atual_ini'  THEN valor END)::DATE    AS atual_ini,
       MAX(CASE WHEN chave = 'janela_atual_fim'  THEN valor END)::DATE    AS atual_fim,
       MAX(CASE WHEN chave = 'janela_ant_ini'    THEN valor END)::DATE    AS ant_ini,
       MAX(CASE WHEN chave = 'janela_ant_fim'    THEN valor END)::DATE    AS ant_fim,
       MAX(CASE WHEN chave = 'cobertura_max_dias' THEN valor END)::NUMERIC AS cobertura_max_dias,
       MAX(CASE WHEN chave = 'crit_valor_min'    THEN valor END)::NUMERIC AS crit_valor_min,
       MAX(CASE WHEN chave = 'crit_pct_min'      THEN valor END)::NUMERIC AS crit_pct_min,
       MAX(CASE WHEN chave = 'atencao_queda_yoy' THEN valor END)::NUMERIC AS atencao_queda_yoy,
       MAX(CASE WHEN chave = 'limite_tendencia_alta'  THEN valor END)::NUMERIC AS lim_alta,
       MAX(CASE WHEN chave = 'limite_tendencia_queda' THEN valor END)::NUMERIC AS lim_queda
FROM param_regras;

-- ---------------------------------------------------------------------------------------------
-- Giro médio mensal (Set-Nov/2026 vs Set-Nov/2025) por produto x loja
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_giro_produto_loja AS
WITH prm AS (SELECT * FROM vw_param),
v AS (
    SELECT fv.id_produto, fv.id_loja,
           SUM(fv.quantidade_vendida) FILTER (WHERE fv.data_venda BETWEEN prm.atual_ini AND prm.atual_fim) AS qtd_atual,
           SUM(fv.quantidade_vendida) FILTER (WHERE fv.data_venda BETWEEN prm.ant_ini   AND prm.ant_fim)   AS qtd_ant,
           SUM(fv.receita)            FILTER (WHERE fv.data_venda BETWEEN prm.atual_ini AND prm.atual_fim) AS receita_atual,
           SUM(fv.receita)            FILTER (WHERE fv.data_venda BETWEEN prm.ant_ini   AND prm.ant_fim)   AS receita_ant,
           MAX(fv.data_venda) AS ultima_venda
    FROM fato_vendas fv CROSS JOIN prm
    GROUP BY fv.id_produto, fv.id_loja
)
SELECT p.id_produto, l.id_loja,
       COALESCE(v.qtd_atual, 0)                         AS vendas_3m_atual,
       COALESCE(v.qtd_ant, 0)                           AS vendas_3m_anterior,
       ROUND(COALESCE(v.qtd_atual, 0) / 3.0, 2)         AS giro_medio_atual,
       ROUND(COALESCE(v.qtd_ant, 0) / 3.0, 2)           AS giro_medio_anterior,
       CASE WHEN COALESCE(v.qtd_ant, 0) > 0
            THEN ROUND(COALESCE(v.qtd_atual, 0)::NUMERIC / v.qtd_ant - 1, 4) END AS variacao_pct,
       COALESCE(v.receita_atual, 0)                     AS receita_3m_atual,
       COALESCE(v.receita_ant, 0)                       AS receita_3m_anterior,
       v.ultima_venda
FROM dim_produtos p
CROSS JOIN dim_lojas l
LEFT JOIN v ON v.id_produto = p.id_produto AND v.id_loja = l.id_loja
WHERE l.tipo_unidade = 'Loja';

-- ---------------------------------------------------------------------------------------------
-- Classificação + recomendação por produto x loja (visão principal do dashboard)
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_classificacao_produto_loja AS
WITH prm AS (SELECT * FROM vw_param),
est AS (   -- estoque por produto x loja considerando cada lote ativo
    SELECT e.id_produto, e.id_loja,
           SUM(e.quantidade_atual)             AS estoque_qtd,
           SUM(e.valor_total_estoque)          AS valor_estoque,
           COUNT(*)                            AS qtd_lotes,
           COALESCE(SUM(pl.qtd_em_risco), 0)   AS qtd_risco,
           COALESCE(SUM(pl.valor_em_risco), 0) AS valor_risco,
           MIN(e.data_validade)                AS proxima_validade
    FROM fato_estoque_lotes e
    LEFT JOIN prev_lotes pl ON pl.id_lote = e.id_lote
    WHERE e.status_lote = 'Ativo'
    GROUP BY e.id_produto, e.id_loja
),
tr AS (    -- compras já feitas e ainda não recebidas na data de referência
    SELECT c.id_produto, c.id_loja, SUM(c.quantidade_comprada) AS em_transito
    FROM fato_compras c CROSS JOIN prm
    WHERE c.data_prevista_recebimento >= prm.data_ref
    GROUP BY c.id_produto, c.id_loja
),
calc AS (
    SELECT g.id_produto, g.id_loja, p.sku, p.nome_produto, p.categoria, p.subcategoria, lj.nome_unidade,
           p.estoque_minimo, p.prazo_reposicao_dias, p.custo_unitario AS custo_atual,
           g.vendas_3m_atual, g.vendas_3m_anterior, g.giro_medio_atual, g.giro_medio_anterior, g.variacao_pct,
           pr.tendencia, pr.dem_prev_30d, pr.dem_prev_60d, pr.dem_prev_90d, pr.dem_prev_lead, pr.dem_prev_compra,
           COALESCE(e.estoque_qtd, 0)    AS estoque_qtd,
           COALESCE(e.valor_estoque, 0)  AS valor_estoque,
           COALESCE(e.qtd_lotes, 0)      AS qtd_lotes,
           COALESCE(e.qtd_risco, 0)      AS qtd_risco,
           COALESCE(e.valor_risco, 0)    AS valor_risco,
           e.proxima_validade,
           COALESCE(t.em_transito, 0)    AS em_transito,
           CASE WHEN COALESCE(e.estoque_qtd, 0) > 0 THEN e.qtd_risco / e.estoque_qtd ELSE 0 END AS pct_risco,
           CASE WHEN pr.dem_prev_90d > 0 THEN COALESCE(e.estoque_qtd, 0) / (pr.dem_prev_90d / 90.0) END AS cobertura_dias,
           prm.data_ref, prm.cobertura_max_dias, prm.crit_valor_min, prm.crit_pct_min, prm.atencao_queda_yoy
    FROM vw_giro_produto_loja g
    JOIN dim_produtos p   ON p.id_produto = g.id_produto
    JOIN dim_lojas lj     ON lj.id_loja   = g.id_loja
    JOIN prev_produto_loja pr ON pr.id_produto = g.id_produto AND pr.id_loja = g.id_loja
    LEFT JOIN est e ON e.id_produto = g.id_produto AND e.id_loja = g.id_loja
    LEFT JOIN tr  t ON t.id_produto = g.id_produto AND t.id_loja = g.id_loja
    CROSS JOIN prm
),
cls AS (
    SELECT c.*,
        CASE
            WHEN vendas_3m_atual = 0                                                     THEN 'SEM GIRO'
            WHEN valor_risco >= crit_valor_min AND pct_risco >= crit_pct_min             THEN 'CRÍTICO'
            WHEN estoque_qtd + em_transito <= dem_prev_lead + estoque_minimo             THEN 'REPOSIÇÃO'
            WHEN qtd_risco > 0
              OR COALESCE(variacao_pct, 0) <= atencao_queda_yoy
              OR COALESCE(cobertura_dias, 0) > cobertura_max_dias                        THEN 'ATENÇÃO'
            ELSE 'SAUDÁVEL'
        END AS classificacao
    FROM calc c
)
SELECT id_produto, id_loja, sku, nome_produto, categoria, subcategoria, nome_unidade,
       classificacao,
       CASE classificacao WHEN 'CRÍTICO' THEN 1 WHEN 'REPOSIÇÃO' THEN 2 WHEN 'ATENÇÃO' THEN 3
                          WHEN 'SAUDÁVEL' THEN 4 ELSE 5 END                           AS ordem_classificacao,
       estoque_qtd, valor_estoque, qtd_lotes, em_transito, estoque_minimo, prazo_reposicao_dias,
       proxima_validade, (proxima_validade - data_ref)                                AS dias_ate_proximo_vencimento,
       giro_medio_atual, giro_medio_anterior, variacao_pct, tendencia, vendas_3m_atual, vendas_3m_anterior,
       dem_prev_30d, dem_prev_60d, dem_prev_90d, dem_prev_lead, dem_prev_compra,
       ROUND(cobertura_dias, 1)                                                       AS cobertura_dias,
       ROUND(qtd_risco, 1)                                                            AS qtd_risco,
       ROUND(valor_risco, 2)                                                          AS valor_risco,
       ROUND(pct_risco, 4)                                                            AS pct_risco,
       ROUND(GREATEST(qtd_risco, estoque_qtd - dem_prev_90d, 0), 1)                   AS qtd_excedente,
       ROUND(GREATEST(qtd_risco, estoque_qtd - dem_prev_90d, 0)
             * CASE WHEN estoque_qtd > 0 THEN valor_estoque / estoque_qtd ELSE 0 END, 2) AS valor_excedente,
       CASE WHEN classificacao = 'REPOSIÇÃO'
            THEN CEIL(GREATEST(0, dem_prev_compra + estoque_minimo - estoque_qtd - em_transito)) ELSE 0 END AS qtd_compra_recomendada,
       CASE WHEN classificacao = 'REPOSIÇÃO'
            THEN ROUND(CEIL(GREATEST(0, dem_prev_compra + estoque_minimo - estoque_qtd - em_transito)) * custo_atual, 2)
            ELSE 0 END                                                                AS valor_reposicao,
       CASE classificacao
         WHEN 'CRÍTICO' THEN
            'CRÍTICO: ' || ROUND(qtd_risco)::INT || ' un. (' || fmt_brl(valor_risco) || ') não serão vendidas até o vencimento'
            || ' (lote mais próximo vence em ' || (proxima_validade - data_ref) || ' dia(s)). Suspender novas compras,'
            || ' priorizar a saída FEFO e avaliar promoção ou transferência entre lojas.'
         WHEN 'REPOSIÇÃO' THEN
            'REPOSIÇÃO: estoque + trânsito (' || (estoque_qtd + em_transito)::INT || ' un.) não cobre a demanda do prazo de reposição ('
            || ROUND(dem_prev_lead)::INT || ' un. em ' || prazo_reposicao_dias || ' dias) + estoque mínimo. Iniciar compra de '
            || CEIL(GREATEST(0, dem_prev_compra + estoque_minimo - estoque_qtd - em_transito))::INT || ' un. ('
            || fmt_brl(CEIL(GREATEST(0, dem_prev_compra + estoque_minimo - estoque_qtd - em_transito)) * custo_atual) || ').'
         WHEN 'SEM GIRO' THEN
            CASE WHEN estoque_qtd > 0 THEN
                'SEM GIRO: sem vendas em Set–Nov/2026 e ' || estoque_qtd::INT || ' un. (' || fmt_brl(valor_estoque)
                || ') paradas. Suspender compras e avaliar liquidação, devolução ao fornecedor ou baixa.'
            ELSE 'SEM GIRO: sem vendas em Set–Nov/2026 e sem estoque. Avaliar descontinuar o item nesta loja.' END
         WHEN 'ATENÇÃO' THEN
            CASE WHEN qtd_risco > 0 THEN
                'ATENÇÃO: risco parcial de vencimento (' || ROUND(qtd_risco)::INT || ' un., ' || fmt_brl(valor_risco)
                || '). Priorizar FEFO e avaliar ação comercial no lote mais próximo do vencimento.'
            WHEN COALESCE(cobertura_dias, 0) > cobertura_max_dias THEN
                'ATENÇÃO: estoque cobre ' || ROUND(cobertura_dias)::INT || ' dias de demanda (limite ' || cobertura_max_dias::INT
                || '). Reduzir ou suspender compras até normalizar o capital parado (' || fmt_brl(valor_estoque) || ').'
            ELSE 'ATENÇÃO: giro caiu ' || ABS(ROUND(variacao_pct * 100))::INT
                || '% vs. o ano anterior. Revisar parâmetros e volumes de compra.' END
         ELSE 'SAUDÁVEL: estoque compatível com a demanda projetada (cobertura de ' || ROUND(COALESCE(cobertura_dias, 0))::INT
              || ' dias). Manter a política de compra atual.'
       END AS recomendacao
FROM cls;

-- ---------------------------------------------------------------------------------------------
-- Lotes ativos com projeção FEFO (grão: lote)
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_lotes_analise AS
SELECT e.id_lote, e.id_produto, p.sku, p.nome_produto, p.categoria, e.id_loja, lj.nome_unidade,
       e.data_entrada, e.data_fabricacao, e.data_validade,
       pl.dias_restantes,
       CASE WHEN pl.dias_restantes <= 7  THEN '0-7 dias'
            WHEN pl.dias_restantes <= 15 THEN '8-15 dias'
            WHEN pl.dias_restantes <= 30 THEN '16-30 dias'
            WHEN pl.dias_restantes <= 60 THEN '31-60 dias'
            ELSE 'Mais de 60 dias' END                                   AS faixa_vencimento,
       ROW_NUMBER() OVER (PARTITION BY e.id_produto, e.id_loja ORDER BY e.data_validade, e.id_lote) AS ordem_fefo,
       e.quantidade_inicial, e.quantidade_atual, e.custo_unitario, e.valor_total_estoque,
       pl.venda_prevista_ate_validade, pl.qtd_em_risco, pl.valor_em_risco, pl.pct_em_risco, pl.status_risco,
       c.classificacao AS classificacao_produto_loja
FROM fato_estoque_lotes e
JOIN prev_lotes pl ON pl.id_lote = e.id_lote
JOIN dim_produtos p ON p.id_produto = e.id_produto
JOIN dim_lojas lj ON lj.id_loja = e.id_loja
JOIN vw_classificacao_produto_loja c ON c.id_produto = e.id_produto AND c.id_loja = e.id_loja
WHERE e.status_lote = 'Ativo';

-- ---------------------------------------------------------------------------------------------
-- Visão consolidada por produto (todas as lojas). Classe = a mais severa entre as lojas;
-- SEM GIRO só se TODAS as lojas estiverem sem giro (ordem 5 é a menos prioritária).
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_classificacao_produto AS
WITH agg AS (
    SELECT id_produto, sku, nome_produto, categoria, subcategoria,
           SUM(estoque_qtd) AS estoque_qtd, SUM(valor_estoque) AS valor_estoque, SUM(qtd_lotes) AS qtd_lotes,
           SUM(em_transito) AS em_transito, SUM(qtd_risco) AS qtd_risco, SUM(valor_risco) AS valor_risco,
           SUM(qtd_excedente) AS qtd_excedente, SUM(valor_excedente) AS valor_excedente,
           SUM(giro_medio_atual) AS giro_medio_atual, SUM(giro_medio_anterior) AS giro_medio_anterior,
           SUM(qtd_compra_recomendada) AS qtd_compra_recomendada, SUM(valor_reposicao) AS valor_reposicao,
           MIN(proxima_validade) AS proxima_validade, MIN(ordem_classificacao) AS ordem_classificacao
    FROM vw_classificacao_produto_loja GROUP BY 1, 2, 3, 4, 5
),
worst AS (
    SELECT DISTINCT ON (id_produto) id_produto, classificacao, recomendacao
    FROM vw_classificacao_produto_loja
    ORDER BY id_produto, ordem_classificacao, valor_risco DESC, valor_estoque DESC
)
SELECT a.*, w.classificacao,
       CASE WHEN a.giro_medio_anterior > 0 THEN ROUND(a.giro_medio_atual / a.giro_medio_anterior - 1, 4) END AS variacao_pct,
       ROUND(a.valor_estoque / NULLIF(SUM(a.valor_estoque) OVER (), 0), 4) AS participacao_valor_total,
       w.recomendacao
FROM agg a JOIN worst w USING (id_produto);

-- ---------------------------------------------------------------------------------------------
-- Compras e reposição
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_reposicao AS
SELECT id_produto, id_loja, sku, nome_produto, categoria, nome_unidade,
       estoque_qtd AS estoque_disponivel, em_transito, estoque_minimo, prazo_reposicao_dias,
       dem_prev_lead AS demanda_prevista_lead_time, dem_prev_compra AS demanda_prevista_horizonte,
       giro_medio_atual, tendencia, qtd_compra_recomendada, valor_reposicao, recomendacao
FROM vw_classificacao_produto_loja
WHERE classificacao = 'REPOSIÇÃO';

-- ---------------------------------------------------------------------------------------------
-- Vendas realizadas + previsão mensal (para o gráfico de evolução e projeção)
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_vendas_previsao_mensal AS
SELECT d.ano_mes, TO_DATE(d.ano_mes || '-01', 'YYYY-MM-DD') AS mes_inicio, v.id_produto, v.id_loja, 'Realizado'::TEXT AS tipo,
       SUM(v.quantidade_vendida)::NUMERIC AS quantidade, SUM(v.receita) AS receita
FROM fato_vendas v JOIN dim_calendario d ON d.data = v.data_venda
GROUP BY d.ano_mes, v.id_produto, v.id_loja
UNION ALL
SELECT ano_mes, mes_inicio, id_produto, id_loja, 'Previsto', qtd_prevista, NULL::NUMERIC
FROM prev_demanda_mensal;

-- ---------------------------------------------------------------------------------------------
-- Perdas realizadas
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_perdas_resumo AS
SELECT d.ano_mes, f.id_loja, lj.nome_unidade, p.categoria, p.id_produto, p.nome_produto, f.motivo_perda,
       SUM(f.quantidade_perdida) AS quantidade_perdida, SUM(f.valor_financeiro_perda) AS valor_perda
FROM fato_perda f
JOIN dim_calendario d ON d.data = f.data_ocorrencia
JOIN dim_lojas lj ON lj.id_loja = f.id_loja
JOIN dim_produtos p ON p.id_produto = f.id_produto
GROUP BY d.ano_mes, f.id_loja, lj.nome_unidade, p.categoria, p.id_produto, p.nome_produto, f.motivo_perda;

-- ---------------------------------------------------------------------------------------------
-- KPIs executivos (1 linha)
-- ---------------------------------------------------------------------------------------------
CREATE VIEW vw_kpis_executivos AS
SELECT ROUND(SUM(valor_estoque), 2)                                                    AS valor_total_estoque,
       COUNT(DISTINCT id_produto) FILTER (WHERE estoque_qtd > 0)                       AS produtos_em_estoque,
       COUNT(DISTINCT id_produto)                                                      AS produtos_total,
       COUNT(*) FILTER (WHERE classificacao = 'CRÍTICO')                               AS itens_criticos,
       COUNT(DISTINCT id_produto) FILTER (WHERE classificacao = 'CRÍTICO')             AS produtos_criticos,
       ROUND(SUM(valor_risco), 2)                                                      AS valor_em_risco_vencimento,
       ROUND(SUM(valor_excedente), 2)                                                  AS valor_excedente,
       COUNT(*) FILTER (WHERE classificacao = 'REPOSIÇÃO')                             AS itens_reposicao,
       ROUND(SUM(valor_estoque) FILTER (WHERE classificacao = 'REPOSIÇÃO'), 2)         AS valor_estoque_risco_ruptura,
       ROUND(SUM(valor_estoque) FILTER (WHERE classificacao = 'SAUDÁVEL'), 2)          AS valor_estoque_saudavel,
       ROUND(100.0 * SUM(valor_estoque) FILTER (WHERE classificacao = 'SAUDÁVEL') / SUM(valor_estoque), 1) AS pct_estoque_saudavel,
       ROUND(SUM(giro_medio_atual), 0)                                                 AS giro_medio_mensal_atual,
       ROUND(SUM(giro_medio_anterior), 0)                                              AS giro_medio_mensal_anterior,
       ROUND(100.0 * (SUM(giro_medio_atual) / SUM(giro_medio_anterior) - 1), 1)        AS variacao_giro_pct,
       ROUND(SUM(valor_reposicao), 2)                                                  AS valor_reposicao_estimado
FROM vw_classificacao_produto_loja;
