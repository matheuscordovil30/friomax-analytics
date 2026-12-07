-- Carga dos CSVs (rodar a partir da RAIZ do projeto):
--   psql -d friomax -f database/create_tables.sql
--   psql -d friomax -f database/load_data.sql
--   psql -d friomax -f database/analytical_views.sql
-- Alternativa multiplataforma: python python/load_to_postgres.py
\copy dim_produtos       FROM 'data/produtos.csv'            CSV HEADER ENCODING 'UTF8'
\copy dim_lojas          FROM 'data/lojas.csv'               CSV HEADER ENCODING 'UTF8'
\copy dim_calendario     FROM 'data/calendario.csv'          CSV HEADER ENCODING 'UTF8'
\copy fato_compras       FROM 'data/compras.csv'             CSV HEADER ENCODING 'UTF8'
\copy fato_estoque_lotes FROM 'data/estoque_lotes.csv'       CSV HEADER ENCODING 'UTF8'
\copy fato_vendas        FROM 'data/vendas.csv'              CSV HEADER ENCODING 'UTF8'
\copy fato_perda         FROM 'data/perdas.csv'              CSV HEADER ENCODING 'UTF8'
\copy param_regras       FROM 'data/parametros.csv'          CSV HEADER ENCODING 'UTF8'
\copy prev_produto_loja  FROM 'data/prev_produto_loja.csv'   CSV HEADER ENCODING 'UTF8'
\copy prev_demanda_mensal FROM 'data/prev_demanda_mensal.csv' CSV HEADER ENCODING 'UTF8'
\copy prev_lotes         FROM 'data/prev_lotes.csv'          CSV HEADER ENCODING 'UTF8'
