# Guia de execução (passo a passo)

Pré-requisitos: **Python 3.10+**, **PostgreSQL 14+** (gratuito), **Power BI Desktop** (gratuito, Windows).
Os CSVs já vêm no repositório — os passos 2–3 são opcionais se você só quiser carregar o banco.

## 1. Preparar o ambiente
```bash
git clone <seu-repositorio> && cd FRIOMAX_ANALYTICS
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env   → edite a senha do seu PostgreSQL
```

## 2. Gerar o dataset (opcional — reproduz os CSVs idênticos, SEED=42)
```bash
python python/generate_dataset.py
```

## 3. Previsão, FEFO e validação
```bash
python python/demand_forecast.py      # gera prev_*.csv, parametros.csv, classificacao_python.csv
python python/data_validation.py      # deve terminar com "41/41 checagens OK"
```

## 4. Criar o banco e carregar
No pgAdmin ou psql: `CREATE DATABASE friomax;`
```bash
python python/load_to_postgres.py     # cria tabelas, carrega CSVs e cria as views
```
Alternativa 100% SQL (a partir da raiz do projeto):
```bash
psql -d friomax -f database/create_tables.sql
psql -d friomax -f database/load_data.sql
psql -d friomax -f database/analytical_views.sql
```

## 5. Rodar as consultas de negócio
```bash
psql -d friomax -f database/analysis_queries.sql
```
(ou abra o arquivo no pgAdmin e execute cada bloco numerado).

## 6. Dashboard
- **Power BI (principal):** siga `powerbi/dashboard_guide.md` (+ `medidas_dax.md` e `friomax_theme.json`).
- **HTML complementar:** `python python/build_html_dashboard.py` e abra `html/friomax_dashboard.html` no navegador.

## 7. Conferência rápida (resultados esperados com SEED=42)
```sql
SELECT * FROM vw_kpis_executivos;
-- valor_total_estoque = 300066.43 | valor_em_risco_vencimento = 62916.23 | itens_criticos = 11 | itens_reposicao = 18
```

## Problemas comuns
| Sintoma | Solução |
|---|---|
| `psycopg2.OperationalError: password authentication failed` | Ajuste `PGPASSWORD` no `.env`. |
| `database "friomax" does not exist` | Rode `CREATE DATABASE friomax;` antes do passo 4. |
| `\copy` não acha os CSVs | Rode o `psql` a partir da **raiz** do projeto. |
| Power BI pede driver | Instale o Npgsql indicado pela própria mensagem do Power BI. |
| Números diferentes dos documentos | Se regenerou os dados com outra versão de NumPy/seed, os valores mudam levemente; os cálculos continuam consistentes. |
