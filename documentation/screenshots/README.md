# Guia de capturas de tela (prints)

Salve **todas** as imagens nesta pasta (`documentation/screenshots/`) com os nomes exatos abaixo — o README principal já aponta para eles.
Resolução sugerida: 1600 px de largura, PNG, sem dados pessoais na barra do Windows (feche abas/notificações).
**Atalho Windows:** `Win + Shift + S`.

> Antes de publicar, confira que os 8 arquivos existem. Enquanto algum estiver faltando, a imagem aparece "quebrada" no README do GitHub.
> As 2 imagens `html_*.png` abaixo já foram capturadas do dashboard HTML complementar (reais, geradas por este projeto).

| # | Arquivo | Abrir | O que deve aparecer | Filtro / seleção | Objetivo | Seção do README |
|---|---|---|---|---|---|---|
| 01 | `print_01_dashboard_executivo.png` | Power BI → página **Visão Executiva** | 8 cartões (estoque, produtos, críticos, valor em risco, reposição, % saudável, giro, comparação anual) + gráficos de categoria e classificação | Sem filtros | Mostrar onde está o dinheiro parado | Prints do dashboard → Visão Executiva |
| 02 | `print_02_vencimento.png` | Power BI → **Risco de Vencimento e Perdas** | Ranking de risco, faixas de vencimento, tabela produto×lote (validade, dias, qtd e valor em risco) | Sem filtros; tabela ordenada por dias restantes | Mostrar o que vai vencer e quanto custa | Risco de vencimento |
| 03 | `print_03_giro.png` | Power BI → **Giro e Demanda** | Giro 2026 × 2025, variação %, crescimento/queda, sem giro e previsão | Sem filtros | Mostrar demanda e previsão | Giro e demanda |
| 04 | `print_04_reposicao.png` | Power BI → **Compras e Reposição** | Tabela de compra (estoque, demanda do lead time, qtd recomendada, valor) + cartões | Sem filtros | Mostrar o que comprar e quanto | Compras e reposição |
| 05 | `print_05_produto.png` | Power BI → clique direito em **Salmão Posta 500g** → Drill-through → **Produto** | Classe CRÍTICO, histórico + previsão, tabela de lotes FEFO, recomendação | Produto: Salmão Posta 500g (todas as lojas) | Mostrar o detalhamento até o lote | Análise individual |
| 06 | `print_06_sql.png` | pgAdmin (ou DBeaver) | À esquerda a árvore de tabelas/views do schema `public`; à direita a consulta `SELECT * FROM vw_kpis_executivos;` ou a consulta 7 com resultado | — | Mostrar banco, views e SQL | Banco de dados |
| 07 | `print_07_python.png` | Terminal na raiz do projeto | Saída de `python python/data_validation.py` terminando em **41/41 checagens OK** (e/ou `demand_forecast.py`) | — | Mostrar execução bem-sucedida | Python |
| 08 | `print_08_github.png` | Página do repositório no GitHub | Pastas (`database`, `python`, `powerbi`, `documentation`, `data`), README visível e lista de tecnologias | Rolar até o topo do README | Mostrar organização do projeto | Estrutura do repositório |

Capturas já incluídas (dashboard HTML complementar, reais):
- `html_dashboard_visao_geral.png`
- `html_dashboard_detalhe_produto.png`
