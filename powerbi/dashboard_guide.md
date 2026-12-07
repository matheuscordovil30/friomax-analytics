# Guia de construção do dashboard no Power BI Desktop

> **Status honesto:** o arquivo `.pbix` **não foi gerado automaticamente** (Power BI Desktop é um aplicativo
> Windows e não pode ser executado no ambiente em que o projeto foi construído). Este guia + `medidas_dax.md` +
> `friomax_theme.json` permitem montar o dashboard em ~1 hora. Tudo que o dashboard exibe já foi calculado e
> validado nas views do PostgreSQL — o Power BI só visualiza.

Tempo estimado: 60–90 min. Pré-requisito: banco carregado (ver README, passos 1–5).

## 1. Conectar ao PostgreSQL
1. **Obter dados → Banco de dados PostgreSQL** → Servidor `localhost:5432`, Banco `friomax` → modo **Importar**.
2. Credenciais: usuário/senha do seu PostgreSQL local (não salve no repositório).
3. Selecione: `dim_produtos`, `dim_lojas`, `dim_calendario`, `fato_vendas`, `fato_perda`,
   `vw_classificacao_produto_loja`, `vw_lotes_analise`, `vw_reposicao`, `vw_vendas_previsao_mensal`.
4. **Transformar dados** → renomear as tabelas conforme a tabela de `medidas_dax.md`.
   (Se o conector pedir o driver Npgsql, instale a versão sugerida pelo próprio Power BI.)
   Alternativa sem PostgreSQL: **Obter dados → Texto/CSV** nos arquivos de `data/` (as views só existem no banco;
   nesse caso use `classificacao_python.csv` e `prev_lotes.csv` como `Classificacao` e `Lotes`).

## 2. Modelo (aba Modelo) — todas as relações *um-para-muitos*, filtro em um sentido (dimensão → fato)
| De (1)                         | Para (*)                                      |
|--------------------------------|-----------------------------------------------|
| `Produtos[id_produto]`         | `Vendas`, `Perdas`, `Classificacao`, `Lotes`, `Reposicao`, `VendasPrev` (`id_produto`) |
| `Lojas[id_loja]`               | `Vendas`, `Perdas`, `Classificacao`, `Lotes`, `Reposicao`, `VendasPrev` (`id_loja`)    |
| `Calendario[data]`             | `Vendas[data_venda]`, `Perdas[data_ocorrencia]` |

- `Calendario`: **Ferramentas de tabela → Marcar como tabela de datas** (coluna `data`). Ordenar `nome_mes` por `mes`.
- Em `Lojas`, filtre `tipo_unidade = "Loja"` no Power Query (o Centro de Distribuição não tem vendas/estoque).
- Crie `_Medidas` e cole as medidas de `medidas_dax.md`.
- Formate: valores em R$ (`Valor ...`), percentuais (`... %`), inteiros (`Qtd ...`).

## 3. Tema e estilo
**Exibir → Temas → Procurar temas** → `powerbi/friomax_theme.json`. Fundo da página `#F4F6F9`; cartões brancos com
borda `#D5DBE3`; títulos `#0B2A4A` (Segoe UI Semibold). Paleta de alertas: CRÍTICO `#C0392B`, REPOSIÇÃO `#E67E22`,
ATENÇÃO `#F1C40F`, SAUDÁVEL `#2E8B57`, SEM GIRO `#7F8C8D`. Tamanho de página 16:9 (1280×720).

Barra de navegação (todas as páginas): 5 botões → **Inserir → Botões → Navegador de páginas** (ou botões com ação *Navegação de página*).

## 4. Páginas

### Página 1 — Visão Executiva  (`P1_Executiva`)
- **Segmentações (topo):** `Lojas[nome_unidade]`, `Produtos[categoria]`, `Classificacao[classificacao]` (lista/botões), `Calendario[ano_mes]` (entre; só afeta vendas).
- **Cartões (linha de 8):** `Valor Estoque` · `Produtos em Estoque` · `Produtos Criticos` · `Valor em Risco` · `Produtos Reposicao` · `Pct Estoque Saudavel` · `Giro Medio Mensal 2026` · `Variacao Giro %` (com `Variacao Receita %` como subtítulo).
- **Gráficos:**
  1. Rosca/barras: `Valor Estoque` por `Produtos[categoria]`.
  2. Barras empilhadas 100% ou colunas: `Valor Estoque` por `Classificacao[classificacao]` — cor por classe (tema).
  3. Colunas agrupadas: `Qtd Set-Nov 2025` × `Qtd Set-Nov 2026` por `Produtos[categoria]`.
  4. Linhas: `Qtd Vendida` e `Qtd Vendida Ano Anterior` por `Calendario[ano_mes]`.
  5. Barras horizontais Top 10: `Valor Estoque` por `Produtos[nome_produto]` (filtro Top N).
- **Drill-through:** clique direito numa barra de produto → *Drill-through → Produto*.

### Página 2 — Risco de Vencimento e Perdas  (`P2_Vencimento`)
- Cartões: `Valor em Risco`, `Qtd em Risco`, `Lotes Vencendo 30d`, `Valor Vencendo 30d`, `Perdas por Vencimento` (12m).
- Barras Top 10 `Valor Lote em Risco` por `Produtos[nome_produto]` (ranking de perdas potenciais).
- Colunas: `Valor Lote em Risco` por `Lotes[faixa_vencimento]` (ordenar: 0-7, 8-15, 16-30, 31-60, >60).
- Linha: `Perdas Realizadas` por `Calendario[ano_mes]`, legenda `Perdas[motivo_perda]`.
- **Tabela detalhada (produto × lote):** `nome_produto`, `nome_unidade`, `id_lote`, `data_validade`, `dias_restantes`,
  `quantidade_atual`, `venda_prevista_ate_validade`, `qtd_em_risco`, `valor_em_risco`, `status_risco`
  (formatação condicional: barra de dados em `valor_em_risco`; cor por `status_risco`). Ordenar por `dias_restantes`.

### Página 3 — Giro e Demanda  (`P3_Giro`)
- Cartões: `Giro Medio Mensal 2026`, `Giro Medio Mensal 2025`, `Variacao Giro %`.
- Tabela/matriz por produto: `Giro Medio Mensal 2025`, `Giro Medio Mensal 2026`, `Variacao Giro %`, `Tendencia Demanda` (ícones ▲▼).
- Barras divergentes: `Variacao Giro %` por produto (filtrar Top 10 maiores e Top 10 menores em dois visuais).
- Tabela "Sem giro": `Classificacao` filtrada por `classificacao = "SEM GIRO"` → `nome_produto`, `nome_unidade`, `estoque_qtd`, `valor_estoque`.
- Linha: `VendasPrev` — `Quantidade` por `ano_mes`, legenda `tipo` (Realizado × Previsto, próximos 6 meses).

### Página 4 — Compras e Reposição  (`P4_Compras`)
- Cartões: `Itens Reposicao`, `Qtd Compra Recomendada`, `Valor Reposicao`.
- Tabela (`Reposicao`): `nome_produto`, `nome_unidade`, `estoque_disponivel`, `em_transito`, `demanda_prevista_lead_time`,
  `prazo_reposicao_dias`, `estoque_minimo`, `qtd_compra_recomendada`, `valor_reposicao` — ordenar por `valor_reposicao` desc.
- Barras: `Valor Reposicao` por `Produtos[categoria]`.
- Dispersão (opcional): X = `Estoque Disponivel`, Y = `Demanda Lead Time`, detalhe = produto (abaixo da diagonal = ruptura).

### Página 5 — Análise Individual do Produto  (`P5_Produto`, página de drill-through)
- **Drill-through:** arraste `Produtos[nome_produto]` para "Adicionar campos de drill-through"; mantenha "Manter todos os filtros".
- Título: `Titulo Produto`; cartões: `Classe Produto` (cor via `Cor Classe`), `Qtd Estoque`, `Valor Estoque`, `Giro Medio Mensal 2026`, `Variacao Giro %`, `Qtd Prevista` (próx. 3 meses), `Qtd Lote em Risco`, categoria.
- Linhas: `Qtd Vendida` × `Qtd Vendida Ano Anterior` por `Calendario[ano_mes]` (histórico + comparação anual); `Quantidade` por `VendasPrev[ano_mes]` com legenda `tipo` (demanda projetada).
- **Tabela de lotes:** `ordem_fefo`, `id_lote`, `data_validade`, `dias_restantes`, `quantidade_atual`, `venda_prevista_ate_validade`, `qtd_em_risco`, `valor_em_risco`, `status_risco`.
- Cartão de texto: medida `Recomendacao` (ativar quebra de linha).
- Botão "Voltar" (ação *Voltar*).

## 5. Interatividade (Exibir → Editar interações)
- Segmentações sincronizadas (Exibir → Sincronizar segmentações) em todas as páginas: Loja, Categoria, Classificação.
- Clicar em barra/fatia de qualquer gráfico filtra cartões e tabelas (comportamento padrão — conferir que a tabela de lotes está como *filtro*, não *destaque*).
- **Tooltip de página:** crie `TT_Produto` (Tipo de página = Dica de ferramenta, 320×200) com `Classe Produto`, `Qtd Estoque`, `Valor Estoque`, `Menor Prazo Validade`, `Recomendacao`; use em gráficos por produto (Formatar → Dica de ferramenta → Tipo: Página).
- **Indicadores/Bookmarks:** "Foco em críticos" (segmentação Classificação = CRÍTICO) e "Limpar filtros".

## 6. Testes manuais antes de publicar (marcar um a um)
- [ ] Soma de `Valor Estoque` na P1 = **R$ 300.066,43** (mesmo valor de `SELECT SUM(valor_total_estoque) FROM fato_estoque_lotes WHERE status_lote='Ativo'`).
- [ ] `Valor em Risco` = R$ 62.916,23; `Itens Reposicao` = 18; `Produtos Criticos` = 6.
- [ ] Filtrar uma loja atualiza todos os cartões e gráficos.
- [ ] Drill-through de "Salmão Posta 500g" mostra 3 lojas e seus lotes com validades distintas.
- [ ] Tooltip aparece ao passar o mouse nas barras de produto.
- [ ] Navegação entre as 5 páginas funciona; "Voltar" retorna à origem.
- [ ] Salve como `powerbi/FRIOMAX_Dashboard.pbix` (arquivo pequeno; pode ser versionado no GitHub — não contém credenciais, apenas dados fictícios importados).

Atualizar dados depois de rodar os scripts: **Página Inicial → Atualizar**.
