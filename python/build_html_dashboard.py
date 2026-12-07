"""
Gera html/friomax_dashboard.html (dashboard COMPLEMENTAR, arquivo único, funciona offline) a partir das
views do PostgreSQL. O dashboard principal é o do Power BI; este é uma versão leve para navegador.
Dados 100% fictícios.

Uso:  python python/build_html_dashboard.py     (após python/load_to_postgres.py; usa o mesmo .env)
"""
import json
import os
from pathlib import Path

import pandas as pd
import psycopg2

ROOT = Path(__file__).resolve().parents[1]


def carregar_env():
    env = ROOT / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            if linha.strip() and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def q(con, sql):
    with con.cursor() as cur:
        cur.execute(sql)
        df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    for c in df.columns:
        if str(df[c].dtype).startswith(("datetime", "object")) and df[c].map(lambda x: hasattr(x, "isoformat")).any():
            df[c] = df[c].map(lambda x: x.isoformat() if hasattr(x, "isoformat") else x)
    return json.loads(df.to_json(orient="records", force_ascii=False))


def main():
    carregar_env()
    con = psycopg2.connect(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                           dbname=os.getenv("PGDATABASE", "friomax"), user=os.getenv("PGUSER", "postgres"),
                           password=os.getenv("PGPASSWORD", ""))
    data = {
        "rows": q(con, """SELECT id_produto, id_loja, nome_produto, sku, categoria, nome_unidade, classificacao,
                          ordem_classificacao, estoque_qtd::float, valor_estoque::float, qtd_lotes, em_transito::float,
                          giro_medio_atual::float, giro_medio_anterior::float, variacao_pct::float, tendencia,
                          dem_prev_90d::float, cobertura_dias::float, qtd_risco::float, valor_risco::float,
                          qtd_excedente::float, valor_excedente::float, qtd_compra_recomendada::float,
                          valor_reposicao::float, recomendacao
                          FROM vw_classificacao_produto_loja ORDER BY id_produto, id_loja"""),
        "lots": q(con, """SELECT id_lote, id_produto, id_loja, ordem_fefo, data_validade, dias_restantes,
                          quantidade_atual, venda_prevista_ate_validade::float AS venda_prev, qtd_em_risco::float AS qtd_risco,
                          valor_em_risco::float AS valor_risco, valor_total_estoque::float AS valor, status_risco
                          FROM vw_lotes_analise ORDER BY id_lote"""),
        "monthly": q(con, """SELECT id_produto, id_loja, ano_mes, tipo, quantidade::float AS q
                             FROM vw_vendas_previsao_mensal ORDER BY id_produto, id_loja, ano_mes, tipo"""),
        "kpis": q(con, "SELECT * FROM vw_kpis_executivos")[0],
    }
    tpl = (ROOT / "python" / "dashboard_template.html").read_text(encoding="utf-8")
    out = ROOT / "html"
    out.mkdir(exist_ok=True)
    (out / "friomax_dashboard.html").write_text(tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False)),
                                                encoding="utf-8")
    print(f"html/friomax_dashboard.html gerado ({(out / 'friomax_dashboard.html').stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
