"""
FRIOMAX - Previsão de demanda, projeção FEFO por lote e classificação (dados SIMULADOS).

Saídas (pasta data/):
  prev_produto_loja.csv   giro, variação, tendência e demanda prevista (30/60/90d, lead time, horizonte de compra)
  prev_demanda_mensal.csv previsão mensal (6 meses) por produto e loja
  prev_lotes.csv          venda prevista até a validade, quantidade e valor em risco por lote (FEFO)
  classificacao_python.csv classificação por produto x loja (usada para conferir a view SQL)
  parametros.csv          parâmetros/regras (carregados em param_regras no PostgreSQL)

Metodologia resumida (detalhes em documentation/methodology.md):
  nível    = média mensal de Set-Nov/2026 (giro atual)
  sazonal  = índice mensal por categoria (ciclo Dez/2024-Nov/2025 / média Set-Nov/2025), limitado a [0.6, 1.6]
  tendência= metade da variação anual (limitada a ±50%) projetada linearmente ao longo de 12 meses
  demanda diária prevista = nível * índice do mês / dias do mês * (1 + 0.5*g*dias/365)
  FEFO     = demanda diária (x fator conservador 0,90) consome lotes por validade; sobra no vencimento = risco
"""
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

PARAM = {
    "data_referencia": ("2026-12-01", "Data de referência (dados fechados em 30/11/2026)"),
    "janela_atual_ini": ("2026-09-01", "Início da janela atual de giro"),
    "janela_atual_fim": ("2026-11-30", "Fim da janela atual de giro"),
    "janela_ant_ini": ("2025-09-01", "Início da janela do ano anterior"),
    "janela_ant_fim": ("2025-11-30", "Fim da janela do ano anterior"),
    "fator_conservador": ("0.90", "Haircut na demanda prevista para a análise de vencimento"),
    "amortecimento_tendencia": ("0.5", "Fração da variação anual projetada"),
    "clip_tendencia": ("0.5", "Limite (+/-) da variação anual usada na tendência"),
    "limite_tendencia_alta": ("0.10", "Variação >= este valor = CRESCIMENTO"),
    "limite_tendencia_queda": ("-0.10", "Variação <= este valor = QUEDA"),
    "cobertura_max_dias": ("90", "Cobertura acima disso = excesso de capital parado"),
    "crit_valor_min": ("1000", "CRÍTICO: valor em risco de vencimento mínimo (R$)"),
    "crit_pct_min": ("0.25", "CRÍTICO: % mínimo do estoque que deve vencer"),
    "atencao_queda_yoy": ("-0.20", "ATENÇÃO: queda de giro >= 20% vs ano anterior"),
    "cobertura_alvo_max_dias": ("30", "Dias de cobertura-alvo na compra (limitado a 40% da validade)"),
    "horizonte_dias": ("420", "Horizonte diário da previsão"),
}
P = {k: v[0] for k, v in PARAM.items()}
REF = date.fromisoformat(P["data_referencia"])
FATOR = float(P["fator_conservador"])
AMORT = float(P["amortecimento_tendencia"])
CLIP = float(P["clip_tendencia"])
H = int(P["horizonte_dias"])


def carregar():
    d = {n: pd.read_csv(DATA / f"{n}.csv") for n in ["produtos", "lojas", "vendas", "estoque_lotes", "compras"]}
    d["vendas"]["data_venda"] = pd.to_datetime(d["vendas"]["data_venda"])
    d["estoque_lotes"]["data_validade"] = pd.to_datetime(d["estoque_lotes"]["data_validade"])
    d["compras"]["data_prevista_recebimento"] = pd.to_datetime(d["compras"]["data_prevista_recebimento"])
    return d


def indice_sazonal(vendas, produtos):
    """Índice mensal por categoria: volume do mês (ciclo Dez/24-Nov/25) / média mensal de Set-Nov/2025."""
    v = vendas.merge(produtos[["id_produto", "categoria"]], on="id_produto")
    v["ym"] = v["data_venda"].dt.strftime("%Y-%m")
    vol = v.groupby(["categoria", "ym"])["quantidade_vendida"].sum()
    idx = {}
    for cat in produtos["categoria"].unique():
        base = np.mean([vol[cat][f"2025-{m:02d}"] for m in (9, 10, 11)])
        idx[cat] = {m: float(np.clip(vol[cat][f"{2024 if m == 12 else 2025}-{m:02d}"] / base, 0.6, 1.6))
                    for m in range(1, 13)}
    return idx


def vetor_diario(giro, g, sazonal_cat):
    """Demanda diária prevista (unidades/dia) para REF .. REF+H-1."""
    out = np.zeros(H)
    if giro <= 0:
        return out
    for k in range(H):
        dt = REF + timedelta(k)
        dim = (date(dt.year + (dt.month == 12), dt.month % 12 + 1, 1) - date(dt.year, dt.month, 1)).days
        out[k] = max(0.0, giro * sazonal_cat[dt.month] / dim * (1 + AMORT * g * k / 365))
    return out


def fefo(lotes, dem_dia):
    """Consome a demanda diária prevista dos lotes por validade (FEFO). Retorna {id_lote: qtd vendida projetada}."""
    estado = {r.id_lote: [r.dias, r.qtd] for r in lotes.itertuples()}  # dias até vencer, saldo
    vendido = {i: 0.0 for i in estado}
    for k in range(H):
        for i, (dias, saldo) in estado.items():  # vence antes de vender no dia k
            if dias <= k:
                estado[i][1] = 0.0
        dem = dem_dia[k] * FATOR
        for i in sorted(estado, key=lambda x: (estado[x][0], x)):
            if dem <= 1e-12:
                break
            t = min(dem, estado[i][1])
            estado[i][1] -= t; vendido[i] += t; dem -= t
    return vendido


def main():
    d = carregar()
    prod, vendas, lotes, compras = d["produtos"], d["vendas"], d["estoque_lotes"], d["compras"]
    lojas = d["lojas"][d["lojas"]["tipo_unidade"] == "Loja"]
    saz = indice_sazonal(vendas, prod)

    ja, jf = pd.Timestamp(P["janela_atual_ini"]), pd.Timestamp(P["janela_atual_fim"])
    pa, pf = pd.Timestamp(P["janela_ant_ini"]), pd.Timestamp(P["janela_ant_fim"])
    v_at = vendas[(vendas.data_venda >= ja) & (vendas.data_venda <= jf)].groupby(["id_produto", "id_loja"])["quantidade_vendida"].sum()
    v_an = vendas[(vendas.data_venda >= pa) & (vendas.data_venda <= pf)].groupby(["id_produto", "id_loja"])["quantidade_vendida"].sum()

    # ---- previsão por produto x loja ----
    rows, mensal, vet = [], [], {}
    for p in prod.itertuples():
        for s in lojas.itertuples():
            k = (p.id_produto, s.id_loja)
            qa, qn = float(v_at.get(k, 0)), float(v_an.get(k, 0))
            giro, giro_ant = qa / 3, qn / 3
            var = (giro / giro_ant - 1) if giro_ant > 0 else None
            g = float(np.clip(var, -CLIP, CLIP)) if var is not None else 0.0
            if qa == 0:
                tend = "SEM GIRO"
            elif var is None:
                tend = "NOVO"
            elif var >= float(P["limite_tendencia_alta"]):
                tend = "CRESCIMENTO"
            elif var <= float(P["limite_tendencia_queda"]):
                tend = "QUEDA"
            else:
                tend = "ESTÁVEL"
            dv = vetor_diario(giro, g, saz[p.categoria]); vet[k] = dv
            lead = int(p.prazo_reposicao_dias)
            cob = min(int(P["cobertura_alvo_max_dias"]), int(0.4 * p.prazo_validade_medio_dias))
            hc = lead + cob
            rows.append(dict(
                id_produto=p.id_produto, id_loja=s.id_loja, vendas_3m_atual=qa, vendas_3m_anterior=qn,
                giro_medio_atual=round(giro, 2), giro_medio_anterior=round(giro_ant, 2),
                variacao_pct=None if var is None else round(var, 4), tendencia=tend,
                dem_prev_30d=round(dv[:30].sum(), 1), dem_prev_60d=round(dv[:60].sum(), 1),
                dem_prev_90d=round(dv[:90].sum(), 1), dem_prev_lead=round(dv[:lead].sum(), 1),
                horizonte_compra_dias=hc, dem_prev_compra=round(dv[:hc].sum(), 1)))
            for i in range(6):
                m0 = date(REF.year + (REF.month - 1 + i) // 12, (REF.month - 1 + i) % 12 + 1, 1)
                m1 = date(m0.year + (m0.month == 12), m0.month % 12 + 1, 1)
                mensal.append(dict(id_produto=p.id_produto, id_loja=s.id_loja, ano_mes=m0.strftime("%Y-%m"),
                                   mes_inicio=m0, qtd_prevista=round(dv[(m0 - REF).days:(m1 - REF).days].sum(), 1)))
    prev = pd.DataFrame(rows)

    # ---- FEFO por lote ----
    ativos = lotes[lotes.quantidade_atual > 0].copy()
    ativos["dias"] = (ativos.data_validade - pd.Timestamp(REF)).dt.days
    assert (ativos.dias >= 0).all(), "lote ativo já vencido"
    assert ativos.dias.max() < H, "horizonte menor que a maior validade"
    lot_rows = []
    for (pid, sid), g_ in ativos.groupby(["id_produto", "id_loja"]):
        vend = fefo(g_.rename(columns={"quantidade_atual": "qtd"}), vet[(pid, sid)])
        for r in g_.itertuples():
            venda = min(vend[r.id_lote], r.quantidade_atual)
            risco = max(0.0, r.quantidade_atual - venda)
            if risco < 0.05: risco = 0.0
            pct = risco / r.quantidade_atual
            lot_rows.append(dict(
                id_lote=r.id_lote, id_produto=pid, id_loja=sid, data_validade=r.data_validade.date(),
                dias_restantes=int(r.dias), quantidade_atual=r.quantidade_atual, custo_unitario=r.custo_unitario,
                valor_estoque=round(r.valor_total_estoque, 2), venda_prevista_ate_validade=round(venda, 1),
                qtd_em_risco=round(risco, 1), valor_em_risco=round(risco * r.custo_unitario, 2),
                pct_em_risco=round(pct, 4),
                status_risco="SEM RISCO" if risco < 0.5 else ("RISCO ALTO" if pct >= 0.5 else "RISCO PARCIAL")))
    pl = pd.DataFrame(lot_rows).sort_values("id_lote")

    # ---- classificação (réplica em pandas da view SQL, para conferência) ----
    est = pl.groupby(["id_produto", "id_loja"]).agg(estoque_qtd=("quantidade_atual", "sum"),
          valor_estoque=("valor_estoque", "sum"), qtd_risco=("qtd_em_risco", "sum"),
          valor_risco=("valor_em_risco", "sum")).reset_index()
    transito = compras[compras.data_prevista_recebimento >= pd.Timestamp(REF)].groupby(
        ["id_produto", "id_loja"])["quantidade_comprada"].sum().rename("em_transito").reset_index()
    c = prev.merge(est, how="left", on=["id_produto", "id_loja"]).merge(transito, how="left", on=["id_produto", "id_loja"])
    c = c.merge(prod[["id_produto", "estoque_minimo", "custo_unitario"]], on="id_produto")
    for col in ["estoque_qtd", "valor_estoque", "qtd_risco", "valor_risco", "em_transito"]:
        c[col] = c[col].fillna(0.0)
    dem_dia90 = c["dem_prev_90d"] / 90
    c["cobertura_dias"] = np.where(dem_dia90 > 0, c["estoque_qtd"] / dem_dia90.replace(0, np.nan), np.nan)
    pct = np.where(c.estoque_qtd > 0, c.qtd_risco / c.estoque_qtd.replace(0, np.nan), 0)

    def classe(r, pct_i):
        if r.vendas_3m_atual == 0: return "SEM GIRO"
        if r.valor_risco >= float(P["crit_valor_min"]) and pct_i >= float(P["crit_pct_min"]): return "CRÍTICO"
        if r.estoque_qtd + r.em_transito <= r.dem_prev_lead + r.estoque_minimo: return "REPOSIÇÃO"
        if (r.qtd_risco > 0 or (pd.notna(r.variacao_pct) and r.variacao_pct <= float(P["atencao_queda_yoy"]))
                or (pd.notna(r.cobertura_dias) and r.cobertura_dias > float(P["cobertura_max_dias"]))):
            return "ATENÇÃO"
        return "SAUDÁVEL"
    c["classificacao"] = [classe(r, p_) for r, p_ in zip(c.itertuples(), pct)]
    c["qtd_compra_recomendada"] = np.where(
        c.classificacao == "REPOSIÇÃO",
        np.ceil(np.maximum(0, c.dem_prev_compra + c.estoque_minimo - c.estoque_qtd - c.em_transito)), 0)
    c["valor_reposicao"] = (c.qtd_compra_recomendada * c.custo_unitario).round(2)

    prev.to_csv(DATA / "prev_produto_loja.csv", index=False)
    pd.DataFrame(mensal).to_csv(DATA / "prev_demanda_mensal.csv", index=False)
    pl.to_csv(DATA / "prev_lotes.csv", index=False)
    c.to_csv(DATA / "classificacao_python.csv", index=False)
    pd.DataFrame([(k, v[0], v[1]) for k, v in PARAM.items()], columns=["chave", "valor", "descricao"]).to_csv(
        DATA / "parametros.csv", index=False)

    print("Classificação (produto x loja):")
    print(c.groupby("classificacao").agg(itens=("id_produto", "count"), valor_estoque=("valor_estoque", "sum"),
                                         valor_risco=("valor_risco", "sum")).round(2))
    print(f"\nEstoque total a custo: R$ {c.valor_estoque.sum():,.2f} | em risco de vencer: R$ {c.valor_risco.sum():,.2f}"
          f" | reposição estimada: R$ {c.valor_reposicao.sum():,.2f}")


if __name__ == "__main__":
    main()
