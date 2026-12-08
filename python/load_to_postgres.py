"""
Cria o esquema, carrega os CSVs e cria as views no PostgreSQL (multiplataforma, sem precisar do psql).
Configuração: copie .env.example para .env e ajuste (PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD).
Uso:  python python/load_to_postgres.py
"""
import os
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]

CARGA = [  # (tabela, arquivo) na ordem das chaves estrangeiras
    ("dim_produtos", "produtos"), ("dim_lojas", "lojas"), ("dim_calendario", "calendario"),
    ("fato_compras", "compras"), ("fato_estoque_lotes", "estoque_lotes"), ("fato_vendas", "vendas"),
    ("fato_perda", "perdas"), ("param_regras", "parametros"), ("prev_produto_loja", "prev_produto_loja"),
    ("prev_demanda_mensal", "prev_demanda_mensal"), ("prev_lotes", "prev_lotes"),
]


def carregar_env():
    env = ROOT / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            if linha.strip() and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    carregar_env()
    con = psycopg2.connect(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                           dbname=os.getenv("PGDATABASE", "friomax"), user=os.getenv("PGUSER", "postgres"),
                           password=os.getenv("PGPASSWORD", ""))
    con.autocommit = False
    cur = con.cursor()
    cur.execute((ROOT / "database" / "create_tables.sql").read_text(encoding="utf-8"))
    for tabela, arq in CARGA:
        with open(ROOT / "data" / f"{arq}.csv", encoding="utf-8") as f:
            cur.copy_expert(f"COPY {tabela} FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        cur.execute(f"SELECT COUNT(*) FROM {tabela}")
        print(f"{tabela:22s} {cur.fetchone()[0]:>8,} linhas")
    cur.execute((ROOT / "database" / "analytical_views.sql").read_text(encoding="utf-8"))
    con.commit()
    print("Views criadas. Banco pronto para as consultas e o export do snapshot.")
    con.close()


if __name__ == "__main__":
    main()
