// Links do projeto. Vazio = exibido com o texto de STATUS_VAZIO.
const LINKS = {
  streamlit: "https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/",
  github: "https://github.com/matheuscordovil30/friomax-analytics",
  docs: "https://github.com/matheuscordovil30/friomax-analytics/tree/main/documentation",
};
const STATUS_VAZIO = {
  streamlit: "Publicação em breve",
  github: "Repositório privado — disponível sob solicitação",
  docs: "Em breve",
};

const SHOTS = [
  ["Visão executiva", "streamlit_01_visao_executiva.png", "KPIs executivos, valor por classificação e capital imobilizado por categoria."],
  ["Risco de vencimento", "streamlit_02_risco_vencimento.png", "Projeção FEFO: valor em risco por faixa de vencimento e lotes com risco."],
  ["Giro e demanda", "streamlit_03_giro_demanda.png", "Vendas realizadas, previsão de 6 meses e comparação anual do giro."],
  ["Reposição", "streamlit_04_reposicao.png", "Itens em REPOSIÇÃO com quantidade e valor de compra recomendada."],
  ["Produto e lotes", "streamlit_05_produto_lotes.png", "Detalhamento individual: classificação por loja, recomendação e lotes em ordem FEFO."],
  ["Recomendações", "streamlit_06_recomendacoes.png", "Recomendações por produto×loja geradas pelas regras de negócio, com exportação CSV."],
  ["Dashboard HTML", "html_dashboard_visao_geral.png", "Dashboard HTML complementar (arquivo único, funciona offline)."],
];

document.querySelectorAll("[data-link]").forEach((a) => {
  const key = a.dataset.link, url = LINKS[key];
  const status = document.querySelector(`[data-status="${key}"]`);
  if (url) {
    a.href = url; a.target = "_blank"; a.rel = "noopener";
    if (status) status.textContent = url.replace(/^https?:\/\//, "");
  } else {
    if (a.classList.contains("lcard")) { a.classList.add("disabled"); a.removeAttribute("href"); }
    if (status) status.textContent = STATUS_VAZIO[key];
  }
});

const tabs = document.querySelector(".tabs"), img = document.getElementById("shot"), cap = document.getElementById("shot-cap");
SHOTS.forEach(([label, file, text], i) => {
  const b = document.createElement("button");
  b.textContent = label; b.setAttribute("role", "tab");
  b.onclick = () => {
    tabs.querySelectorAll("button").forEach((x) => x.classList.remove("active"));
    b.classList.add("active"); img.src = "img/" + file; img.alt = label; cap.textContent = text;
  };
  tabs.appendChild(b);
  if (i === 0) b.click();
});

const lb = document.querySelector(".lightbox");
img.onclick = () => { lb.querySelector("img").src = img.src; lb.hidden = false; };
lb.onclick = () => { lb.hidden = true; };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") lb.hidden = true; });

const menu = document.querySelector(".menu-btn"), nav = document.querySelector(".links");
menu.onclick = () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); };
nav.querySelectorAll("a").forEach((a) => (a.onclick = () => nav.classList.remove("open")));
