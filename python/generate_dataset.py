"""
FRIOMAX DISTRIBUIDORA - Gerador de dataset SIMULADO (dados 100% fictícios).

Simula, dia a dia (01/12/2024 a 30/11/2026), vendas, compras, lotes e perdas
para 40 produtos x 3 lojas, com consumo FEFO. Como o estoque nasce de compras
e é consumido por vendas/perdas, as tabelas são coerentes por construção:

    sum(qtd_inicial dos lotes) - sum(vendas) - sum(perdas) = sum(qtd_atual dos lotes)

Cenários intencionais (EXC, VENC, RUPT, SEMG, CRESC, QUEDA, SAUD) criam casos
de excesso, risco de vencimento, ruptura, sem giro, crescimento e queda.

Uso:  python python/generate_dataset.py
"""
import math
from collections import deque
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
INI, FIM, REF = date(2024, 12, 1), date(2026, 11, 30), date(2026, 12, 1)

CATS = {
    "Frios e Embutidos": "FRI", "Queijos": "QUE", "Iogurtes e Laticínios": "IOG",
    "Carnes Congeladas": "CAR", "Pescados Congelados": "PES",
    "Vegetais Congelados": "VEG", "Alimentos Refrigerados": "REF",
}
# índice sazonal por categoria (jan..dez)
SEASON = {
    "Frios e Embutidos":      [1.0, .95, .95, 1.05, 1.0, .95, .95, .95, 1.0, 1.05, 1.1, 1.3],
    "Queijos":                [.95, .95, 1.0, 1.05, 1.0, 1.0, 1.0, .95, 1.0, 1.05, 1.1, 1.25],
    "Iogurtes e Laticínios":  [1.15, 1.1, 1.05, 1.0, .95, .9, .9, .95, 1.0, 1.05, 1.1, 1.15],
    "Carnes Congeladas":      [1.1, 1.0, 1.0, 1.05, 1.0, 1.0, 1.05, 1.0, 1.05, 1.1, 1.15, 1.35],
    "Pescados Congelados":    [1.0, 1.0, 1.1, 1.45, 1.0, .95, .9, .9, .95, 1.0, 1.05, 1.3],
    "Vegetais Congelados":    [1.05, 1.0, 1.0, .95, .95, .95, .95, 1.0, 1.0, 1.05, 1.05, 1.1],
    "Alimentos Refrigerados": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.05, 1.0, 1.0, 1.05, 1.05, 1.15],
}
DOW = [.85, .85, .90, .95, 1.15, 1.40, 1.0]  # seg..dom

# (nome, categoria, subcategoria, marca, custo, preço, validade_dias, venda_base_dia, prazo_reposição, cenário, tendência)
P = [
 ("Presunto Cozido Fatiado 200g", "Frios e Embutidos", "Presunto", "Campo Verde", 7.20, 11.90, 40, 14, 3, "SAUD", 0),
 ("Mortadela Defumada 500g", "Frios e Embutidos", "Mortadela", "Campo Verde", 9.80, 15.50, 60, 9, 4, "SAUD", 0),
 ("Salame Italiano Fatiado 100g", "Frios e Embutidos", "Salame", "Serra Azul", 8.50, 14.90, 120, 6, 5, "EXC", -0.10),
 ("Peito de Peru Defumado 200g", "Frios e Embutidos", "Peito de Peru", "Serra Azul", 11.40, 18.90, 35, 8, 4, "VENC", -0.05),
 ("Linguiça Toscana 1kg", "Frios e Embutidos", "Linguiça", "Campo Verde", 16.00, 26.90, 30, 10, 3, "CRESC", 0.35),
 ("Bacon em Cubos 250g", "Frios e Embutidos", "Bacon", "Serra Azul", 8.90, 14.50, 90, 5, 5, "QUEDA", -0.35),
 ("Queijo Mussarela Fatiado 150g", "Queijos", "Mussarela", "Vale Fresco", 8.60, 13.90, 45, 16, 3, "SAUD", 0),
 ("Queijo Prato Fatiado 150g", "Queijos", "Prato", "Vale Fresco", 9.10, 14.50, 45, 10, 3, "RUPT", 0.25),
 ("Queijo Minas Frescal 500g", "Queijos", "Minas", "Fazenda Alvorada", 14.50, 23.90, 21, 8, 2, "VENC", -0.05),
 ("Queijo Parmesão Ralado 100g", "Queijos", "Parmesão", "Fazenda Alvorada", 7.80, 13.50, 150, 7, 5, "EXC", -0.10),
 ("Queijo Provolone Peça 1kg", "Queijos", "Provolone", "Vale Fresco", 38.00, 59.90, 90, 2, 6, "SEMG", 0),
 ("Requeijão Cremoso 220g", "Queijos", "Requeijão", "Fazenda Alvorada", 5.20, 8.90, 60, 14, 3, "CRESC", 0.30),
 ("Cream Cheese 150g", "Queijos", "Cream Cheese", "Vale Fresco", 6.40, 10.90, 60, 6, 4, "QUEDA", -0.30),
 ("Iogurte Natural 170g", "Iogurtes e Laticínios", "Iogurte", "Lácteo Vida", 1.70, 3.20, 25, 40, 2, "SAUD", 0),
 ("Iogurte Grego Morango 100g", "Iogurtes e Laticínios", "Iogurte", "Lácteo Vida", 2.60, 4.90, 28, 22, 2, "VENC", -0.05),
 ("Leite Fermentado 480g", "Iogurtes e Laticínios", "Fermentados", "Lácteo Vida", 4.10, 7.20, 30, 12, 3, "RUPT", 0.25),
 ("Manteiga com Sal 200g", "Iogurtes e Laticínios", "Manteiga", "Lácteo Vida", 8.20, 13.90, 90, 12, 4, "SAUD", 0),
 ("Nata Fresca 300g", "Iogurtes e Laticínios", "Nata", "Lácteo Vida", 5.90, 9.90, 20, 5, 2, "SEMG", 0),
 ("Iogurte Integral Garrafa 900g", "Iogurtes e Laticínios", "Iogurte", "Lácteo Vida", 4.80, 8.50, 30, 18, 3, "CRESC", 0.40),
 ("Hambúrguer Bovino 672g", "Carnes Congeladas", "Bovinos", "Boi Dourado", 17.50, 28.90, 240, 14, 7, "SAUD", 0),
 ("Peito de Frango Congelado 1kg", "Carnes Congeladas", "Aves", "Aves Reais", 11.00, 17.90, 180, 30, 5, "SAUD", 0),
 ("Coxa e Sobrecoxa 1kg", "Carnes Congeladas", "Aves", "Aves Reais", 8.20, 13.50, 180, 18, 5, "EXC", -0.10),
 ("Carne Moída Bovina 500g", "Carnes Congeladas", "Bovinos", "Boi Dourado", 14.80, 24.90, 150, 12, 5, "RUPT", 0.25),
 ("Costela Suína 1kg", "Carnes Congeladas", "Suínos", "Porco Nobre", 18.50, 31.90, 210, 5, 7, "SEMG", 0),
 ("Picanha Bovina Fatiada 1kg", "Carnes Congeladas", "Bovinos", "Boi Dourado", 58.00, 89.90, 240, 4, 7, "CRESC", 0.45),
 ("Linguiça Suína Congelada 500g", "Carnes Congeladas", "Suínos", "Porco Nobre", 9.40, 15.90, 180, 8, 5, "QUEDA", -0.40),
 ("Filé de Tilápia 800g", "Pescados Congelados", "Peixes", "Mar Fino", 24.00, 39.90, 270, 10, 6, "SAUD", 0),
 ("Camarão Cinza 400g", "Pescados Congelados", "Frutos do Mar", "Mar Fino", 29.00, 47.90, 300, 6, 7, "EXC", -0.10),
 ("Salmão Posta 500g", "Pescados Congelados", "Peixes", "Costa Azul", 36.00, 59.90, 120, 4, 7, "VENC", -0.05),
 ("Merluza Filé 1kg", "Pescados Congelados", "Peixes", "Costa Azul", 19.50, 32.90, 270, 7, 6, "RUPT", 0.25),
 ("Bacalhau Dessalgado Congelado 500g", "Pescados Congelados", "Peixes", "Costa Azul", 33.00, 54.90, 240, 3, 8, "SEMG", 0),
 ("Empanado de Peixe 300g", "Pescados Congelados", "Empanados", "Mar Fino", 7.90, 13.50, 240, 11, 5, "CRESC", 0.30),
 ("Mix de Legumes 400g", "Vegetais Congelados", "Legumes", "Horta Gelada", 3.90, 6.90, 300, 16, 4, "SAUD", 0),
 ("Brócolis Congelado 300g", "Vegetais Congelados", "Legumes", "Horta Gelada", 4.60, 8.20, 300, 9, 4, "QUEDA", -0.30),
 ("Batata Palito Pré-Frita 1kg", "Vegetais Congelados", "Batatas", "Horta Gelada", 9.50, 15.90, 270, 20, 4, "CRESC", 0.35),
 ("Milho Verde Congelado 300g", "Vegetais Congelados", "Legumes", "Horta Gelada", 3.60, 6.50, 300, 8, 4, "EXC", -0.10),
 ("Espinafre Congelado 300g", "Vegetais Congelados", "Folhosos", "Horta Gelada", 3.80, 6.90, 270, 4, 4, "SEMG", 0),
 ("Massa Fresca Lasanha 500g", "Alimentos Refrigerados", "Massas", "Massa Viva", 8.70, 14.90, 30, 8, 3, "VENC", -0.05),
 ("Pizza Pré-Assada Refrigerada 460g", "Alimentos Refrigerados", "Pizzas", "Massa Viva", 11.00, 18.90, 35, 6, 3, "SAUD", 0),
 ("Salada Higienizada 200g", "Alimentos Refrigerados", "Saladas", "Verde Fresco", 3.50, 6.50, 12, 14, 2, "SAUD", 0),
]
LOJAS = [
    (1, "FRIOMAX Loja Centro", "Loja", "São Paulo", "SP", "Sudeste", 1.35),
    (2, "FRIOMAX Loja Campinas", "Loja", "Campinas", "SP", "Sudeste", 1.00),
    (3, "FRIOMAX Loja Curitiba", "Loja", "Curitiba", "PR", "Sul", 0.65),
    (4, "FRIOMAX Centro de Distribuição", "Centro de Distribuição", "Guarulhos", "SP", "Sudeste", 0),
]
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
         "Setembro", "Outubro", "Novembro", "Dezembro"]
MOTIVOS_AVARIA = ["Avaria no transporte", "Quebra da cadeia de frio", "Embalagem danificada"]
SAFETY, REVIEW = 4, 7


def f_preco(d):
    """Inflação simulada: valores históricos ~10% menores que os atuais (dim = valores em 01/12/2026)."""
    return 0.90 + 0.10 * ((d - INI).days / (REF - INI).days)


def mult_demanda(cen, g, d):
    if cen == "SEMG":
        if d < date(2026, 5, 31): return 1.0
        if d >= date(2026, 8, 15): return 0.0
        return 1 - (d - date(2026, 5, 31)).days / (date(2026, 8, 15) - date(2026, 5, 31)).days
    a, b = date(2025, 12, 1), date(2026, 8, 31)
    if d < a: return 1.0
    if d >= b: return 1 + g
    return 1 + g * (d - a).days / (b - a).days


def main():
    rng = np.random.default_rng(SEED)
    DATA.mkdir(exist_ok=True)
    dias = [INI + timedelta(i) for i in range((FIM - INI).days + 1)]
    lojas_ops = [l for l in LOJAS if l[2] == "Loja"]

    prods = []
    for i, t in enumerate(P, 1):
        nome, cat, sub, marca, custo, preco, shelf, base, lead, cen, g = t
        prods.append(dict(id=i, sku=f"FMX-{CATS[cat]}-{i:03d}", nome=nome, cat=cat, sub=sub, marca=marca,
                          custo=custo, preco=preco, shelf=shelf, base=base, lead=lead, cen=cen, g=g,
                          estmin=max(3, math.ceil(2 * base))))

    vendas, lotes, compras, perdas, cenarios = [], [], [], [], []
    seq = dict(lote=0, compra=0)

    for p in prods:
        pack = 12 if p["base"] >= 12 else 6
        for (sid, _, _, _, _, _, sf) in lojas_ops:
            stock_cen = p["cen"]
            if p["cen"] in ("EXC", "VENC", "RUPT") and rng.random() > 0.85:
                stock_cen = "SAUD"  # nem toda loja repete o problema
            cenarios.append(dict(id_produto=p["id"], id_loja=sid, cenario_demanda=p["cen"], cenario_estoque=stock_cen))
            active, open_orders, hist = [], [], deque(maxlen=56)
            offset = int(rng.integers(0, REVIEW))

            def new_order(d, qty, rec):
                seq["compra"] += 1
                custo = round(p["custo"] * f_preco(d) * rng.uniform(0.99, 1.01), 2)
                o = dict(id=seq["compra"], data=d, p=p["id"], s=sid, qtd=qty, custo=custo, rec=rec)
                compras.append(o)
                open_orders.append(o)

            def lam(d):
                return p["base"] * sf * SEASON[p["cat"]][d.month - 1] * DOW[d.weekday()] * \
                    mult_demanda(p["cen"], p["g"], d)

            # estoque inicial: compra de 24/11/2024 recebida em 01/12/2024
            q0 = math.ceil(p["base"] * sf * 14 / pack) * pack
            new_order(INI - timedelta(7), q0, INI)

            for d in dias:
                # 1) vencimentos
                keep = []
                for lt in active:
                    if lt["val"] <= d:
                        if lt["q"] > 0:
                            perdas.append(dict(p=p["id"], lote=lt["id"], s=sid, data=d, qtd=lt["q"],
                                               motivo="Vencimento", valor=round(lt["q"] * lt["custo"], 2)))
                        lt["q"], lt["status"] = 0, "Vencido"
                    else:
                        keep.append(lt)
                active = keep
                # 2) recebimentos
                for o in [o for o in open_orders if o["rec"] == d]:
                    open_orders.remove(o)
                    seq["lote"] += 1
                    fab = d - timedelta(int(rng.integers(1, max(2, int(0.1 * p["shelf"])) + 1)))
                    dv = int(0.05 * p["shelf"])
                    val = fab + timedelta(p["shelf"] + int(rng.integers(-dv, dv + 1)))
                    lt = dict(id=seq["lote"], compra=o["id"], p=p["id"], s=sid, entrada=d, fab=fab, val=val,
                              q0=o["qtd"], q=o["qtd"], custo=o["custo"], status="Ativo")
                    lotes.append(lt)
                    active.append(lt)
                active.sort(key=lambda x: (x["val"], x["id"]))
                # 3) vendas FEFO
                l_ = lam(d)
                dem = int(rng.poisson(l_)) if l_ > 0 else 0
                sold, cmv = 0, 0.0
                for lt in active:
                    if dem == 0: break
                    t = min(dem, lt["q"])
                    lt["q"] -= t; dem -= t; sold += t; cmv += t * lt["custo"]
                    if lt["q"] == 0: lt["status"] = "Esgotado"
                active = [lt for lt in active if lt["q"] > 0]
                hist.append(sold)
                if sold > 0:
                    pr = round(p["preco"] * f_preco(d), 2)
                    vendas.append(dict(data=d, p=p["id"], s=sid, qtd=sold, preco=pr,
                                       custo=round(cmv / sold, 4), receita=round(sold * pr, 2), cmv=round(cmv, 2)))
                # 4) avarias aleatórias
                if active and rng.random() < 0.004:
                    lt = active[int(rng.integers(0, len(active)))]
                    q = min(lt["q"], max(1, int(round(rng.uniform(0.01, 0.04) * lt["q"]))))
                    lt["q"] -= q
                    perdas.append(dict(p=p["id"], lote=lt["id"], s=sid, data=d, qtd=q,
                                       motivo=MOTIVOS_AVARIA[int(rng.integers(0, 3))], valor=round(q * lt["custo"], 2)))
                    if lt["q"] == 0:
                        lt["status"] = "Esgotado"
                active = [lt for lt in active if lt["q"] > 0]
                # 5) revisão de compra (semanal)
                if (d - INI).days % REVIEW == offset and (d - INI).days > 0:
                    if stock_cen == "RUPT" and d >= date(2026, 11, 5):
                        continue
                    rate = (sum(hist) / len(hist)) if len(hist) >= 28 else p["base"] * sf
                    if len(hist) >= 28:  # ajuste sazonal: mês da cobertura futura / mês médio da janela observada
                        fut = d + timedelta(p["lead"] + REVIEW // 2)
                        past = d - timedelta(len(hist) // 2)
                        rate *= SEASON[p["cat"]][fut.month - 1] / SEASON[p["cat"]][past.month - 1]
                    if rate < 0.05:
                        continue
                    tgt, rop = p["lead"] + REVIEW + SAFETY, p["lead"] + SAFETY
                    if stock_cen == "EXC" and d >= date(2026, 10, 1):
                        tgt = min(120, int(0.9 * p["shelf"])); rop = tgt - 7
                    if stock_cen == "VENC" and d >= date(2026, 10, 12):
                        tgt = min(200, int(2.0 * p["shelf"])); rop = tgt - 7
                    pos = sum(x["q"] for x in active) + sum(o["qtd"] for o in open_orders)
                    if pos < rate * rop:
                        qtd = math.ceil((rate * tgt - pos) / pack) * pack
                        if qtd > 0:
                            new_order(d, qtd, d + timedelta(p["lead"] + int(rng.integers(0, 2))))

    # ---------- DataFrames ----------
    dfc = pd.DataFrame(compras).sort_values(["data", "p", "s"]).reset_index(drop=True)
    map_c = {old: i + 1 for i, old in enumerate(dfc["id"])}
    dfl = pd.DataFrame(lotes).sort_values(["entrada", "p", "s", "id"]).reset_index(drop=True)
    map_l = {old: i + 1 for i, old in enumerate(dfl["id"])}

    compras_df = pd.DataFrame({
        "id_compra": dfc["id"].map(map_c), "data_compra": dfc["data"], "id_produto": dfc["p"], "id_loja": dfc["s"],
        "quantidade_comprada": dfc["qtd"], "custo_unitario": dfc["custo"],
        "valor_total_compra": (dfc["qtd"] * dfc["custo"]).round(2), "data_prevista_recebimento": dfc["rec"],
        "status_recebimento": np.where(dfc["rec"] <= FIM, "Recebida", "Em trânsito")})
    lotes_df = pd.DataFrame({
        "id_lote": dfl["id"].map(map_l), "id_compra": dfl["compra"].map(map_c), "id_produto": dfl["p"],
        "id_loja": dfl["s"], "data_entrada": dfl["entrada"], "data_fabricacao": dfl["fab"],
        "data_validade": dfl["val"], "quantidade_inicial": dfl["q0"], "quantidade_atual": dfl["q"],
        "custo_unitario": dfl["custo"], "valor_total_estoque": (dfl["q"] * dfl["custo"]).round(2),
        "status_lote": dfl["status"]})
    dfv = pd.DataFrame(vendas).sort_values(["data", "p", "s"]).reset_index(drop=True)
    vendas_df = pd.DataFrame({
        "id_venda": np.arange(1, len(dfv) + 1), "data_venda": dfv["data"], "id_produto": dfv["p"],
        "id_loja": dfv["s"], "quantidade_vendida": dfv["qtd"], "preco_unitario_venda": dfv["preco"],
        "custo_unitario": dfv["custo"], "receita": dfv["receita"], "custo_total_mercadoria_vendida": dfv["cmv"]})
    dfp = pd.DataFrame(perdas).sort_values(["data", "p", "s"]).reset_index(drop=True)
    perdas_df = pd.DataFrame({
        "id_perda": np.arange(1, len(dfp) + 1), "id_produto": dfp["p"], "id_lote": dfp["lote"].map(map_l),
        "id_loja": dfp["s"], "data_ocorrencia": dfp["data"], "quantidade_perdida": dfp["qtd"],
        "motivo_perda": dfp["motivo"], "valor_financeiro_perda": dfp["valor"]})

    prod_df = pd.DataFrame([dict(
        id_produto=p["id"], sku=p["sku"], nome_produto=p["nome"], categoria=p["cat"], subcategoria=p["sub"],
        marca=p["marca"], unidade_medida="UN", custo_unitario=p["custo"], preco_venda=p["preco"],
        estoque_minimo=p["estmin"], prazo_validade_medio_dias=p["shelf"],
        status_produto="Em descontinuação" if p["cen"] == "SEMG" else "Ativo",
        prazo_reposicao_dias=p["lead"]) for p in prods])
    loja_df = pd.DataFrame([dict(id_loja=l[0], nome_unidade=l[1], tipo_unidade=l[2], cidade=l[3], estado=l[4],
                                 regiao=l[5]) for l in LOJAS])
    cal = pd.date_range("2024-11-01", "2027-12-31")
    cal_df = pd.DataFrame({
        "data": cal.date, "dia": cal.day, "mes": cal.month, "ano": cal.year,
        "nome_mes": [MESES[m - 1] for m in cal.month], "trimestre": cal.quarter,
        "ano_mes": cal.strftime("%Y-%m"), "dia_semana": cal.dayofweek + 1})
    a = (cal_df["ano_mes"] >= "2026-09") & (cal_df["ano_mes"] <= "2026-11")
    b = (cal_df["ano_mes"] >= "2025-09") & (cal_df["ano_mes"] <= "2025-11")
    cal_df["periodo_analise"] = np.where(a, "Atual (Set-Nov/2026)", np.where(b, "Anterior (Set-Nov/2025)", "Outros"))

    for name, df in [("produtos", prod_df), ("lojas", loja_df), ("calendario", cal_df), ("vendas", vendas_df),
                     ("estoque_lotes", lotes_df), ("compras", compras_df), ("perdas", perdas_df),
                     ("cenarios_simulacao", pd.DataFrame(cenarios))]:
        df.to_csv(DATA / f"{name}.csv", index=False, encoding="utf-8")
        print(f"{name}.csv: {len(df):,} linhas")

    ativos = lotes_df[lotes_df.quantidade_atual > 0]
    print(f"\nEstoque a custo em {REF}: R$ {ativos.valor_total_estoque.sum():,.2f} | lotes ativos: {len(ativos)}")
    print(f"Receita total: R$ {vendas_df.receita.sum():,.2f} | Perdas: R$ {perdas_df.valor_financeiro_perda.sum():,.2f}")


if __name__ == "__main__":
    main()
