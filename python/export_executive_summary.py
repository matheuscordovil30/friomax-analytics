"""
Gera docs/data/resumo_executivo.json (consumido pelo Resumo Executivo no GitHub Pages).

Fontes (nenhum indicador existente é recalculado):
  - data/dashboard_snapshot.json  -> saída das views SQL (a mesma que alimenta o Streamlit)
  - data/produtos.csv             -> preço de venda, prazo de reposição (cadastro)
  - data/prev_produto_loja.csv    -> demanda prevista no prazo de reposição (python/demand_forecast.py)
  - data/parametros.csv           -> data de referência

Campos DERIVADOS (documentados em documentation/executive_summary.md):
  - data estimada de ruptura      = data_ref + cobertura_dias (cobertura da view; sem considerar o trânsito)
  - receita potencial não realizada = max(0, demanda no prazo de reposição − estoque − trânsito) × preço de venda
  - transferência entre lojas     = qtd em risco numa loja alocada (uma única vez) à necessidade de compra de outra
Somente biblioteca padrão (roda no GitHub Actions sem instalar dependências).

Uso:  python python/export_executive_summary.py   (após python/export_snapshot.py)
"""
import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "docs" / "data" / "resumo_executivo.json"
ORDEM = {"CRÍTICO": 1, "REPOSIÇÃO": 2, "ATENÇÃO": 3, "SAUDÁVEL": 4, "SEM GIRO": 5}


def ler_csv(nome):
    with open(DATA / nome, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def r2(v):
    return round(float(v) + 0.0, 2)


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def dbr(iso):
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def main():
    snap = json.loads((DATA / "dashboard_snapshot.json").read_text(encoding="utf-8"))
    rows, lots, kpis_sql = snap["rows"], snap["lots"], {k: float(v) for k, v in snap["kpis"].items()}
    params = {p["chave"]: p["valor"] for p in ler_csv("parametros.csv")}
    data_ref = date.fromisoformat(params["data_referencia"])
    prod = {int(p["id_produto"]): p for p in ler_csv("produtos.csv")}
    prev = {(int(p["id_produto"]), int(p["id_loja"])): p for p in ler_csv("prev_produto_loja.csv")}
    item = {(r["id_produto"], r["id_loja"]): r for r in rows}

    # ---------------- conferência: mesmas agregações de vw_kpis_executivos (idem streamlit_app.kpis_view)
    soma = lambda campo, cond=lambda r: True: sum(r[campo] for r in rows if cond(r))
    conf = {
        "valor_total_estoque": soma("valor_estoque"),
        "valor_em_risco_vencimento": soma("valor_risco"),
        "valor_excedente": soma("valor_excedente"),
        "valor_reposicao_estimado": soma("valor_reposicao"),
        "itens_criticos": sum(r["classificacao"] == "CRÍTICO" for r in rows),
        "itens_reposicao": sum(r["classificacao"] == "REPOSIÇÃO" for r in rows),
        "produtos_total": len({r["id_produto"] for r in rows}),
        "produtos_criticos": len({r["id_produto"] for r in rows if r["classificacao"] == "CRÍTICO"}),
        "valor_estoque_saudavel": soma("valor_estoque", lambda r: r["classificacao"] == "SAUDÁVEL"),
    }
    diverg = {k: (round(v, 2), kpis_sql[k]) for k, v in conf.items() if abs(v - kpis_sql[k]) > 0.01}
    assert not diverg, f"Divergência com vw_kpis_executivos: {diverg}"
    soma_lotes = sum(l["valor_risco"] for l in lots)
    assert abs(soma_lotes - kpis_sql["valor_em_risco_vencimento"]) < 0.05, "risco por lote ≠ risco por item"

    # ---------------- visão por produto (regra documentada: classe mais severa entre as lojas)
    classe_prod = {}
    for r in rows:
        atual = classe_prod.get(r["id_produto"])
        if atual is None or ORDEM[r["classificacao"]] < ORDEM[atual]:
            classe_prod[r["id_produto"]] = r["classificacao"]
    produtos_por_classe = {c: sum(v == c for v in classe_prod.values()) for c in ORDEM}
    itens_por_classe = {c: sum(r["classificacao"] == c for r in rows) for c in ORDEM}

    lots_por_item = defaultdict(list)
    for l in lots:
        lots_por_item[(l["id_produto"], l["id_loja"])].append(l)

    def base(r):
        return {"id_produto": r["id_produto"], "id_loja": r["id_loja"], "produto": r["nome_produto"],
                "sku": r["sku"], "categoria": r["categoria"], "loja": r["nome_unidade"],
                "classificacao": r["classificacao"], "recomendacao": r["recomendacao"]}

    # ---------------- detalhe por item (produto × loja) — usado no painel de detalhamento
    itens = []
    for r in rows:
        k = (r["id_produto"], r["id_loja"])
        p, pv = prod[r["id_produto"]], prev[k]
        dem_lead = float(pv["dem_prev_lead"])
        cob = r["cobertura_dias"]
        ruptura = None
        if r["giro_medio_atual"] > 0 and cob is not None:
            ruptura = (data_ref + timedelta(days=math.floor(cob))).isoformat()
        nao_atendida = max(0.0, dem_lead - r["estoque_qtd"] - r["em_transito"])
        itens.append({
            **base(r),
            "estoque_qtd": r["estoque_qtd"], "em_transito": r["em_transito"], "valor_estoque": r2(r["valor_estoque"]),
            "giro_medio_atual": r["giro_medio_atual"], "giro_medio_anterior": r["giro_medio_anterior"],
            "variacao_pct": r["variacao_pct"], "tendencia": r["tendencia"], "dem_prev_90d": r["dem_prev_90d"],
            "cobertura_dias": cob, "estoque_minimo": int(p["estoque_minimo"]),
            "prazo_reposicao_dias": int(p["prazo_reposicao_dias"]), "dem_prev_lead": dem_lead,
            "dem_prev_compra": float(pv["dem_prev_compra"]), "custo_unitario": float(p["custo_unitario"]),
            "preco_venda": float(p["preco_venda"]),
            "demanda_ate_vencimento": round(sum(l["venda_prev"] for l in lots_por_item[k]), 1),
            "qtd_risco": r["qtd_risco"], "valor_risco": r2(r["valor_risco"]),
            "qtd_excedente": r["qtd_excedente"], "valor_excedente": r2(r["valor_excedente"]),
            "qtd_compra_recomendada": r["qtd_compra_recomendada"], "valor_reposicao": r2(r["valor_reposicao"]),
            "data_ruptura_estimada": ruptura,
            "demanda_nao_atendida": round(nao_atendida, 1),
            "receita_nao_realizada": r2(nao_atendida * float(p["preco_venda"])),
            "lotes": sorted(({"id_lote": l["id_lote"], "ordem_fefo": l["ordem_fefo"],
                              "data_validade": l["data_validade"], "dias_restantes": l["dias_restantes"],
                              "quantidade": l["quantidade_atual"], "venda_prev": l["venda_prev"],
                              "qtd_risco": l["qtd_risco"], "valor_risco": r2(l["valor_risco"]),
                              "custo_unitario": r2(l["valor"] / l["quantidade_atual"]) if l["quantidade_atual"] else None,
                              "status_risco": l["status_risco"]} for l in lots_por_item[k]),
                            key=lambda x: x["ordem_fefo"]),
        })
    por_chave = {(i["id_produto"], i["id_loja"]): i for i in itens}

    # ---------------- listas principais (cada item/lote aparece uma única vez)
    saudaveis = sorted((i for i in itens if i["classificacao"] == "SAUDÁVEL"), key=lambda i: -i["valor_estoque"])
    reposicao = sorted((i for i in itens if i["classificacao"] == "REPOSIÇÃO"), key=lambda i: -i["valor_reposicao"])
    criticos_lotes = []
    for i in itens:
        if i["classificacao"] != "CRÍTICO":
            continue
        for l in i["lotes"]:
            if l["qtd_risco"] > 0:
                criticos_lotes.append({"id_produto": i["id_produto"], "id_loja": i["id_loja"], "produto": i["produto"],
                                       "categoria": i["categoria"], "loja": i["loja"], **l})
    criticos_lotes.sort(key=lambda l: -l["valor_risco"])

    # ---------------- PRIORIDADES DE AÇÃO (sugestões baseadas nos dados, não ações executadas)
    # 1. excesso de estoque -> reduzir/suspender compras
    excesso = []
    for i in itens:
        if i["valor_excedente"] <= 0 and not (i["classificacao"] == "SEM GIRO" and i["estoque_qtd"] > 0):
            continue
        if i["classificacao"] in ("CRÍTICO", "SEM GIRO"):
            acao = "Suspender novas compras até o estoque em risco ser consumido ou baixado."
        else:
            acao = "Reduzir o volume das próximas compras até a cobertura voltar ao limite de 90 dias."
        if i["em_transito"] > 0:
            acao += f" Avaliar adiamento do pedido em trânsito ({i['em_transito']:.0f} un.)."
        cob = f"cobertura de {i['cobertura_dias']:.0f} dias" if i["cobertura_dias"] is not None else "sem demanda prevista"
        excesso.append({**{k: i[k] for k in ("id_produto", "id_loja", "produto", "loja", "classificacao")},
                        "problema": "Estoque acima da demanda prevista",
                        "evidencia": f"{i['estoque_qtd']:.0f} un. em estoque, {cob}; excedente de {i['qtd_excedente']:.0f} un.",
                        "acao": acao, "impacto": i["valor_excedente"],
                        "impacto_tipo": "Capital imobilizado excedente (a custo)"})
    excesso.sort(key=lambda x: -x["impacto"])

    # 2. transferência entre lojas (alocação gulosa, cada unidade em risco usada uma vez) e promoção
    risco_lotes = defaultdict(list)  # produto -> lotes vendáveis com risco
    for i in itens:
        for l in i["lotes"]:
            if l["qtd_risco"] > 0 and l["dias_restantes"] > 0:
                risco_lotes[i["id_produto"]].append({**l, "id_loja": i["id_loja"], "loja": i["loja"],
                                                     "saldo": l["qtd_risco"]})
    transferencias = []
    for pid, lst in risco_lotes.items():
        destinos = sorted((i for i in itens if i["id_produto"] == pid and i["classificacao"] == "REPOSIÇÃO"
                           and i["qtd_compra_recomendada"] > 0), key=lambda i: -i["qtd_compra_recomendada"])
        for d in destinos:
            necessidade = d["qtd_compra_recomendada"]
            for l in sorted(lst, key=lambda l: l["dias_restantes"]):
                if l["id_loja"] == d["id_loja"] or l["saldo"] <= 0 or necessidade <= 0:
                    continue
                q = min(l["saldo"], necessidade)
                l["saldo"] -= q
                necessidade -= q
                transferencias.append({
                    "id_produto": pid, "id_loja": l["id_loja"], "produto": d["produto"],
                    "loja": f"{l['loja']} → {d['loja']}", "classificacao": por_chave[(pid, l['id_loja'])]["classificacao"],
                    "problema": "Lote com risco de vencimento numa loja e necessidade de compra em outra",
                    "evidencia": (f"Lote {l['id_lote']}: {l['qtd_risco']:.0f} un. sem previsão de venda até "
                                  f"{dbr(l['data_validade'])} ({l['dias_restantes']} dias); destino precisa de "
                                  f"{d['qtd_compra_recomendada']:.0f} un."),
                    "acao": f"Avaliar transferência de {q:.0f} un. (se a validade e a logística permitirem), "
                            f"reduzindo a compra no destino.",
                    "impacto": r2(l["valor_risco"] * q / l["qtd_risco"]),  # proporcional ao valor do lote
                    "impacto_tipo": "Perda potencial evitável + compra evitada (a custo)"})
    promocoes = []
    for pid, lst in risco_lotes.items():
        for l in lst:
            if l["saldo"] <= 0:
                continue
            valor = r2(l["valor_risco"] * l["saldo"] / l["qtd_risco"])  # saldo não alocado em transferência
            promocoes.append({
                "id_produto": pid, "id_loja": l["id_loja"], "produto": por_chave[(pid, l["id_loja"])]["produto"],
                "loja": l["loja"], "classificacao": por_chave[(pid, l["id_loja"])]["classificacao"],
                "problema": "Unidades sem previsão de venda até a validade",
                "evidencia": f"Lote {l['id_lote']}: {l['saldo']:.0f} de {l['quantidade']:.0f} un. em risco; vence em "
                             f"{dbr(l['data_validade'])} ({l['dias_restantes']} dias)",
                "acao": "Avaliar promoção/ponto extra antecipado para acelerar o giro do lote (FEFO).",
                "impacto": valor, "impacto_tipo": "Perda potencial por vencimento (teto, a custo)"})
    promocoes.sort(key=lambda x: (-x["impacto"]))
    transferencias.sort(key=lambda x: -x["impacto"])

    # 3. reposição para evitar ruptura
    repor = [{**{k: i[k] for k in ("id_produto", "id_loja", "produto", "loja", "classificacao")},
              "problema": "Estoque + trânsito não cobre a demanda do prazo de reposição + estoque mínimo",
              "evidencia": (f"{i['estoque_qtd'] + i['em_transito']:.0f} un. disponíveis+trânsito vs. "
                            f"{i['dem_prev_lead']:.0f} un. previstas em {i['prazo_reposicao_dias']} dias + mínimo "
                            f"{i['estoque_minimo']}"),
              "acao": f"Iniciar compra de {i['qtd_compra_recomendada']:.0f} un.",
              "impacto": i["valor_reposicao"], "impacto_tipo": "Investimento de reposição (a custo)",
              "receita_nao_realizada": i["receita_nao_realizada"]} for i in reposicao]

    # 4. valor comprometido por risco de vencimento (cada lote contado uma vez)
    comp_cat = defaultdict(float)
    comp_cls = defaultdict(float)
    for i in itens:
        comp_cat[i["categoria"]] += i["valor_risco"]
        comp_cls[i["classificacao"]] += i["valor_risco"]
    comprometido = {
        "total": r2(soma_lotes), "lotes_com_risco": sum(l["qtd_risco"] > 0 for l in lots),
        "unidades_em_risco": round(sum(l["qtd_risco"] for l in lots), 1),
        "por_categoria": sorted(({"categoria": k, "valor": r2(v)} for k, v in comp_cat.items() if v > 0),
                                key=lambda x: -x["valor"]),
        "por_classificacao": [{"classificacao": k, "valor": r2(comp_cls[k])} for k in ORDEM if comp_cls[k] > 0],
    }

    # 5. atenção prioritária: CRÍTICO com lote vencendo em até 30 dias OU ruptura antes da reposição chegar
    prioritarios = []
    for i in itens:
        venc30 = [l for l in i["lotes"] if l["qtd_risco"] > 0 and l["dias_restantes"] <= 30]
        if i["classificacao"] == "CRÍTICO" and venc30:
            l0 = min(venc30, key=lambda l: l["dias_restantes"])
            prioritarios.append({**{k: i[k] for k in ("id_produto", "id_loja", "produto", "loja", "classificacao")},
                                 "problema": "Alto valor em risco com vencimento próximo",
                                 "evidencia": f"{brl(i['valor_risco'])} em risco; lote {l0['id_lote']} vence em "
                                              f"{l0['dias_restantes']} dias; giro {i['giro_medio_atual']:.0f} un./mês",
                                 "acao": "Priorizar escoamento (promoção/transferência) e suspender compras.",
                                 "impacto": i["valor_risco"], "impacto_tipo": "Perda potencial por vencimento (a custo)"})
        elif (i["classificacao"] == "REPOSIÇÃO" and i["cobertura_dias"] is not None
              and i["cobertura_dias"] < i["prazo_reposicao_dias"] and i["receita_nao_realizada"] > 0):
            prioritarios.append({**{k: i[k] for k in ("id_produto", "id_loja", "produto", "loja", "classificacao")},
                                 "problema": "Ruptura prevista antes de uma nova compra chegar",
                                 "evidencia": f"Cobertura de {i['cobertura_dias']:.1f} dias < prazo de reposição de "
                                              f"{i['prazo_reposicao_dias']} dias; {i['demanda_nao_atendida']:.0f} un. "
                                              f"de demanda sem estoque",
                                 "acao": "Compra urgente / verificar antecipação do pedido em trânsito.",
                                 "impacto": i["receita_nao_realizada"],
                                 "impacto_tipo": "Receita potencial não realizada (a preço de venda)"})
    prioritarios.sort(key=lambda x: (x["classificacao"] != "CRÍTICO", -x["impacto"]))

    chave = lambda i: f"{i['id_produto']}-{i['id_loja']}"
    out = {
        "meta": {
            "empresa": "FRIOMAX (empresa fictícia)", "dados_ficticios": True,
            "data_referencia": data_ref.isoformat(),
            "gerado_em": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "fonte": "data/dashboard_snapshot.json (views SQL) + data/produtos.csv + data/prev_produto_loja.csv",
            "kpis_conferidos_com_sql": True,
        },
        "kpis": {
            "valor_total_estoque": kpis_sql["valor_total_estoque"],
            "produtos_analisados": int(kpis_sql["produtos_total"]),
            "itens_analisados": len(rows),
            "lojas": len({r["id_loja"] for r in rows}),
            "valor_em_risco_vencimento": kpis_sql["valor_em_risco_vencimento"],
            "valor_excedente": kpis_sql["valor_excedente"],
            "valor_reposicao_estimado": kpis_sql["valor_reposicao_estimado"],
            "receita_nao_realizada_estimada": r2(sum(i["receita_nao_realizada"] for i in itens)),
            "itens_por_classe": itens_por_classe,
            "produtos_por_classe": produtos_por_classe,
            "valor_estoque_saudavel": kpis_sql["valor_estoque_saudavel"],
            "pct_estoque_saudavel": kpis_sql["pct_estoque_saudavel"],
        },
        "listas": {"saudaveis": [chave(i) for i in saudaveis], "reposicao": [chave(i) for i in reposicao],
                   "criticos_lotes": criticos_lotes},
        "prioridades": {"excesso": excesso, "transferencias": transferencias, "promocoes": promocoes,
                        "reposicao": repor, "comprometido": comprometido, "atencao": prioritarios},
        "itens": itens,
        "limitacoes": [
            "Data de ruptura = data de referência + cobertura em dias (estoque atual ÷ demanda diária prevista de 90 dias); "
            "não considera a data de chegada das compras em trânsito.",
            "Receita potencial não realizada = demanda do prazo de reposição não coberta por estoque + trânsito × preço de "
            "venda. É receita (faturamento), não lucro, e supõe que o trânsito chega a tempo.",
            "Transferências supõem viabilidade logística e validade suficiente; o custo de frete não está no dataset.",
            "Valor excedente e valor em risco se sobrepõem: não devem ser somados.",
            "Não há dados de margem por promoção; o impacto de promoções é apresentado como teto de perda evitável a custo.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():  # conteúdo idêntico -> mantém o arquivo (e o carimbo gerado_em); evita commits vazios no Actions
        antigo = json.loads(OUT.read_text(encoding="utf-8"))
        antigo["meta"]["gerado_em"] = out["meta"]["gerado_em"]
        if antigo == json.loads(json.dumps(out, ensure_ascii=False)):
            print(f"{OUT.relative_to(ROOT)}: sem alterações nos dados")
            return
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(itens)} itens | saudáveis {len(saudaveis)} | reposição {len(reposicao)} | "
          f"lotes críticos {len(criticos_lotes)} | excesso {len(excesso)} | transf. {len(transferencias)} | "
          f"promoções {len(promocoes)} | prioritários {len(prioritarios)} | {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
