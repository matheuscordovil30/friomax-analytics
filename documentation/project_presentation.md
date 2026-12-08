# Apresentação do projeto — FRIOMAX Analytics

## 1. Resumo (5 linhas)
Projeto de BI ponta a ponta para uma distribuidora fictícia de alimentos refrigerados e congelados.
Simulei 24 meses de operação (78 mil vendas, 7,5 mil lotes, 40 produtos, 3 lojas) e construí, em Python e PostgreSQL, a previsão de demanda e a projeção de vencimento por lote (FEFO).
Uma classificação automática (crítico, atenção, saudável, reposição, sem giro) e recomendações de ação alimentam um dashboard interativo em Streamlit com 6 abas.
O gestor vê onde está o capital parado, o que vai vencer e o que comprar, podendo detalhar até o lote.
Todos os dados são fictícios e os cálculos foram validados (41 checagens + conferência cruzada SQL × Python).

## 2. Problema empresarial
Compras sem relação com a demanda geram excesso (capital parado e perdas por vencimento) e ruptura (venda perdida), sem visibilidade de giro.

## 3. Solução desenvolvida
Pipeline reprodutível: simulação coerente → validação → previsão e FEFO → banco relacional com views → dashboard. As regras de negócio (ordem de prioridade da classificação) ficam em SQL, parametrizadas, e geram recomendações textuais a partir dos números.

## 4. Ferramentas
Python (pandas, numpy, psycopg2) · PostgreSQL · SQL avançado · Streamlit + Plotly · HTML/CSS/JS · Git/GitHub.

## 5. Principais indicadores (execução simulada, SEED=42)
Capital em estoque R$ 300 mil · 18,2% saudável · R$ 62,9 mil em risco de vencimento (21%) · 18 itens em reposição (R$ 67,9 mil) · giro −0,3% e receita +4,0% vs. ano anterior · Pescados = 44% do capital.

## 6. Decisões que o dashboard permite
Quais compras suspender · quais lotes precisam de ação comercial agora · o que comprar e quanto · quais produtos descontinuar/liquidar · qual loja concentra mais risco · quais produtos estão crescendo mais rápido do que as compras.

## 7. Competências demonstradas
Modelagem dimensional · SQL (CTEs, window functions, views, FILTER, ROLLUP) · Python analítico e simulação · previsão de demanda simples e explicável · lógica FEFO · design de dashboard e app web (Streamlit) · validação e testes de dados · documentação e versionamento · tradução de problema de negócio em indicadores.

## 8. Texto curto para o LinkedIn
> 🧊 Acabei de publicar meu primeiro projeto de portfólio: **FRIOMAX Analytics** — inteligência de estoque para uma distribuidora (fictícia) de frios e congelados.
>
> O problema: compras desalinhadas com a demanda → produto vencendo, capital parado e falta de itens ao mesmo tempo.
> O que construí: simulação de 24 meses de operação (Python), banco PostgreSQL com views, previsão de demanda + projeção de vencimento por lote em **FEFO**, classificação automática dos produtos e recomendações de ação, tudo alimentando um dashboard interativo em Streamlit com detalhamento até o lote.
>
> Destaque: validei os dados com 41 checagens automáticas e conferi a classificação em SQL contra uma réplica em Python (0 divergências).
>
> 🔗 Dashboard online: https://friomax-analytics-knvrmjf94tqby5npl7nc8z.streamlit.app/
> 🔗 Apresentação: https://matheuscordovil30.github.io/friomax-analytics/
> 🔗 Código e documentação: https://github.com/matheuscordovil30/friomax-analytics
> ⚠️ Dados 100% simulados.
>
> #DataAnalytics #Streamlit #SQL #Python #BusinessIntelligence #PostgreSQL

## 9. Descrição para a seção "Projetos" do LinkedIn
**FRIOMAX Analytics — Inteligência de Estoque, Giro e Prevenção de Perdas.**
Solução de BI ponta a ponta (Python, PostgreSQL, SQL, Streamlit) para uma distribuidora fictícia de alimentos refrigerados e congelados. Inclui simulação coerente de 24 meses de vendas, compras, lotes e perdas; previsão de demanda por produto e loja; projeção de vencimento por lote com FEFO; classificação automática (crítico, atenção, saudável, reposição, sem giro) e recomendações geradas a partir dos cálculos; 12 consultas de negócio, 9 views analíticas e dashboard Streamlit de 6 abas com análise individual do produto até o lote. Dados simulados; metodologia, premissas e limitações documentadas.

## 10. Perguntas de entrevista (com respostas objetivas)
1. **Como você garantiu que os dados simulados fossem coerentes?** Simulei dia a dia: todo estoque vem de uma compra (lote) e sai por venda FEFO ou perda. Validei que `qtd inicial − vendas − perdas = qtd atual` em todas as 120 combinações produto×loja.
2. **O que é FEFO e por que importa?** First Expired, First Out: a demanda consome primeiro o lote que vence antes. Sem isso, o saldo agregado esconde que um lote específico vai vencer.
3. **Como projetou o que será vendido até o vencimento?** Demanda diária prevista (× 0,90) consome os lotes na ordem de validade; o que sobra de um lote no dia do vencimento é a quantidade em risco. A demanda prevista não é "venda garantida".
4. **Como é a previsão?** Nível (média Set–Nov/26) × sazonalidade da categoria (ano anterior) × tendência amortecida (metade da variação anual). É simples e explicável; não fiz backtest — seria o próximo passo (WAPE/viés).
5. **Como evitou classificações contraditórias?** Ordem de prioridade fixa: sem giro > crítico > reposição > atenção > saudável, avaliada em um único `CASE` no SQL.
6. **Por que custo e não preço de venda no estoque?** Capital investido é o custo de aquisição; preço superestimaria o dinheiro parado.
7. **Como verificou os cálculos?** Giro recalculado de forma independente; 41 checagens; classificação SQL comparada com réplica pandas (0 divergências).
8. **Por que parte da lógica em Python e parte em SQL?** FEFO diário é mais natural em Python; as regras de negócio em views são auditáveis e são a única fonte dos indicadores — o app Streamlit apenas lê o snapshot das views, sem duplicar lógica.
9. **Quais as limitações?** Dados simulados, cenários desenhados, previsão sem backtest/promoções, demanda censurada por ruptura, lead time constante.
10. **O que faria a seguir?** Backtest e intervalos de previsão, parâmetros por categoria, transferência entre lojas, atualização incremental e alertas automáticos.
11. **Como o dashboard foi construído?** Esquema estrela (produtos, lojas, calendário → fatos), views no grão produto×loja e lote exportadas para um snapshot JSON; o app Streamlit aplica filtros (loja, categoria, produto), confere os KPIs com `vw_kpis_executivos` e detalha cada produto até o lote.
12. **Como trataria produtos novos ou sem histórico?** Sem base de ano anterior, a variação fica vazia e a previsão usa só o nível recente; sem vendas recentes caem em SEM GIRO.
