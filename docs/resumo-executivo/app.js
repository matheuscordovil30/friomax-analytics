// FRIOMAX ANALYTICS — Resumo executivo. Lê ../data/resumo_executivo.json (gerado por python/export_executive_summary.py).
// Nenhuma regra de negócio é recalculada aqui: o JS apenas filtra, soma e conta os valores já calculados em Python/SQL.
const CORES = { "CRÍTICO": "#D64545", "REPOSIÇÃO": "#E8871E", "ATENÇÃO": "#E3B505", "SAUDÁVEL": "#2E9E6A", "SEM GIRO": "#8A94A6" };
const ORDEM = ["CRÍTICO", "REPOSIÇÃO", "ATENÇÃO", "SAUDÁVEL", "SEM GIRO"];
const $ = (s) => document.querySelector(s);
const nf = (d) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
const brl = (v) => (v == null ? "—" : "R$ " + nf(2).format(v));
const num = (v, d = 0) => (v == null ? "—" : nf(d).format(v));
const dt = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "—");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const tag = (c) => `<span class="tag" style="background:${CORES[c] || "#8A94A6"}">${esc(c)}</span>`;
const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

let D, ITEM = {}, CAT_PROD = {}, aba = "saudaveis", ordem = { k: null, asc: true };

const TABS = {
  saudaveis: {
    desc: "Itens (produto × loja) com estoque compatível com a demanda projetada.",
    rows: () => D.listas.saudaveis.map((k) => ITEM[k]),
    cols: [
      ["produto", "Produto", (r) => `${esc(r.produto)}<small>${esc(r.loja)}</small>`],
      ["estoque_qtd", "Estoque atual (un.)", (r) => num(r.estoque_qtd), 1],
      ["giro_medio_atual", "Giro médio (un./mês)", (r) => num(r.giro_medio_atual, 1), 1],
      ["cobertura_dias", "Cobertura (dias)", (r) => num(r.cobertura_dias, 1), 1],
      ["demanda_ate_vencimento", "Demanda prevista até o vencimento (un.)", (r) => num(r.demanda_ate_vencimento, 1), 1],
      ["valor_estoque", "Valor em estoque", (r) => brl(r.valor_estoque), 1],
    ],
  },
  reposicao: {
    desc: "Itens cujo estoque + trânsito não cobre a demanda do prazo de reposição + estoque mínimo.",
    rows: () => D.listas.reposicao.map((k) => ITEM[k]),
    cols: [
      ["produto", "Produto", (r) => `${esc(r.produto)}<small>${esc(r.loja)}</small>`],
      ["estoque_qtd", "Estoque disponível (un.)", (r) => num(r.estoque_qtd) + (r.em_transito ? `<small>+${num(r.em_transito)} em trânsito</small>` : ""), 1],
      ["dem_prev_compra", "Demanda prevista (un.)", (r) => num(r.dem_prev_compra, 1) + `<small>${num(r.dem_prev_lead, 1)} no prazo de reposição</small>`, 1],
      ["qtd_compra_recomendada", "Compra sugerida (un.)", (r) => num(r.qtd_compra_recomendada), 1],
      ["data_ruptura_estimada", "Ruptura estimada", (r) => (r.estoque_qtd <= 0 ? "<b>Já sem estoque</b>" : dt(r.data_ruptura_estimada))],
      ["valor_reposicao", "Valor da reposição", (r) => brl(r.valor_reposicao), 1],
      ["receita_nao_realizada", "Receita potencial não realizada*", (r) => brl(r.receita_nao_realizada), 1],
    ],
  },
  criticos: {
    desc: "Lotes de itens CRÍTICOS com unidades sem previsão de venda até a validade (cada lote aparece uma vez).",
    rows: () => D.listas.criticos_lotes,
    cols: [
      ["produto", "Produto e lote", (r) => `${esc(r.produto)}<small>Lote ${r.id_lote} · ${esc(r.loja)}</small>`],
      ["quantidade", "Qtd. em estoque", (r) => num(r.quantidade), 1],
      ["data_validade", "Validade", (r) => `${dt(r.data_validade)}<small>${r.dias_restantes} dias</small>`],
      ["qtd_risco", "Unid. com risco de não venda", (r) => num(r.qtd_risco, 1), 1],
      ["custo_unitario", "Custo unitário", (r) => brl(r.custo_unitario), 1],
      ["valor_risco", "Valor em risco", (r) => brl(r.valor_risco), 1],
    ],
  },
};

const PRIO = [
  ["excesso", "1. Reduzir ou suspender compras — excesso de estoque", "Capital excedente"],
  ["transferencias", "2a. Transferência entre lojas — evitar vencimento e compra", "Perda/compra evitável"],
  ["promocoes", "2b. Promoção / ação comercial — evitar vencimento", "Perda potencial (teto)"],
  ["reposicao", "3. Repor para evitar ruptura", "Investimento de reposição"],
  ["atencao", "5. Atenção prioritária — risco financeiro, validade e demanda", "Impacto estimado"],
];

function filtros() {
  return { loja: $("#f-loja").value, cat: $("#f-cat").value, q: norm($("#f-busca").value.trim()) };
}
function passa(r, f) {
  if (f.loja && !String(r.loja).includes(f.loja)) return false;
  if (f.cat && (r.categoria || CAT_PROD[r.id_produto]) !== f.cat) return false;
  if (f.q) {
    const it = ITEM[`${r.id_produto}-${r.id_loja}`] || {};
    if (!norm(`${r.produto} ${it.sku || ""} ${r.id_lote || ""}`).includes(f.q)) return false;
  }
  return true;
}

function renderKpis(f) {
  const it = D.itens.filter((r) => passa(r, f));
  const soma = (k, c = () => true) => it.filter(c).reduce((a, r) => a + r[k], 0);
  // visão por produto: classe mais severa entre as lojas do recorte (regra documentada em business_rules.md)
  const pior = {};
  it.forEach((r) => { if (!(r.id_produto in pior) || ORDEM.indexOf(r.classificacao) < ORDEM.indexOf(pior[r.id_produto])) pior[r.id_produto] = r.classificacao; });
  const nProd = (c) => Object.values(pior).filter((v) => v === c).length;
  const nItem = (c) => it.filter((r) => r.classificacao === c).length;
  const ve = soma("valor_estoque"), vr = soma("valor_risco");
  const cards = [
    ["", "Valor total do estoque (custo)", brl(ve), `${it.length} itens produto × loja`],
    ["", "Produtos analisados", num(Object.keys(pior).length), `${new Set(it.map((r) => r.id_loja)).size} lojas`],
    ["red", "Valor em risco de vencimento", brl(vr), ve ? `${num((100 * vr) / ve, 1)}% do estoque · perda potencial a custo` : ""],
    ["orange", "Produtos para reposição", num(nProd("REPOSIÇÃO")), `${nItem("REPOSIÇÃO")} itens · ${brl(soma("valor_reposicao", (r) => r.classificacao === "REPOSIÇÃO"))}`],
    ["red", "Produtos críticos", num(nProd("CRÍTICO")), `${nItem("CRÍTICO")} itens produto × loja`],
    ["green", "Produtos saudáveis", num(nProd("SAUDÁVEL")), `${nItem("SAUDÁVEL")} itens · ${brl(soma("valor_estoque", (r) => r.classificacao === "SAUDÁVEL"))}`],
  ];
  $("#kpis").innerHTML = cards.map(([c, l, v, s]) => `<div class="kpi ${c}"><span>${l}</span><b>${v}</b><small>${s}</small></div>`).join("");
  $("#kpi-nota").innerHTML = "Contagem de produtos pela classe mais severa entre as lojas (cada produto contado uma vez); " +
    "os itens produto × loja são os mesmos do dashboard Streamlit. Produtos em ATENÇÃO/SEM GIRO não entram nestes três cards.";
}

function renderTabela(f) {
  const t = TABS[aba];
  let rows = t.rows().filter((r) => passa(r, f));
  if (ordem.k) {
    const k = ordem.k;
    rows = [...rows].sort((a, b) => ((a[k] ?? -Infinity) > (b[k] ?? -Infinity) ? 1 : (a[k] ?? -Infinity) < (b[k] ?? -Infinity) ? -1 : 0) * (ordem.asc ? 1 : -1));
  }
  $("#tab-desc").innerHTML = t.desc + (aba === "reposicao" ? " *Receita = demanda não atendida × preço de venda (não é lucro)." : "");
  const head = t.cols.map(([k, l, , n]) => `<th data-k="${k}" class="${n ? "n" : ""}">${l}${ordem.k === k ? (ordem.asc ? " ▲" : " ▼") : ""}</th>`).join("");
  const body = rows.map((r) => `<tr data-key="${r.id_produto}-${r.id_loja}">${t.cols.map(([, , fn, n]) => `<td class="${n ? "n" : ""}">${fn(r)}</td>`).join("")}</tr>`).join("");
  $("#tabela").innerHTML = `<thead><tr>${head}</tr></thead><tbody>${body || `<tr><td class="empty" colspan="${t.cols.length}">Nenhum item para os filtros.</td></tr>`}</tbody>`;
  Object.keys(TABS).forEach((k) => ($(`#n-${k}`).textContent = `(${TABS[k].rows().filter((r) => passa(r, f)).length})`));
}

function tabelaPrio(rows, extraRec) {
  if (!rows.length) return `<p class="empty">Nenhuma recomendação para os filtros.</p>`;
  return `<div class="table-wrap"><table><thead><tr><th>Produto</th><th>Problema identificado</th><th>Evidência numérica</th>
    <th>Ação recomendada (sugestão)</th><th class="n">Impacto financeiro estimado</th></tr></thead><tbody>${rows.map((r) =>
    `<tr data-key="${r.id_produto}-${r.id_loja}"><td>${esc(r.produto)}<small>${esc(r.loja)}</small>${tag(r.classificacao)}</td>
    <td>${esc(r.problema)}</td><td>${esc(r.evidencia)}</td><td>${esc(r.acao)}</td>
    <td class="n">${brl(r.impacto)}<small>${esc(r.impacto_tipo)}</small>${extraRec && r.receita_nao_realizada ? `<small>Receita não realizada: ${brl(r.receita_nao_realizada)}</small>` : ""}</td></tr>`).join("")}</tbody></table></div>`;
}

function renderPrio(f) {
  const P = D.prioridades;
  const blocos = PRIO.map(([k, titulo, rotulo]) => {
    const rows = P[k].filter((r) => passa(r, f));
    // totais separados por tipo de impacto: custo (perda/investimento) e receita nunca são somados
    const tipos = {};
    rows.forEach((r) => (tipos[r.impacto_tipo] = (tipos[r.impacto_tipo] || 0) + (r.impacto || 0)));
    let tot = Object.entries(tipos).map(([t, v]) => `${esc(t)}: <b>${brl(v)}</b>`).join(" · ") || `${rotulo}: <b>${brl(0)}</b>`;
    if (k === "reposicao") tot += ` · receita potencial não realizada: <b>${brl(rows.reduce((a, r) => a + r.receita_nao_realizada, 0))}</b>`;
    return [k, `<details class="blk"${k === "atencao" ? " open" : ""}><summary><h3>${titulo}</h3><span class="sum">${rows.length} recomendações · ${tot}</span></summary>${tabelaPrio(rows, k === "reposicao")}</details>`];
  });
  // 4. valor comprometido (soma direta de valor_risco dos itens filtrados; cada lote contado uma vez)
  const it = D.itens.filter((r) => passa(r, f) && r.valor_risco > 0);
  const porCat = {};
  it.forEach((r) => (porCat[r.categoria] = (porCat[r.categoria] || 0) + r.valor_risco));
  const cats = Object.entries(porCat).sort((a, b) => b[1] - a[1]);
  const tot = cats.reduce((a, [, v]) => a + v, 0), max = cats.length ? cats[0][1] : 1;
  const nLotes = it.reduce((a, r) => a + r.lotes.filter((l) => l.qtd_risco > 0).length, 0);
  const comp = `<details class="blk" open><summary><h3>4. Valor financeiro comprometido por risco de vencimento</h3>
    <span class="sum"><b>${brl(tot)}</b> em ${nLotes} lotes · perda potencial a custo (não é prejuízo realizado)</span></summary>
    <div class="bars">${cats.map(([c, v]) => `<div class="bar-row"><span>${esc(c)}</span><i style="width:${(100 * v) / max}%"></i><b>${brl(v)}</b></div>`).join("") || '<p class="empty">Sem valor em risco no recorte.</p>'}</div></details>`;
  const html = blocos.map(([k, h]) => (k === "atencao" ? comp + h : h)).join("");
  $("#prio").innerHTML = html;
}

function detalhe(key) {
  const r = ITEM[key];
  if (!r) return;
  const lotes = r.lotes.length ? `<div class="table-wrap"><table><thead><tr><th>FEFO</th><th>Lote</th><th>Validade</th><th class="n">Qtd.</th>
    <th class="n">Venda prevista</th><th class="n">Em risco</th><th class="n">Valor em risco</th></tr></thead><tbody>${r.lotes.map((l) =>
    `<tr><td>${l.ordem_fefo}</td><td>${l.id_lote}</td><td>${dt(l.data_validade)}<small>${l.dias_restantes} dias</small></td><td class="n">${num(l.quantidade)}</td>
    <td class="n">${num(l.venda_prev, 1)}</td><td class="n">${num(l.qtd_risco, 1)}</td><td class="n">${brl(l.valor_risco)}</td></tr>`).join("")}</tbody></table></div>`
    : `<p class="hint">Sem lotes ativos.</p>`;
  const g = [
    ["Estoque", `${num(r.estoque_qtd)} un.`, brl(r.valor_estoque)], ["Em trânsito", `${num(r.em_transito)} un.`, ""],
    ["Giro Set–Nov/26", `${num(r.giro_medio_atual, 1)} un./mês`, `Set–Nov/25: ${num(r.giro_medio_anterior, 1)} · ${esc(r.tendencia)}`],
    ["Cobertura", `${num(r.cobertura_dias, 1)} dias`, r.data_ruptura_estimada ? `ruptura estimada ${dt(r.data_ruptura_estimada)}` : "sem demanda prevista"],
    ["Demanda prevista 90 dias", `${num(r.dem_prev_90d, 1)} un.`, `prazo de reposição: ${r.prazo_reposicao_dias} dias (${num(r.dem_prev_lead, 1)} un.)`],
    ["Risco de vencimento", brl(r.valor_risco), `${num(r.qtd_risco, 1)} un. a custo`],
    ["Compra recomendada", brl(r.valor_reposicao), `${num(r.qtd_compra_recomendada)} un.`],
    ["Custo / preço", `${brl(r.custo_unitario)} / ${brl(r.preco_venda)}`, `estoque mínimo ${r.estoque_minimo} un.`],
  ];
  $("#det-body").innerHTML = `<p class="eyebrow" style="color:#5B6678">${esc(r.sku)} · ${esc(r.categoria)}</p><h2>${esc(r.produto)}</h2>
    <p>${esc(r.loja)} ${tag(r.classificacao)}</p><div class="dgrid">${g.map(([a, b, c]) => `<div>${a}<b>${b}</b><small>${c}</small></div>`).join("")}</div>
    <div class="rec"><b>Recomendação (regra de negócio):</b> ${esc(r.recomendacao)}</div><h3>Lotes ativos (ordem FEFO)</h3>${lotes}
    <p class="hint"><a href="${$("#lnk-streamlit").href}" target="_blank" rel="noopener">Ver gráficos e histórico no dashboard Streamlit ↗</a></p>`;
  $("#det").hidden = false;
}

function render() {
  const f = filtros();
  renderKpis(f); renderTabela(f); renderPrio(f);
}

fetch("../data/resumo_executivo.json", { cache: "no-cache" })
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((d) => {
    D = d;
    d.itens.forEach((i) => { ITEM[`${i.id_produto}-${i.id_loja}`] = i; CAT_PROD[i.id_produto] = i.categoria; });
    const opt = (sel, vals) => vals.forEach((v) => sel.insertAdjacentHTML("beforeend", `<option>${esc(v)}</option>`));
    opt($("#f-loja"), [...new Set(d.itens.map((i) => i.loja))].sort());
    opt($("#f-cat"), [...new Set(d.itens.map((i) => i.categoria))].sort());
    $("#meta").innerHTML = `Data de referência dos dados: <b>${dt(d.meta.data_referencia)}</b> · JSON gerado em ${new Date(d.meta.gerado_em).toLocaleString("pt-BR")}` +
      ` · ${d.kpis.produtos_analisados} produtos × ${d.kpis.lojas} lojas · KPIs conferidos com as views SQL`;
    $("#lim").innerHTML = d.limitacoes.map((l) => `<li>${esc(l)}</li>`).join("");
    render();
  })
  .catch((e) => { $("#meta").textContent = "Não foi possível carregar os dados (" + e.message + ")."; });

["#f-loja", "#f-cat"].forEach((s) => $(s).addEventListener("change", render));
$("#f-busca").addEventListener("input", render);
$("#f-limpar").addEventListener("click", () => { $("#f-loja").value = ""; $("#f-cat").value = ""; $("#f-busca").value = ""; render(); });
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("on", x === b));
  aba = b.dataset.tab; ordem = { k: null, asc: true }; render();
}));
$("#tabela").addEventListener("click", (e) => {
  const th = e.target.closest("th");
  if (th) { ordem = { k: th.dataset.k, asc: ordem.k === th.dataset.k ? !ordem.asc : false }; renderTabela(filtros()); return; }
  const tr = e.target.closest("tr[data-key]"); if (tr) detalhe(tr.dataset.key);
});
$("#prio").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-key]"); if (tr) detalhe(tr.dataset.key); });
$("#det").addEventListener("click", (e) => { if (e.target.id === "det" || e.target.closest(".close")) $("#det").hidden = true; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("#det").hidden = true; });
