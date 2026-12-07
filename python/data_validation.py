"""
FRIOMAX - Validação de consistência dos dados (SIMULADOS) e dos cálculos.
Uso:  python python/data_validation.py      (retorna código 1 se alguma checagem falhar)
Rode antes: generate_dataset.py e demand_forecast.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demand_forecast as df_  # noqa: E402  (reutiliza parâmetros e o vetor diário)

DATA = Path(__file__).resolve().parents[1] / "data"
REF, FIM = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-30")
R = []


def check(nome, ok, detalhe=""):
    R.append(ok)
    print(f"[{'OK ' if ok else 'ERRO'}] {nome}" + (f"  -> {detalhe}" if detalhe else ""))


def rd(n, dates=()):
    return pd.read_csv(DATA / f"{n}.csv", parse_dates=list(dates))


def main():
    prod, loja = rd("produtos"), rd("lojas")
    v = rd("vendas", ["data_venda"])
    l = rd("estoque_lotes", ["data_entrada", "data_fabricacao", "data_validade"])
    c = rd("compras", ["data_compra", "data_prevista_recebimento"])
    p = rd("perdas", ["data_ocorrencia"])
    lojas_ids = set(loja[loja.tipo_unidade == "Loja"].id_loja)

    # --- integridade referencial e chaves ---
    for nome, df, pk in [("produtos", prod, "id_produto"), ("lojas", loja, "id_loja"), ("vendas", v, "id_venda"),
                         ("lotes", l, "id_lote"), ("compras", c, "id_compra"), ("perdas", p, "id_perda")]:
        check(f"PK única em {nome}", df[pk].is_unique)
    for nome, df in [("vendas", v), ("lotes", l), ("compras", c), ("perdas", p)]:
        check(f"FKs de {nome} válidas", df.id_produto.isin(prod.id_produto).all() and df.id_loja.isin(lojas_ids).all())
    check("perdas.id_lote existe em lotes", p.id_lote.isin(l.id_lote).all())
    check("lotes.id_compra existe em compras", l.id_compra.isin(c.id_compra).all())

    # --- datas ---
    check("Nenhuma venda após 30/11/2026", v.data_venda.max() <= FIM, str(v.data_venda.max().date()))
    check("Nenhuma entrada/compra/perda após 30/11/2026",
          l.data_entrada.max() <= FIM and c.data_compra.max() <= FIM and p.data_ocorrencia.max() <= FIM)
    check("Histórico de vendas com 24 meses", v.data_venda.dt.strftime("%Y-%m").nunique() == 24)
    check("Validade > fabricação e entrada >= fabricação",
          (l.data_validade > l.data_fabricacao).all() and (l.data_entrada >= l.data_fabricacao).all())
    check("Lotes ativos com validade >= data de referência",
          (l[l.quantidade_atual > 0].data_validade >= REF).all())
    check("Perda por vencimento ocorre na data de validade do lote",
          (p[p.motivo_perda == "Vencimento"].merge(l, on="id_lote").pipe(
              lambda x: (x.data_ocorrencia == x.data_validade).all())))
    check("Existem produtos com lotes de validades distintas",
          l[l.quantidade_atual > 0].groupby(["id_produto", "id_loja"]).data_validade.nunique().max() > 1)

    # --- valores financeiros ---
    check("receita = qtd x preço (±0,01)", ((v.quantidade_vendida * v.preco_unitario_venda) - v.receita).abs().max() <= 0.011)
    check("CMV = qtd x custo médio (±0,05)",
          ((v.quantidade_vendida * v.custo_unitario) - v.custo_total_mercadoria_vendida).abs().max() <= 0.05)
    check("valor do lote = qtd atual x custo", ((l.quantidade_atual * l.custo_unitario) - l.valor_total_estoque).abs().max() <= 0.011)
    check("valor da compra = qtd x custo", ((c.quantidade_comprada * c.custo_unitario) - c.valor_total_compra).abs().max() <= 0.011)
    pl = p.merge(l[["id_lote", "custo_unitario"]], on="id_lote")
    check("valor da perda = qtd x custo do lote", ((pl.quantidade_perdida * pl.custo_unitario) - pl.valor_financeiro_perda).abs().max() <= 0.011)
    check("margem bruta positiva em todas as vendas", (v.receita > v.custo_total_mercadoria_vendida).all())

    # --- conservação de estoque (lotes x vendas x perdas x compras) ---
    k = ["id_produto", "id_loja"]
    a = l.groupby(k).quantidade_inicial.sum()
    b = v.groupby(k).quantidade_vendida.sum().reindex(a.index, fill_value=0)
    d_ = p.groupby(k).quantidade_perdida.sum().reindex(a.index, fill_value=0)
    e = l.groupby(k).quantidade_atual.sum()
    check("Estoque: inicial - vendas - perdas = atual (todo produto x loja)", ((a - b - d_) == e).all(),
          f"estoque atual total = {int(e.sum()):,} un.")
    rec = c[c.data_prevista_recebimento <= FIM].groupby(k).quantidade_comprada.sum()
    check("Compras recebidas = soma dos lotes", (rec.reindex(a.index, fill_value=0) == a).all())
    check("Lote x compra: quantidade e custo iguais",
          l.merge(c, on="id_compra", suffixes=("", "_c")).pipe(
              lambda x: (x.quantidade_inicial == x.quantidade_comprada).all() and (x.custo_unitario == x.custo_unitario_c).all()))
    check("Status do lote coerente",
          ((l.status_lote == "Ativo") == (l.quantidade_atual > 0)).all())

    # --- giro e previsão ---
    pr = rd("prev_produto_loja")
    atual = v[(v.data_venda >= "2026-09-01") & (v.data_venda <= "2026-11-30")].groupby(k).quantidade_vendida.sum() / 3
    chk = pr.set_index(k).giro_medio_atual
    check("Giro médio atual recalculado = prev_produto_loja", (atual.reindex(chk.index, fill_value=0) - chk).abs().max() < 0.01)
    ant = v[(v.data_venda >= "2025-09-01") & (v.data_venda <= "2025-11-30")].groupby(k).quantidade_vendida.sum() / 3
    chk2 = pr.set_index(k).giro_medio_anterior
    check("Giro médio do ano anterior recalculado", (ant.reindex(chk2.index, fill_value=0) - chk2).abs().max() < 0.01)
    pm = rd("prev_demanda_mensal")
    check("Previsão sem valores negativos/NaN", (pm.qtd_prevista >= 0).all() and pm.qtd_prevista.notna().all())
    check("Produtos sem vendas em Set-Nov/2026 têm previsão zero",
          pr[pr.vendas_3m_atual == 0][["dem_prev_30d", "dem_prev_90d"]].sum().sum() == 0)

    # --- previsão x validade dos lotes (FEFO) ---
    pl_ = rd("prev_lotes", ["data_validade"])
    check("Venda prevista <= quantidade atual do lote", (pl_.venda_prevista_ate_validade <= pl_.quantidade_atual + 0.05).all())
    check("risco = qtd atual - venda prevista (±0,15)",
          ((pl_.quantidade_atual - pl_.venda_prevista_ate_validade) - pl_.qtd_em_risco).abs().max() <= 0.15)
    saz = df_.indice_sazonal(v, prod)
    ok_cap = True
    for (pid, sid), g in pl_.groupby(k):
        row = pr[(pr.id_produto == pid) & (pr.id_loja == sid)].iloc[0]
        cat = prod.set_index("id_produto").loc[pid, "categoria"]
        var = None if pd.isna(row.variacao_pct) else row.variacao_pct
        gg = float(np.clip(var, -df_.CLIP, df_.CLIP)) if var is not None else 0.0
        vd = df_.vetor_diario(row.giro_medio_atual * 1.0, gg, saz[cat]) * df_.FATOR
        maxd = int(g.dias_restantes.max())
        # o total vendido projetado de todos os lotes não pode exceder a demanda acumulada até a maior validade
        ok_cap &= g.venda_prevista_ate_validade.sum() <= vd[:maxd].sum() + 1.0
    check("Soma das vendas previstas por lote <= demanda acumulada até a validade", ok_cap)

    # --- classificação ---
    cl = rd("classificacao_python")
    crit = cl[cl.classificacao == "CRÍTICO"]
    check("CRÍTICO: todos têm valor em risco >= R$ 1.000 e >= 25% do estoque",
          ((crit.valor_risco >= 1000) & (crit.qtd_risco / crit.estoque_qtd >= 0.25)).all(), f"{len(crit)} itens")
    rep = cl[cl.classificacao == "REPOSIÇÃO"]
    check("REPOSIÇÃO: estoque+trânsito <= demanda do lead time + mínimo",
          ((rep.estoque_qtd + rep.em_transito) <= rep.dem_prev_lead + rep.estoque_minimo).all(), f"{len(rep)} itens")
    sg = cl[cl.classificacao == "SEM GIRO"]
    check("SEM GIRO: nenhuma venda em Set-Nov/2026", (sg.vendas_3m_atual == 0).all(), f"{len(sg)} itens")
    sa = cl[cl.classificacao == "SAUDÁVEL"]
    check("SAUDÁVEL: sem risco de vencimento, cobertura <= 90d e sem necessidade de compra",
          ((sa.qtd_risco == 0) & (sa.cobertura_dias.fillna(0) <= 90)
           & ((sa.estoque_qtd + sa.em_transito) > sa.dem_prev_lead + sa.estoque_minimo)).all(), f"{len(sa)} itens")
    check("Uma única classificação por produto x loja (120 combinações)", len(cl) == 120 and not cl.duplicated(k).any())

    # --- cenários intencionais x classificação detectada ---
    sc = cl.merge(rd("cenarios_simulacao"), on=k)
    print("\nCenário simulado x classificação detectada (produto x loja):")
    print(pd.crosstab(sc.cenario_estoque, sc.classificacao).to_string())

    ok = all(R)
    print(f"\n{sum(R)}/{len(R)} checagens OK" + ("" if ok else "  <-- HÁ FALHAS"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
