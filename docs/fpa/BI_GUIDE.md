# Guia de BI e Excel — Retail FP&A

`python data-platform/fpa/cli.py export` gera, em `data-platform/warehouse/fpa_exports/`
(git-ignorado), arquivos que saem **do mesmo `run_id`**. O `export_manifest.json` lista o
SHA-256 de cada um.

## Excel (`fpa_workbook_<run_id>.xlsx`)

| Aba | Conteúdo | Fórmulas |
|---|---|---|
| Readme | run_id, caso, política, aviso de dados sintéticos | — |
| Data | tabela estruturada `tData` (Cenário, Período, Ano, Código, Linha, Valor) | — |
| P&L | DRE YTD actual × budget | `SUMIFS(tData[Valor], …)`; Δ, Δ% com `IF(base=0,"N/A",…)`; coluna de paridade com o motor |
| Actual / Budget / Forecast | KPIs mensais + gráfico de linha | — |
| Inputs | premissas do budget (validação de dados −50% a +100%) | — |
| Variance | desvios YTD | Δ e Δ% em fórmula + paridade |
| PVM | três pontes (receita × budget, lucro bruto × budget, YoY por SKU) + gráfico | checagem `base + Σ efeitos = atual` |
| Profitability | rentabilidade por categoria, escala de cor | MC% em fórmula |
| Campaigns | **simulador em fórmulas** (premissas editáveis em amarelo) + valores do motor + paridade; campanhas observadas | contribuição, ROI, ROAS, break-even |
| Reconciliation | status de fechamento por período | formatação condicional |
| Actions | modelo de plano de ações (lista de status validada) | — |
| Benchmark | razões CVM (caso D, nunca somado com o laboratório) | — |
| KPIs, Checks | resumo e checagens agregadas (`AND` das colunas de paridade) | — |

**O que foi e o que não foi verificado:**

- **Verificado em Python** (`test_exports_workbook_bi_and_pack_from_same_run`): o arquivo abre,
  as 16 abas existem e os SUMIFS da P&L, emulados em pandas sobre a própria tabela `Data`, batem
  com o valor do motor em todas as linhas disponíveis. O PPTX contém o mesmo run_id.
- **NÃO verificado:** o recálculo nativo das fórmulas. O xlsxwriter não grava valores calculados
  e não havia Excel nem LibreOffice na máquina. Ao abrir no Excel, a aba **Checks** mostra
  `VERDADEIRO`/`FALSO`. Isso é pendência de validação manual.
- **Não gerado:** tabelas dinâmicas nativas. Para criar uma: Inserir → Tabela Dinâmica sobre
  `tData`, com Linhas = Codigo, Colunas = Cenario, Valores = Soma de Valor e filtro Ano/Período.
- Proteção de planilha sem senha: é organizacional, não criptográfica.

## Power BI (`bi/`)

- **Tabelas:**
  - fatos `fact_pnl` (case_id, scenario, period, code, amount) e `fact_retail_sales`;
  - dimensões `dim_account`, `dim_case`, `dim_product`, `dim_store`, `dim_date`, `plan_version`;
  - `fact_public_statement_dre` (caso D) e `fact_backtest_by_h`.
  - Cada uma sai em CSV e em Parquet.
- **Relacionamentos (1:N, filtro unidirecional):**
  - `dim_account[code]` → `fact_pnl[code]`;
  - `dim_date[period]` → `fact_pnl[period]` (marque `dim_date` como tabela de datas pela coluna
    `date`);
  - `dim_case[case_id]` → `fact_pnl[case_id]`;
  - `dim_product[product_key]` → `fact_retail_sales[product_key]`;
  - `dim_store[store_key]` → `fact_retail_sales[store_key]`.
- **Medidas** em `bi/measures.dax`: Revenue Net, Gross Revenue, CMV, Gross Profit, Gross Margin %,
  Contribution, Actual/Budget/Forecast, Variance, YTD, WAPE e `Case Guard`. Use `Case Guard` como
  filtro de visual para impedir a soma de casos.
- **Carga** em `bi/load.pq` (Power Query M), com a pasta ajustada.
- **Visuais sugeridos:**
  - cartões com RL, LB, MC e EBITDA e variação vs budget;
  - linha Actual × Budget × Forecast por período;
  - matriz da DRE (dim_account × cenário);
  - cascata (waterfall) com a ponte PVM (CSV da página Variance);
  - segmentação por caso (seleção única).
- **RLS (opcional):** papel por `dim_case[case_id]`.
- **PBIX/PBIP não foram gerados.** Não havia Power BI Desktop para criar nem validar o arquivo.
  O pacote acima é o insumo de importação. Tableau não faz parte desta entrega.

## Pacote executivo

- `management_pack_<run_id>.pptx`: KPIs YTD × budget e outlook, as duas pontes, alertas (como
  hipóteses), metodologia e limitações. Só é gerado com `python-pptx` instalado
  (`requirements-optional.txt`). Ele fica fora do CI porque puxa um `pillow` com vulnerabilidades
  conhecidas em Python 3.10.
- `monthly_report_<run_id>.html`: mesmos números.
- PDF não foi gerado (sem conversor local). Imprima o HTML como PDF pelo navegador.
