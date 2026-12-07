-- FRIOMAX DISTRIBUIDORA - Esquema PostgreSQL (dados SIMULADOS)
-- Execute: psql -d friomax -f database/create_tables.sql   (ou python python/load_to_postgres.py)

DROP VIEW  IF EXISTS vw_kpis_executivos, vw_reposicao, vw_classificacao_produto, vw_lotes_analise,
                     vw_classificacao_produto_loja, vw_giro_produto_loja, vw_perdas_resumo,
                     vw_vendas_previsao_mensal, vw_param CASCADE;
DROP TABLE IF EXISTS prev_lotes, prev_demanda_mensal, prev_produto_loja, param_regras,
                     fato_perda, fato_compras, fato_estoque_lotes, fato_vendas,
                     dim_calendario, dim_lojas, dim_produtos CASCADE;

CREATE TABLE dim_produtos (
    id_produto                 INTEGER PRIMARY KEY,
    sku                        VARCHAR(20)  NOT NULL UNIQUE,
    nome_produto               VARCHAR(80)  NOT NULL,
    categoria                  VARCHAR(40)  NOT NULL,
    subcategoria               VARCHAR(40),
    marca                      VARCHAR(40),
    unidade_medida             VARCHAR(5)   NOT NULL,
    custo_unitario             NUMERIC(10,2) NOT NULL CHECK (custo_unitario > 0),
    preco_venda                NUMERIC(10,2) NOT NULL CHECK (preco_venda > custo_unitario),
    estoque_minimo             INTEGER NOT NULL,          -- por loja
    prazo_validade_medio_dias  INTEGER NOT NULL,
    status_produto             VARCHAR(30) NOT NULL,
    prazo_reposicao_dias       INTEGER NOT NULL           -- lead time de compra
);

CREATE TABLE dim_lojas (
    id_loja       INTEGER PRIMARY KEY,
    nome_unidade  VARCHAR(60) NOT NULL,
    tipo_unidade  VARCHAR(30) NOT NULL,                   -- Loja | Centro de Distribuição
    cidade        VARCHAR(40),
    estado        CHAR(2),
    regiao        VARCHAR(20)
);

CREATE TABLE dim_calendario (
    data             DATE PRIMARY KEY,
    dia              SMALLINT, mes SMALLINT, ano SMALLINT,
    nome_mes         VARCHAR(15),
    trimestre        SMALLINT,
    ano_mes          CHAR(7),
    dia_semana       SMALLINT,
    periodo_analise  VARCHAR(30)                          -- Atual (Set-Nov/2026) | Anterior (Set-Nov/2025) | Outros
);

CREATE TABLE fato_vendas (
    id_venda                       INTEGER PRIMARY KEY,
    data_venda                     DATE    NOT NULL REFERENCES dim_calendario(data),
    id_produto                     INTEGER NOT NULL REFERENCES dim_produtos(id_produto),
    id_loja                        INTEGER NOT NULL REFERENCES dim_lojas(id_loja),
    quantidade_vendida             INTEGER NOT NULL CHECK (quantidade_vendida > 0),
    preco_unitario_venda           NUMERIC(10,2) NOT NULL,
    custo_unitario                 NUMERIC(12,4) NOT NULL,
    receita                        NUMERIC(12,2) NOT NULL,
    custo_total_mercadoria_vendida NUMERIC(12,2) NOT NULL
);

CREATE TABLE fato_compras (
    id_compra                  INTEGER PRIMARY KEY,
    data_compra                DATE    NOT NULL REFERENCES dim_calendario(data),
    id_produto                 INTEGER NOT NULL REFERENCES dim_produtos(id_produto),
    id_loja                    INTEGER NOT NULL REFERENCES dim_lojas(id_loja),
    quantidade_comprada        INTEGER NOT NULL CHECK (quantidade_comprada > 0),
    custo_unitario             NUMERIC(10,2) NOT NULL,
    valor_total_compra         NUMERIC(12,2) NOT NULL,
    data_prevista_recebimento  DATE    NOT NULL,
    status_recebimento         VARCHAR(20) NOT NULL        -- Recebida | Em trânsito
);

CREATE TABLE fato_estoque_lotes (
    id_lote              INTEGER PRIMARY KEY,
    id_compra            INTEGER NOT NULL REFERENCES fato_compras(id_compra),
    id_produto           INTEGER NOT NULL REFERENCES dim_produtos(id_produto),
    id_loja              INTEGER NOT NULL REFERENCES dim_lojas(id_loja),
    data_entrada         DATE NOT NULL,
    data_fabricacao      DATE NOT NULL,
    data_validade        DATE NOT NULL,
    quantidade_inicial   INTEGER NOT NULL,
    quantidade_atual     INTEGER NOT NULL CHECK (quantidade_atual >= 0),
    custo_unitario       NUMERIC(10,2) NOT NULL,
    valor_total_estoque  NUMERIC(12,2) NOT NULL,
    status_lote          VARCHAR(20) NOT NULL,             -- Ativo | Esgotado | Vencido
    CHECK (data_validade > data_fabricacao)
);

CREATE TABLE fato_perda (
    id_perda               INTEGER PRIMARY KEY,
    id_produto             INTEGER NOT NULL REFERENCES dim_produtos(id_produto),
    id_lote                INTEGER NOT NULL REFERENCES fato_estoque_lotes(id_lote),
    id_loja                INTEGER NOT NULL REFERENCES dim_lojas(id_loja),
    data_ocorrencia        DATE NOT NULL REFERENCES dim_calendario(data),
    quantidade_perdida     INTEGER NOT NULL CHECK (quantidade_perdida > 0),
    motivo_perda           VARCHAR(40) NOT NULL,
    valor_financeiro_perda NUMERIC(12,2) NOT NULL
);

-- Parâmetros e saídas do Python (demand_forecast.py)
CREATE TABLE param_regras (chave VARCHAR(40) PRIMARY KEY, valor VARCHAR(30) NOT NULL, descricao VARCHAR(120));

CREATE TABLE prev_produto_loja (
    id_produto INTEGER REFERENCES dim_produtos(id_produto),
    id_loja    INTEGER REFERENCES dim_lojas(id_loja),
    vendas_3m_atual NUMERIC, vendas_3m_anterior NUMERIC,
    giro_medio_atual NUMERIC(12,2), giro_medio_anterior NUMERIC(12,2),
    variacao_pct NUMERIC(10,4), tendencia VARCHAR(15),
    dem_prev_30d NUMERIC(12,1), dem_prev_60d NUMERIC(12,1), dem_prev_90d NUMERIC(12,1),
    dem_prev_lead NUMERIC(12,1), horizonte_compra_dias INTEGER, dem_prev_compra NUMERIC(12,1),
    PRIMARY KEY (id_produto, id_loja)
);

CREATE TABLE prev_demanda_mensal (
    id_produto INTEGER REFERENCES dim_produtos(id_produto),
    id_loja    INTEGER REFERENCES dim_lojas(id_loja),
    ano_mes CHAR(7), mes_inicio DATE, qtd_prevista NUMERIC(12,1),
    PRIMARY KEY (id_produto, id_loja, ano_mes)
);

CREATE TABLE prev_lotes (
    id_lote INTEGER PRIMARY KEY REFERENCES fato_estoque_lotes(id_lote),
    id_produto INTEGER REFERENCES dim_produtos(id_produto),
    id_loja INTEGER REFERENCES dim_lojas(id_loja),
    data_validade DATE, dias_restantes INTEGER, quantidade_atual INTEGER, custo_unitario NUMERIC(10,2),
    valor_estoque NUMERIC(12,2), venda_prevista_ate_validade NUMERIC(12,1),
    qtd_em_risco NUMERIC(12,1), valor_em_risco NUMERIC(12,2), pct_em_risco NUMERIC(8,4),
    status_risco VARCHAR(20)
);

CREATE INDEX ix_vendas_data ON fato_vendas(data_venda);
CREATE INDEX ix_vendas_prod_loja ON fato_vendas(id_produto, id_loja);
CREATE INDEX ix_lotes_prod_loja ON fato_estoque_lotes(id_produto, id_loja);
CREATE INDEX ix_compras_prod_loja ON fato_compras(id_produto, id_loja);
