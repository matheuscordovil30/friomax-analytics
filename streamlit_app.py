"""
FRIOMAX Analytics — aplicação Streamlit (dados 100% fictícios).

Fonte: data/dashboard_snapshot.json = saída das views do PostgreSQL (vw_classificacao_produto_loja,
vw_lotes_analise, vw_vendas_previsao_mensal, vw_kpis_executivos), gerada por python/build_html_dashboard.py
e python/export_snapshot.py. O app NÃO recalcula indicadores: apenas filtra e soma/conta como a view
vw_kpis_executivos (conferência automática quando nenhum filtro está ativo).

Executar:  streamlit run streamlit_app.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "data" / "dashboard_snapshot.json"

CLASSES = ["CRÍTICO", "REPOSIÇÃO", "ATENÇÃO", "SAUDÁVEL", "SEM GIRO"]
CORES = {"CRÍTICO": "#D64545", "REPOSIÇÃO": "#E8871E", "ATENÇÃO": "#E3B505",
         "SAUDÁVEL": "#2E9E6A", "SEM GIRO": "#8A94A6"}
CORES_RISCO = {"RISCO ALTO": "#D64545", "RISCO PARCIAL": "#E3B505", "SEM RISCO": "#2E9E6A"}
FAIXAS = ["0-7 dias", "8-15 dias", "16-30 dias", "31-60 dias", "Mais de 60 dias"]

st.set_page_config(page_title="FRIOMAX Analytics", page_icon="🧊", layout="wide")


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data
def carregar():
    d = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    rows = pd.DataFrame(d["rows"])
    lots = pd.DataFrame(d["lots"])
    monthly = pd.DataFrame(d["monthly"])
    kpis = {k: float(v) for k, v in d["kpis"].items()}
    info = rows[["id_produto", "id_loja", "nome_produto", "sku", "categoria", "nome_unidade", "classificacao"]]
    lots = lots.merge(info, on=["id_produto", "id_loja"], how="left")
    lots["data_validade"] = pd.to_datetime(lots["data_validade"])
    # mesma regra CASE de vw_lotes_analise.faixa_vencimento
    lots["faixa_vencimento"] = pd.cut(lots["dias_restantes"], [-1, 7, 15, 30, 60, float("inf")], labels=FAIXAS)
    monthly = monthly.merge(info.drop(columns=["sku", "classificacao"]), on=["id_produto", "id_loja"], how="left")
    monthly["mes"] = pd.to_datetime(monthly["ano_mes"] + "-01")
    return rows, lots, monthly, kpis


def kpis_view(r):
    """Mesmas agregações de vw_kpis_executivos, aplicadas ao recorte filtrado."""
    cls = r["classificacao"]
    ve = r["valor_estoque"].sum()
    ga, gn = r["giro_medio_atual"].sum(), r["giro_medio_anterior"].sum()
    return {
        "valor_total_estoque": round(ve, 2),
        "produtos_em_estoque": r.loc[r.estoque_qtd > 0, "id_produto"].nunique(),
        "produtos_total": r["id_produto"].nunique(),
        "itens_criticos": int((cls == "CRÍTICO").sum()),
        "produtos_criticos": r.loc[cls == "CRÍTICO", "id_produto"].nunique(),
        "valor_em_risco_vencimento": round(r["valor_risco"].sum(), 2),
        "valor_excedente": round(r["valor_excedente"].sum(), 2),
        "itens_reposicao": int((cls == "REPOSIÇÃO").sum()),
        "valor_estoque_risco_ruptura": round(r.loc[cls == "REPOSIÇÃO", "valor_estoque"].sum(), 2),
        "valor_estoque_saudavel": round(r.loc[cls == "SAUDÁVEL", "valor_estoque"].sum(), 2),
        "pct_estoque_saudavel": round(100 * r.loc[cls == "SAUDÁVEL", "valor_estoque"].sum() / ve, 1) if ve else 0.0,
        "giro_medio_mensal_atual": round(ga),
        "giro_medio_mensal_anterior": round(gn),
        "variacao_giro_pct": round(100 * (ga / gn - 1), 1) if gn else 0.0,
        "valor_reposicao_estimado": round(r["valor_reposicao"].sum(), 2),
    }


rows, lots, monthly, KPI_SQL = carregar()

# ------------------------------------------------------------------ filtros
st.sidebar.title("🧊 FRIOMAX Analytics")
st.sidebar.caption("Dados fictícios · referência 01/12/2026")
f_loja = st.sidebar.multiselect("Loja", sorted(rows.nome_unidade.unique()), placeholder="Todas")
f_cat = st.sidebar.multiselect("Categoria", sorted(rows.categoria.unique()), placeholder="Todas")
base_prod = rows[rows.categoria.isin(f_cat)] if f_cat else rows
f_prod = st.sidebar.multiselect("Produto", sorted(base_prod.nome_produto.unique()), placeholder="Todas")


def filtrar(df):
    m = pd.Series(True, index=df.index)
    if f_loja: m &= df.nome_unidade.isin(f_loja)
    if f_cat: m &= df.categoria.isin(f_cat)
    if f_prod: m &= df.nome_produto.isin(f_prod)
    return df[m]


R, L, M = filtrar(rows), filtrar(lots), filtrar(monthly)
K = kpis_view(R)
sem_filtro = not (f_loja or f_cat or f_prod)
if sem_filtro:
    divergentes = [k for k in KPI_SQL if abs(K[k] - KPI_SQL[k]) > 0.01]
    if divergentes:
        st.sidebar.error(f"Divergência com vw_kpis_executivos: {divergentes}")
    else:
        st.sidebar.success("KPIs conferidos com vw_kpis_executivos ✔")
st.sidebar.markdown("---")
st.sidebar.markdown("📄 [Resumo executivo (GitHub Pages)](https://matheuscordovil30.github.io/friomax-analytics/resumo-executivo/)  \n"
                    "🌐 [Apresentação do projeto](https://matheuscordovil30.github.io/friomax-analytics/)")
st.sidebar.caption("Empresa e dados 100% fictícios, gerados por simulação para portfólio.")

if R.empty:
    st.warning("Nenhum item para os filtros selecionados.")
    st.stop()

st.title("FRIOMAX Analytics — Inteligência de Estoque, Giro e Prevenção de Perdas")
st.caption("Classificação, previsão FEFO e recomendações geradas pelas views SQL do projeto. "
           "Empresa e dados fictícios.")

abas = st.tabs(["📊 Visão executiva", "⏳ Risco de vencimento", "🔄 Giro e demanda",
                "🛒 Reposição", "🔎 Produto e lotes", "💡 Recomendações"])

# ------------------------------------------------------------------ 1. visão executiva
with abas[0]:
    c = st.columns(4)
    c[0].metric("Valor total do estoque (custo)", brl(K["valor_total_estoque"]))
    c[1].metric("Valor em risco de vencimento", brl(K["valor_em_risco_vencimento"]),
                f"{100 * K['valor_em_risco_vencimento'] / K['valor_total_estoque']:.1f}% do estoque".replace(".", ",")
                if K["valor_total_estoque"] else None, delta_color="off", delta_arrow="off")
    c[2].metric("Estoque saudável", brl(K["valor_estoque_saudavel"]),
                f"{num(K['pct_estoque_saudavel'], 1)}% do valor", delta_color="off", delta_arrow="off")
    c[3].metric("Valor excedente", brl(K["valor_excedente"]))
    c = st.columns(4)
    c[0].metric("Itens críticos (produto×loja)", K["itens_criticos"], f"{K['produtos_criticos']} produtos", delta_color="off", delta_arrow="off")
    c[1].metric("Itens em reposição", K["itens_reposicao"])
    c[2].metric("Compra de reposição estimada", brl(K["valor_reposicao_estimado"]))
    c[3].metric("Giro médio mensal (Set–Nov/26)", f"{num(K['giro_medio_mensal_atual'])} un.",
                f"{num(K['variacao_giro_pct'], 1)}% vs. Set–Nov/25")

    g1, g2 = st.columns(2)
    por_cls = R.groupby("classificacao", as_index=False).agg(itens=("id_produto", "size"), valor=("valor_estoque", "sum"))
    fig = px.bar(por_cls, x="classificacao", y="valor", color="classificacao", text="itens",
                 category_orders={"classificacao": CLASSES}, color_discrete_map=CORES,
                 labels={"valor": "Valor em estoque (R$)", "classificacao": ""},
                 title="Valor em estoque por classificação (rótulo = nº de itens)")
    fig.update_layout(showlegend=False)
    g1.plotly_chart(fig, width="stretch")
    por_cat = R.groupby(["categoria", "classificacao"], as_index=False)["valor_estoque"].sum()
    fig = px.bar(por_cat, y="categoria", x="valor_estoque", color="classificacao", orientation="h",
                 category_orders={"classificacao": CLASSES}, color_discrete_map=CORES,
                 labels={"valor_estoque": "Valor em estoque (R$)", "categoria": "", "classificacao": ""},
                 title="Capital imobilizado por categoria")
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    g2.plotly_chart(fig, width="stretch")

    st.subheader("Produtos críticos e saudáveis")
    cc, cs = st.columns(2)
    cols = ["nome_produto", "nome_unidade", "valor_estoque", "valor_risco", "cobertura_dias"]
    cfg = {"valor_estoque": st.column_config.NumberColumn("Estoque (R$)", format="R$ %.2f"),
           "valor_risco": st.column_config.NumberColumn("Em risco (R$)", format="R$ %.2f"),
           "cobertura_dias": st.column_config.NumberColumn("Cobertura (dias)", format="%.1f"),
           "nome_produto": "Produto", "nome_unidade": "Loja"}
    cc.markdown("**CRÍTICOS**")
    cc.dataframe(R[R.classificacao == "CRÍTICO"].sort_values("valor_risco", ascending=False)[cols],
                 hide_index=True, column_config=cfg, width="stretch")
    cs.markdown("**SAUDÁVEIS**")
    cs.dataframe(R[R.classificacao == "SAUDÁVEL"].sort_values("valor_estoque", ascending=False)[cols],
                 hide_index=True, column_config=cfg, width="stretch")

# ------------------------------------------------------------------ 2. risco de vencimento
with abas[1]:
    c = st.columns(4)
    c[0].metric("Lotes ativos", len(L))
    c[1].metric("Lotes com algum risco", int((L.status_risco != "SEM RISCO").sum()))
    c[2].metric("Lotes que vencem em até 30 dias", int((L.dias_restantes <= 30).sum()))
    c[3].metric("Valor em risco (lotes)", brl(L.valor_risco.sum()))
    g1, g2 = st.columns(2)
    fx = L.groupby(["faixa_vencimento", "status_risco"], as_index=False, observed=False)["valor_risco"].sum()
    fig = px.bar(fx, x="faixa_vencimento", y="valor_risco", color="status_risco", color_discrete_map=CORES_RISCO,
                 category_orders={"faixa_vencimento": FAIXAS},
                 labels={"valor_risco": "Valor em risco (R$)", "faixa_vencimento": "Vence em", "status_risco": ""},
                 title="Valor em risco por faixa de vencimento")
    g1.plotly_chart(fig, width="stretch")
    top = R[R.valor_risco > 0].groupby("nome_produto", as_index=False)["valor_risco"].sum().nlargest(10, "valor_risco")
    fig = px.bar(top, y="nome_produto", x="valor_risco", orientation="h", color_discrete_sequence=["#D64545"],
                 labels={"valor_risco": "Valor em risco (R$)", "nome_produto": ""}, title="Top 10 produtos por valor em risco")
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    g2.plotly_chart(fig, width="stretch")
    st.subheader("Lotes com risco de vencimento (projeção FEFO)")
    st.dataframe(
        L[L.status_risco != "SEM RISCO"].sort_values(["dias_restantes", "valor_risco"], ascending=[True, False])[
            ["id_lote", "nome_produto", "nome_unidade", "data_validade", "dias_restantes", "quantidade_atual",
             "venda_prev", "qtd_risco", "valor_risco", "status_risco"]],
        hide_index=True, width="stretch",
        column_config={"data_validade": st.column_config.DateColumn("Validade", format="DD/MM/YYYY"),
                       "venda_prev": st.column_config.NumberColumn("Venda prevista até validade", format="%.1f"),
                       "valor_risco": st.column_config.NumberColumn("Valor em risco", format="R$ %.2f"),
                       "id_lote": "Lote", "nome_produto": "Produto", "nome_unidade": "Loja",
                       "dias_restantes": "Dias", "quantidade_atual": "Qtd. atual", "qtd_risco": "Qtd. em risco",
                       "status_risco": "Status"})

# ------------------------------------------------------------------ 3. giro e demanda
with abas[2]:
    c = st.columns(3)
    c[0].metric("Giro mensal Set–Nov/2026", f"{num(K['giro_medio_mensal_atual'])} un.")
    c[1].metric("Giro mensal Set–Nov/2025", f"{num(K['giro_medio_mensal_anterior'])} un.")
    c[2].metric("Variação anual", f"{num(K['variacao_giro_pct'], 1)}%")
    serie = M.groupby(["mes", "tipo"], as_index=False)["q"].sum()
    fig = px.line(serie, x="mes", y="q", color="tipo", markers=True,
                  color_discrete_map={"Realizado": "#1F5FAD", "Previsto": "#E8871E"},
                  labels={"q": "Quantidade (un.)", "mes": "", "tipo": ""},
                  title="Vendas realizadas (dez/2024–nov/2026) e previsão de demanda (dez/2026–mai/2027)")
    st.plotly_chart(fig, width="stretch")
    g1, g2 = st.columns(2)
    real = M[M.tipo == "Realizado"].copy()
    real["ciclo"] = real.mes.apply(lambda d: f"Dez/{d.year % 100 - (d.month < 12):02d}–Nov/{d.year % 100 + (d.month == 12):02d}")
    real["mes_nome"] = real.mes.dt.month
    comp = real.groupby(["ciclo", "mes_nome"], as_index=False)["q"].sum()
    fig = px.bar(comp, x="mes_nome", y="q", color="ciclo", barmode="group",
                 color_discrete_sequence=["#8FB3E0", "#1F5FAD"],
                 labels={"q": "Quantidade (un.)", "mes_nome": "Mês", "ciclo": ""}, title="Comparação anual por mês")
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)),
                     ticktext=["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"])
    g1.plotly_chart(fig, width="stretch")
    gc = R.groupby("categoria", as_index=False)[["giro_medio_anterior", "giro_medio_atual"]].sum().melt(
        "categoria", var_name="periodo", value_name="giro")
    gc["periodo"] = gc.periodo.map({"giro_medio_anterior": "Set–Nov/2025", "giro_medio_atual": "Set–Nov/2026"})
    fig = px.bar(gc, y="categoria", x="giro", color="periodo", barmode="group", orientation="h",
                 color_discrete_sequence=["#8FB3E0", "#1F5FAD"],
                 labels={"giro": "Giro médio mensal (un.)", "categoria": "", "periodo": ""}, title="Giro por categoria")
    g2.plotly_chart(fig, width="stretch")
    st.subheader("Tendência por produto × loja")
    st.dataframe(R.sort_values("variacao_pct", na_position="last")[
        ["nome_produto", "nome_unidade", "giro_medio_anterior", "giro_medio_atual", "variacao_pct", "tendencia",
         "dem_prev_90d", "cobertura_dias"]], hide_index=True, width="stretch",
        column_config={"variacao_pct": st.column_config.NumberColumn("Variação", format="percent"),
                       "giro_medio_anterior": "Giro Set–Nov/25", "giro_medio_atual": "Giro Set–Nov/26",
                       "dem_prev_90d": "Demanda prevista 90d", "cobertura_dias": "Cobertura (dias)",
                       "nome_produto": "Produto", "nome_unidade": "Loja", "tendencia": "Tendência"})

# ------------------------------------------------------------------ 4. reposição
with abas[3]:
    rep = R[R.classificacao == "REPOSIÇÃO"].sort_values("valor_reposicao", ascending=False)
    c = st.columns(3)
    c[0].metric("Itens em reposição", len(rep))
    c[1].metric("Itens com estoque zero", int((rep.estoque_qtd == 0).sum()))
    c[2].metric("Compra estimada", brl(rep.valor_reposicao.sum()))
    if rep.empty:
        st.info("Nenhum item em REPOSIÇÃO no recorte selecionado.")
    else:
        fig = px.bar(rep.groupby("nome_produto", as_index=False)["valor_reposicao"].sum(), y="nome_produto",
                     x="valor_reposicao", orientation="h", color_discrete_sequence=["#E8871E"],
                     labels={"valor_reposicao": "Compra recomendada (R$)", "nome_produto": ""},
                     title="Compra recomendada por produto")
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")
        st.dataframe(rep[["nome_produto", "nome_unidade", "estoque_qtd", "em_transito", "giro_medio_atual", "tendencia",
                          "qtd_compra_recomendada", "valor_reposicao", "recomendacao"]],
                     hide_index=True, width="stretch",
                     column_config={"valor_reposicao": st.column_config.NumberColumn("Valor (R$)", format="R$ %.2f"),
                                    "qtd_compra_recomendada": "Qtd. a comprar", "estoque_qtd": "Estoque",
                                    "em_transito": "Em trânsito", "giro_medio_atual": "Giro mensal",
                                    "nome_produto": "Produto", "nome_unidade": "Loja", "tendencia": "Tendência",
                                    "recomendacao": st.column_config.TextColumn("Recomendação", width="large")})

# ------------------------------------------------------------------ 5. produto e lotes
with abas[4]:
    prods = sorted(R.nome_produto.unique())
    padrao = R.groupby("nome_produto")["valor_risco"].sum().idxmax()
    p = st.selectbox("Produto", prods, index=prods.index(padrao))
    rp = R[R.nome_produto == p]
    st.caption(f"SKU {rp.sku.iloc[0]} · {rp.categoria.iloc[0]}")
    c = st.columns(4)
    c[0].metric("Estoque (custo)", brl(rp.valor_estoque.sum()), f"{num(rp.estoque_qtd.sum())} un.", delta_color="off", delta_arrow="off")
    c[1].metric("Em risco de vencimento", brl(rp.valor_risco.sum()), f"{num(rp.qtd_risco.sum(), 1)} un.", delta_color="off", delta_arrow="off")
    c[2].metric("Giro mensal Set–Nov/26", f"{num(rp.giro_medio_atual.sum(), 1)} un.",
                f"Set–Nov/25: {num(rp.giro_medio_anterior.sum(), 1)}", delta_color="off", delta_arrow="off")
    c[3].metric("Compra recomendada", brl(rp.valor_reposicao.sum()), f"{num(rp.qtd_compra_recomendada.sum())} un.",
                delta_color="off", delta_arrow="off")
    for r in rp.sort_values("ordem_classificacao").itertuples():
        st.markdown(f"<span style='background:{CORES[r.classificacao]};color:#fff;padding:2px 8px;border-radius:4px;"
                    f"font-weight:600'>{r.classificacao}</span> **{r.nome_unidade}** — {r.recomendacao}",
                    unsafe_allow_html=True)
    mp = M[M.nome_produto == p].groupby(["mes", "tipo"], as_index=False)["q"].sum()
    fig = px.line(mp, x="mes", y="q", color="tipo", markers=True,
                  color_discrete_map={"Realizado": "#1F5FAD", "Previsto": "#E8871E"},
                  labels={"q": "Quantidade (un.)", "mes": "", "tipo": ""}, title="Vendas e previsão mensal")
    st.plotly_chart(fig, width="stretch")
    st.subheader("Lotes ativos (ordem FEFO)")
    st.dataframe(L[L.nome_produto == p].sort_values(["nome_unidade", "ordem_fefo"])[
        ["nome_unidade", "ordem_fefo", "id_lote", "data_validade", "dias_restantes", "quantidade_atual", "valor",
         "venda_prev", "qtd_risco", "valor_risco", "status_risco"]], hide_index=True, width="stretch",
        column_config={"data_validade": st.column_config.DateColumn("Validade", format="DD/MM/YYYY"),
                       "valor": st.column_config.NumberColumn("Valor (R$)", format="R$ %.2f"),
                       "valor_risco": st.column_config.NumberColumn("Em risco (R$)", format="R$ %.2f"),
                       "venda_prev": "Venda prevista até validade", "nome_unidade": "Loja", "ordem_fefo": "FEFO",
                       "id_lote": "Lote", "dias_restantes": "Dias", "quantidade_atual": "Qtd.",
                       "qtd_risco": "Qtd. em risco", "status_risco": "Status"})

# ------------------------------------------------------------------ 6. recomendações
with abas[5]:
    st.markdown("Recomendações geradas pela view `vw_classificacao_produto_loja` (coluna `recomendacao`), "
                "na ordem de prioridade das regras de negócio.")
    resumo = R.groupby("classificacao").agg(itens=("id_produto", "size"), valor_estoque=("valor_estoque", "sum"),
                                            valor_risco=("valor_risco", "sum"),
                                            valor_reposicao=("valor_reposicao", "sum")).reindex(CLASSES).dropna(how="all")
    st.dataframe(resumo, width="stretch",
                 column_config={k: st.column_config.NumberColumn(format="R$ %.2f")
                                for k in ["valor_estoque", "valor_risco", "valor_reposicao"]})
    sel = st.multiselect("Classificações", CLASSES, default=["CRÍTICO", "REPOSIÇÃO", "ATENÇÃO"])
    rec = R[R.classificacao.isin(sel)].sort_values(["ordem_classificacao", "valor_risco", "valor_reposicao"],
                                                    ascending=[True, False, False])
    st.dataframe(rec[["classificacao", "nome_produto", "nome_unidade", "recomendacao"]], hide_index=True,
                 width="stretch",
                 column_config={"recomendacao": st.column_config.TextColumn("Recomendação", width="large"),
                                "classificacao": "Classe", "nome_produto": "Produto", "nome_unidade": "Loja"})
    st.download_button("Baixar recomendações (CSV)", rec.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       "friomax_recomendacoes.csv", "text/csv")
