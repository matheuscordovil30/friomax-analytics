# Checklist de entrega

Legenda: ✅ **Concluído** (executado e validado) · 🟡 **Pendente** · 🖐️ **Depende de execução manual** (não é possível automatizar neste ambiente).

| # | Item | Status | Evidência / observação |
|---|---|---|---|
| 1 | Dataset gerado e validado | ✅ | `generate_dataset.py` + `data_validation.py`: **41/41 checagens OK** |
| 2 | Banco PostgreSQL estruturado | ✅ | `create_tables.sql` executado em PostgreSQL 16 local (PKs, FKs, CHECKs) |
| 3 | Tabelas preenchidas | ✅ | 11 tabelas carregadas (ex.: 77.975 vendas, 7.475 lotes, 7.528 compras, 470 perdas) |
| 4 | Consultas SQL funcionando | ✅ | As 12 consultas de `analysis_queries.sql` executadas sem erro |
| 5 | Views analíticas criadas | ✅ | 9 views; script reaplicável (idempotente) |
| 6 | Python executando corretamente | ✅ | Todos os scripts executados do zero |
| 7 | Previsão de demanda calculada | ✅ | `demand_forecast.py`; **sem backtest de acurácia** (documentado como limitação) |
| 8 | Medidas DAX documentadas | 🟡 | Escritas em `powerbi/medidas_dax.md`, **não executadas no Power BI Desktop** — conferir os valores de teste do guia (seção 6) |
| 9 | Dashboard Power BI construído | 🖐️ | `.pbix` não gerado (app Windows). Guia + DAX + tema prontos (~1 h de montagem) |
| 10 | Navegação e detalhamento testados | 🖐️ | Power BI: manual. **HTML complementar testado** em Chrome (filtros, clique no gráfico, detalhe do produto, 0 erros de console) |
| 11 | Documentação criada | ✅ | `documentation/` (regras, dicionário, metodologia, insights, arquitetura, execução, apresentação) |
| 12 | README finalizado | 🟡 | Completo; as 8 imagens `print_*.png` ainda precisam ser capturadas |
| 13 | Projeto organizado para GitHub | ✅ | Estrutura, `.gitignore`, `.env.example`, `requirements.txt`, MIT; `git push` é manual |
| 14 | Prints capturados | 🖐️ | 2 capturas reais do HTML incluídas; 8 prints do Power BI/SQL/Python/GitHub: seguir `documentation/screenshots/README.md` |
| 15 | Projeto revisado para publicação | ✅ | Revisão automática de links, nomes e credenciais (ver abaixo) |

## Próximos passos manuais (ordem sugerida)
1. Montar o dashboard (`powerbi/dashboard_guide.md`) e conferir os valores de teste (R$ 300.066,43 · R$ 62.916,23 · 18 itens · 6 produtos críticos).
2. Capturar os 8 prints (`documentation/screenshots/README.md`).
3. `git init`, `git add .`, `git commit`, criar repositório no GitHub e `git push`.
4. Publicar o texto do LinkedIn (`documentation/project_presentation.md`).
