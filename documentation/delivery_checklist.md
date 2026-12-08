# Checklist de entrega

Legenda: ✅ **Concluído** (executado e validado) · 🟡 **Pendente**

| # | Item | Status | Evidência / observação |
|---|---|---|---|
| 1 | Dataset gerado e validado | ✅ | `generate_dataset.py` + `data_validation.py`: **41/41 checagens OK** |
| 2 | Banco PostgreSQL estruturado | ✅ | `create_tables.sql` executado em PostgreSQL 16 local (PKs, FKs, CHECKs) |
| 3 | Tabelas preenchidas | ✅ | 11 tabelas carregadas (ex.: 77.975 vendas, 7.475 lotes, 7.528 compras, 470 perdas) |
| 4 | Consultas SQL funcionando | ✅ | As 12 consultas de `analysis_queries.sql` executadas sem erro |
| 5 | Views analíticas criadas | ✅ | 9 views; script reaplicável (idempotente) |
| 6 | Python executando corretamente | ✅ | Todos os scripts executados do zero |
| 7 | Previsão de demanda calculada | ✅ | `demand_forecast.py`; **sem backtest de acurácia** (documentado como limitação) |
| 8 | Dashboard Streamlit publicado | ✅ | Streamlit Community Cloud, lendo `data/dashboard_snapshot.json` (saída das views) |
| 9 | Navegação e detalhamento testados | ✅ | Streamlit: filtros, 6 abas, detalhe produto→lote. HTML complementar testado em Chrome |
| 10 | Documentação criada | ✅ | `documentation/` (regras, dicionário, metodologia, insights, arquitetura, execução, apresentação) |
| 11 | README finalizado | ✅ | Com prints reais do Streamlit e links de demonstração |
| 12 | Repositório público + GitHub Pages | ✅ | Página estática em `docs/` |
| 13 | Revisão de segurança | ✅ | Sem `.env`, senhas ou tokens no histórico Git; apenas `.env.example` com valores de exemplo |
