# 💹 RetentIQ · Retail FP&A & Commercial Intelligence — planejamento financeiro comercial de varejo, da fonte pública ao fechamento do mês

### Python · pandas · statsmodels · decimal/fractions · SQLite · TypeScript · Express · Zod · Next.js · Recharts · xlsxwriter · Playwright · GitHub Actions

![testes fpa](https://img.shields.io/badge/testes%20FP%26A-108%20passed-0a8a0a)
![vitest](https://img.shields.io/badge/vitest%20workflow%2FRBAC-9%2F9-0a8a0a)
![smoke](https://img.shields.io/badge/smoke%20API-55%2F55-0a8a0a)
![e2e](https://img.shields.io/badge/E2E%20Playwright-4%2F4-0a8a0a)
![casos](https://img.shields.io/badge/casos%20de%20dados-4%20segregados-2a78d6)
![pvm](https://img.shields.io/badge/PVM-exato%20ao%20centavo-2a78d6)
![p95](https://img.shields.io/badge/p95%20snapshots-%E2%89%A4180%20ms-c8742a)
![versão](https://img.shields.io/badge/vers%C3%A3o-v2.3.0-4a5563)

## Status

🟡 **Em desenvolvimento — v2.3.0 (núcleo concluído).** O módulo está implementado e testado
localmente e no CI:
- motor financeiro;
- ingestão real de Olist, CVM e UCI;
- laboratório sintético;
- API com RBAC e workflow;
- 12 páginas web;
- exportações.

**Evidências executadas:**
- 108 testes Python do módulo (dentro da regressão total de 208 passed + 6 skipped);
- 9 testes vitest de workflow e RBAC;
- smoke da API com 4 personas: 55/55;
- E2E pela interface: 4/4;
- CI do PR #2: 7/7 jobs verdes.

**Pendente:**
- recálculo nativo do Excel e PBIX (sem Excel ou Power BI Desktop na máquina);
- conferência CVM × site de RI;
- fontes opcionais M5 e macro;
- um defeito visual num gráfico.

| Área | Estado | Evidência |
|---|---|---|
| Motor financeiro (DRE, PVM, budget, forecast, rentabilidade, viabilidade, fechamento) | ✅ TESTADO | `data-platform/tests/fpa/` |
| Ingestão real: Olist (Kaggle), CVM (DFP/ITR), UCI (legado) | ✅ TESTADO | gates de qualidade publicados, `test_real_data_optional.py` |
| Laboratório sintético com GL, estoque, CAPEX e anomalias | ✅ TESTADO | `test_sources.py`, integração |
| API `/api/fpa/v1` (RBAC, workflow, jobs) | ✅ TESTADO | vitest + [`evidence/api_smoke.json`](evidence/api_smoke.json) |
| Dashboard `/fpa` (12 páginas) | ✅ TESTADO | [`evidence/e2e_results.json`](evidence/e2e_results.json) + 20 screenshots |
| Excel com fórmulas | 🟡 PARCIAL | paridade emulada em Python; recálculo nativo pendente |
| Power BI (CSV/Parquet + DAX + M) | 🟡 PARCIAL | pacote gerado; PBIX não gerado |
| PPTX e HTML executivos | ✅ / opcional | PPTX exige `python-pptx` (ver Limitações) |
| M5 (Walmart) e séries macro | ⏳ PLANEJADO | — |

---

## Descrição / Contexto

**FP&A** (Financial Planning & Analysis) é a disciplina que transforma dados financeiros e
operacionais em orçamento, projeções, diagnóstico de desvios, rentabilidade e decisão. No varejo,
vender mais não significa ganhar mais. Preço, desconto, tributos, frete, comissões, devoluções,
custo dos produtos e despesas mudam o resultado. O FP&A conecta produto, categoria, loja, canal,
campanha e período à DRE gerencial.

Este módulo é um **bounded context** dentro do RetentIQ
([ADR-005](../adr/ADR-005-fpa-bounded-context.md)). Ele não altera o pipeline de churn, a
retenção, a receita SaaS nem a experimentação. Entrega um produto demonstrável de FP&A comercial
em que o usuário:

1. escolhe um caso de dados, um período e uma versão;
2. vê a DRE, o resultado contra o orçamento e a projeção do ano;
3. investiga a causa do desvio (preço, volume, mix, custo unitário, categoria, canal);
4. simula premissas (what-if) e campanhas;
5. salva uma versão de orçamento e a leva por aprovação e trava;
6. concilia e fecha o mês, com ajustes aprovados por outra pessoa;
7. registra ações de business partnering com hipótese, dono, prazo e evidência;
8. compara-se a pares listados na CVM;
9. exporta tudo para Excel, Power BI e apresentação, a partir do mesmo cálculo.

As companhias abertas citadas (Magazine Luiza e Grupo Casas Bahia) aparecem **apenas por meio de
demonstrações financeiras públicas da CVM**. Não há vínculo, parceria nem dado interno de nenhuma
empresa.

---

## 🧭 Origem do Projeto

O módulo nasceu de uma especificação de escopo para estender o RetentIQ a FP&A comercial de
varejo. As regras foram tratadas como inegociáveis:
- dados públicos reais sempre que possível;
- distinção explícita entre dado observado, derivado e sintético;
- um único motor de cálculo;
- nenhuma execução, métrica ou screenshot fabricada.

Decisões que definiram a construção:

1. **Quatro casos de dados, nunca somados.** Nenhuma fonte real tem, sozinha, tudo o que um FP&A
   precisa:
   - O UCI não tem custo.
   - O Olist não tem receita da empresa nem CMV.
   - A CVM não desce a SKU.

   Por isso cada caso mostra o que a sua fonte suporta, e a DRE completa existe num caso
   **sintético rotulado**.
2. **Motor único em Python.** A API e a web nunca recalculam números: leem snapshots imutáveis
   ou disparam jobs do mesmo motor. Excel, BI e PPTX saem do mesmo `run_id`.
3. **Dinheiro em centavos inteiros e cálculo exato.** O PVM usa `Fraction` e fecha por identidade
   algébrica; o arredondamento vira uma linha explícita.
4. **N/A não é zero.** O que a fonte não tem aparece como indisponível com o motivo. Não se
   inventa hierarquia de DRE em dado observado.
5. **Workflow com controles reais:**
   - budget aprovado e travado é imutável (trigger no banco);
   - quem cria não aprova (segregação de funções);
   - quem propõe um ajuste não o aprova;
   - reabertura de período exige motivo;
   - trilha append-only.
6. **Plano em fases com gate de evidência.** Cada fase só fechou com teste executado e evidência
   registrada no checkpoint [`IMPLEMENTATION_STATE.md`](IMPLEMENTATION_STATE.md):

   | Fase | Escopo |
   |---|---|
   | F0 | baseline e ADR |
   | F1 | dados |
   | F2 | DRE |
   | F3 | budget e forecast |
   | F4 | variance e PVM |
   | F5 | campanhas |
   | F6 | fechamento e RBAC |
   | F7 | API e web |
   | F8 | Excel e BI |
   | F9 | hardening |

---

## 🎯 Objetivo

- DRE gerencial com convenção de sinais e percentuais ponderados, conciliada ao centavo com o
  subledger.
- Budget anual driver-based (volume × preço, custos unitários, despesas por driver), bottom-up e
  top-down reconciliados, com versões e workflow draft → submitted → approved → locked.
- Rolling forecast de 18 meses: actual fechado até o corte mais forecast derivado de drivers.
  O modelo de volume é escolhido por validação temporal sem vazamento.
- Variance actual × budget e YoY com favorabilidade e materialidade. PVM exato, com itens novos
  e descontinuados separados e bridge de lucro bruto com efeito de custo unitário.
- Rentabilidade por SKU, categoria, canal e loja, com ABC e rateio de overhead explícito e
  separado.
- Viabilidade de campanhas e business cases (ROI incremental, ROAS, break-even, VPL, TIR,
  payback, sensibilidade), sem alegar causalidade.
- Fechamento gerencial com conciliação GL × subledgers, ajustes balanceados e estados auditados.
- Benchmark público com DFP/ITR da CVM (trimestres derivados e validados, versões preservadas).
- Proveniência por métrica, segregação de casos e moeda explícita em toda a pilha.

---

## 🔬 Linha de Desenvolvimento

- **Controladoria e FP&A:** DRE, CMV por custo vigente, deduções, despesas variáveis × fixas,
  EBITDA/EBIT, reconhecimento por competência, fechamento, materialidade.
- **Análise de desvios:** convenção sequencial de PVM, bridge de margem, decomposição de custo.
- **Planejamento:** árvore de drivers, sazonalidade, reconciliação top-down/bottom-up, cenários.
- **Séries temporais:** naive, seasonal naive, ETS/Holt-Winters, rolling-origin, WAPE/MAE/bias,
  intervalos empíricos com cobertura medida fora da amostra, previsão hierárquica bottom-up.
- **Finanças corporativas:** VPL, TIR por bisseção, payback simples e descontado.
- **Engenharia de dados:** ingestão segura de fontes públicas, data contracts, grãos separados,
  conciliação de entrada e saída, gates de qualidade, warehouse com restrições e triggers.
- **Dados públicos brasileiros:** layout DFP/ITR da CVM (escala, versões, consolidado ×
  individual, trimestre × acumulado), cadastro de companhias, dataset Olist.
- **Engenharia de produto:** RBAC, segregação de funções, máquinas de estado, jobs sem shell,
  idempotência, snapshots imutáveis, dashboards acessíveis, E2E.

---

## 🏗️ Arquitetura

### Sistema

```text
 FONTES
 ├─ UCI Online Retail II ── warehouse legado retentiq.db (somente leitura)          GBP · real
 ├─ Olist (Kaggle) ──────── CLI oficial do Kaggle → ZIP + manifest                  BRL · real
 ├─ CVM DFP/ITR + cadastro  dados.cvm.gov.br → ZIPs + manifest (SHA-256)           BRL · real
 └─ Gerador sintético ───── seed 42 + versão do gerador + gabarito de anomalias      BRL · sintético
        │
        ▼
 sources/  fetch seguro: allowlist de hosts · só https · timeout · retry limitado · escrita atômica
           · SHA-256 · ZIP sem path traversal/bomba · validação de schema · nunca cai p/ fixture sozinho
        │
        ▼
 gates de qualidade por caso (críticos → run "failed_quality", nada é publicado)
        │
        ▼
 warehouse/fpa.db  (case_id em toda tabela · CHECK de identidade · triggers de imutabilidade)
        │
        ▼
 MOTOR (Python)  pnl · variance · planning · forecast · profitability · viability · closing
        │
        ▼
 fpa_run + fact_metric_snapshot  (run_id · dataset_hash · policy_version · code_version · cutoff · moeda)
        │                                   ▲
        ▼                                   │ execFile sem shell · JSON por stdin · zod · timeout
 API Express /api/fpa/v1 ── jobs ───────────┘ (scenario · campaign · import-assumptions · close-recheck)
   JWT + RBAC · workflow (budget · fechamento · ações) · trilha append-only (fpa_state.db)
        │
        ▼
 Next.js /fpa (12 páginas)          reporting: Excel · Power BI (CSV/Parquet + DAX + M) · PPTX · HTML
```

### Modelo de dados (`data-platform/fpa/sql/schema_fpa.sql`)

| Grupo | Tabelas | Observação |
|---|---|---|
| Casos e proveniência | `dim_case`, `dim_source`, `dim_metric_provenance` | origem por métrica: `real_observed`, `derived_real`, `synthetic`, `derived_mixed`, `unavailable` |
| Dimensões | `dim_account` (hierarquia da DRE por template), `dim_product`, `dim_store` | chaves por `case_id` |
| Varejo (laboratório) | `fact_retail_sales` (grão mês × SKU × loja × canal), `fact_opex`, `fact_gl`, `fact_inventory`, `fact_campaign_cost` | CHECK `net = gross − discount − return − tax`; GL com débito/crédito ≥ 0 |
| Olist | `fact_order_item` (grão `order_id + order_item_id`), `fact_order_payment` (grão pedido) | **grãos separados**; pagamento nunca repetido por item |
| CVM | `fact_public_statement` (entidade + escopo + período + conta + versão + data de publicação) | todas as versões preservadas |
| Planejamento | `plan_version`, `fact_plan`, `fact_plan_driver`, `fact_plan_fixed`, `fact_driver_assumption` | triggers: versão aprovada/travada não muda; travada não muda de estado |
| Publicação | `fpa_run`, `fact_metric_snapshot`, `fpa_quality_check` | snapshot publicado não pode ser alterado nem apagado |

Estado do workflow, na API (`apps/api/data/fpa_state.db`):

| Tabela | Uso |
|---|---|
| `budget_versions` | versões criadas na interface; triggers de imutabilidade e de não exclusão |
| `audit_events` | trilha append-only (UPDATE e DELETE bloqueados) |
| `close_runs`, `close_adjustments` | estado do fechamento e ajustes propostos/aprovados |
| `actions`, `action_comments` | ações de business partnering |
| `jobs` | `queued/running/succeeded/failed`, idempotency key |

### Módulos

| Módulo | Função | Teste |
|---|---|---|
| `fpa/money.py` | centavos inteiros, ROUND_HALF_UP, `safe_ratio` (denominador zero → None), `pct_change` sobre \|base\|, `sum_cents` (só nulos → None) | `test_core_finance.py` |
| `fpa/provenance.py` | enum de origens, `combine()` (real + sintético → misto), registro dos 4 casos, `assert_same_case` | `test_core_finance.py` |
| `fpa/pnl.py` | templates `LAB`, `UCI`, `OLIST`; folhas → grupos → subtotais; N/A com motivo; `% da base` ponderado | `test_core_finance.py`, `test_pnl_reconciles_to_subledger_cents` |
| `fpa/variance.py` | `variance_rows` (Δ, Δ%, favorável, material), `pvm` exato, `gross_profit_bridge`, `bridge_sums_exactly` | `test_variance_pvm.py` (34) |
| `fpa/planning.py` | `driver_leaves` (motor único), `build_budget`, `seasonality_weights`, `apply_overrides`, `rolling_forecast_drivers` | `test_forecast_planning.py` |
| `fpa/forecast.py` | modelos, `backtest`, `score`, `champion` (parcimônia), `interval_calibration`, `hierarchical_forecast` | `test_forecast_planning.py` |
| `fpa/profitability.py` | `by_dimension` (contribuição, ABC, deficitários), `allocate` (maior resto), `store_profitability` antes/depois do rateio | `test_property_allocation_preserves_total` |
| `fpa/viability.py` | `npv`, `irr`, `payback`, `simulate_campaign`, `sensitivity`, `business_case`, `experimental_evidence` (usa `experimentation/`) | `test_core_finance.py` |
| `fpa/closing.py` | `lab_close_checks` (C01–C10, ajustes por cima do GL), `olist_reconciliation` (O01–O06) | integração |
| `fpa/sources/fetch.py` | download seguro, `safe_extract`, `SourceManifest` | `test_sources.py` |
| `fpa/sources/uci.py` · `olist.py` · `cvm.py` · `synthetic_retail.py` | adaptadores e gerador | `test_sources.py`, `test_real_data_optional.py` |
| `fpa/warehouse.py` | conexão, carga atômica por caso com conferência de COUNT, snapshots, allowlist de tabelas | integração |
| `fpa/pipeline.py` · `pipeline_real.py` | builds por caso com gates e publicação | `test_pipeline_integration.py` (15) |
| `fpa/jobs.py` | `scenario`, `campaign`, `import_assumptions`, `close_recheck`, com validação rígida | integração |
| `fpa/reporting.py` | workbook, BI, PPTX/HTML, modelo de importação, manifesto de exportação | `test_exports_workbook_bi_and_pack_from_same_run` |
| `fpa/cli.py` | `build`, `fetch`, `export`, `scenario`, `campaign`, `import-assumptions`, `close-recheck` | `test_cli_scenario_via_stdin_*` |
| `apps/api/src/fpa/*` | `rbac.ts`, `workflow.ts` (estados puros), `fpaDb.ts`, `fpaState.ts`, `pythonJobs.ts` | `workflow.test.ts` (9) |
| `apps/api/src/routes/fpa.ts` | rotas `/api/fpa/v1` | `scripts/fpa-smoke.mjs` |
| `apps/web/app/fpa/*`, `components/fpa/*`, `lib/fpa.ts` | shell global, 12 páginas, tabela ordenável/paginada, waterfall, estados | `tests/e2e/fpa/fpa-flow.spec.ts` |

---

## 📦 Dados públicos e casos

| Caso | `case_id` | Origem | Moeda | Período | Licença | O que fica N/A |
|---|---|---|---|---|---|---|
| A — UCI Online Retail II | `uci_gbp` | real observado | GBP | 2009-12 → 2011-12 | CC BY 4.0 | CMV, tributos, lojas, canais, campanhas, budget |
| B — Olist Brazilian E-Commerce | `olist_brl` | real observado | BRL | compras 2016-09 → 2018-10 | CC BY-NC-SA 4.0 | receita líquida da Olist, CMV, canal, loja, budget |
| C — Varejo omnichannel de laboratório | `lab_omni_brl` | **sintético** | BRL | actual 2023-11 → 2026-10; budget 2026/2027; forecast até 2028-04 | gerado pelo projeto | — |
| D — CVM DFP/ITR | `cvm_public_brl` | real público | BRL | DFP 2021–2025, ITR 2022–2026 | ODbL | SKU, loja, canal, campanha |

Os brutos ficam em `data-platform/datasets/raw/fpa/` (fora do Git). O repositório só versiona
scripts, manifestos e resultados agregados.

### Caso A — UCI

- **Entrada:** `fact_sales` (793.609 linhas) e `fact_sales_cancelled` (18.688) do warehouse legado,
  lidos sem alterar a política de limpeza do ETL.
- **Uma linha de nota não é um pedido.** A receita de transações líquida de estornos não é receita
  contábil após tributos.
- **Conciliação real:** bruta GBP 17.685.460,62 contra 17.685.460,64 do README. A diferença de
  **−2 centavos** vem do arredondamento linha a linha dos valores `REAL` do legado; a tolerância
  declarada é de 100 centavos.
- **Mês incompleto:** dez/2011 (dados até 09/12) fica fora do forecast.

### Caso B — Olist

- **Arquivos com schema validado:** orders, order_items, order_payments, customers, products,
  sellers e category_translation. Se faltar uma coluna obrigatória, o build falha.
- **Contagens reais:** 99.441 pedidos, 112.650 itens, 103.886 linhas de pagamento. O ETL não teve
  perda (entrada = saída).
- **Grãos:**
  - item = `order_id + order_item_id`, com cada linha contando como 1 unidade (inferência
    documentada);
  - pagamento agregado por pedido antes de qualquer cruzamento;
  - rateio item a item só pela política explícita: pro rata de `price + freight`, maior resto,
    soma exata conferida no gate O07.
- **`price` e `freight_value` são valores informados no marketplace:** não são custo do produto nem
  despesa de frete. GMV não é receita líquida. `seller_id` é vendedor, não loja.
- **Status agrupados:** entregue 96.478 · em trânsito 1.729 · cancelado 625 · indisponível 609.
  Cancelado não implica estorno comprovado.
- **Lead time** é calculado só para pedidos entregues. A data de entrega nunca é usada como
  feature no momento da compra.
- **Mês incompleto:** menos de 80% dos dias com compra (há meses no início de 2016, dez/2016 e
  set–out/2018; nenhuma compra em nov/2016). O forecast usa a maior sequência contígua de meses
  completos.
- **Atribuição temporal:** mês da compra.

### Caso C — Laboratório sintético

Empresa fictícia "Varejo Lab", gerada de forma determinística (`synthetic-retail-1.0.0`, seed 42):
- **8 categorias** (Smartphones, Informática, TV e Vídeo, Eletroportáteis, Móveis, Utilidades
  Domésticas, Beleza, Brinquedos), cada uma com preço base, razão de custo, alíquota simplificada,
  taxa de devolução e força de sazonalidade próprias;
- **SKUs** com lançamentos (~10%) e descontinuações (~6%) ao longo do histórico;
- **lojas físicas** com fator de porte, mais um **CD de e-commerce**;
- **3 canais:** loja física, e-commerce 1P e marketplace externo (com comissão);
- **demanda** Poisson com sazonalidade mensal, crescimento orgânico e uplift de campanha;
- **campanhas:** Dia das Mães, Black Friday e Natal, com desconto adicional e mídia;
- **custo unitário** com vigência anual (SCD) e inflação;
- **despesas variáveis por canal:** meios de pagamento, frete e comissões;
- **5 centros de custo** de OPEX fixo, **CAPEX** com depreciação linear;
- **estoque** com roll-forward (abertura + compras − vendas − quebras = fechamento);
- **GL** em partidas dobradas gerado a partir dos subledgers.

Perfis:

| Perfil | SKUs | Lojas físicas | Linhas de vendas | Uso |
|---|---|---|---|---|
| `small` | 24 | 3 | ~3,3 mil | CI e testes |
| `medium` | 200 | 6 | 44.480 | banco padrão e demo |
| `large` | 600 | 40 | até ~0,9 mi | implementado, **não executado** nesta entrega |

**Anomalias injetadas** (gabarito no snapshot `quality` e na página 11):

| ID | Tipo | Período | Escopo | Sinal esperado |
|---|---|---|---|---|
| AN-01 | choque de custo | desde 2026-03 | Smartphones, +12% no custo unitário | queda de margem bruta vs budget em Smartphones |
| AN-02 | ruptura | 2026-06 | uma loja, TV e Vídeo | vendas zeradas no mês |
| AN-03 | desconto mal precificado | 2026-09 | Eletroportáteis, 25% (normal 3%) | efeito preço negativo no PVM do mês |
| AN-04 | estouro de OPEX | 2026-09 | marketing institucional | desvio desfavorável material de OPEX |
| AN-05 | lançamento duplicado no GL | 2026-08 | lançamento de receita | conciliação vendas × GL falha (crítica) |

**Identidades exatas por linha:** líquida = bruta − descontos − devoluções − tributos;
CMV = (qtd − devolução) × custo vigente. Todo lançamento do GL é balanceado.

### Caso D — CVM

- **Companhias resolvidas pelo cadastro oficial:** o termo de busca precisa casar com exatamente
  uma companhia ativa, senão é erro.
  - Magazine Luiza S.A.: CD_CVM 22470, CNPJ 47.960.950/0001-21;
  - Grupo Casas Bahia S.A.: CD_CVM 6505, que consta **em recuperação judicial**.
- **Arquivos:** 5 DFP + 5 ITR + cadastro, 11 ao todo, com SHA-256 no manifesto. São 11.122 linhas
  consolidadas, todas na escala `MIL` e em BRL.
- **Regras de leitura:**
  - só demonstrações consolidadas e `ORDEM_EXERC = ÚLTIMO`;
  - escala aplicada; uma escala desconhecida é erro;
  - todas as versões guardadas com `DT_RECEB`;
  - a visão padrão usa a última versão, e a visão as-of usa a versão entregue até a data.
- **Trimestres:**
  - linha 3M do ITR;
  - diferença entre acumulados quando só há acumulado;
  - **Q4 = DFP anual − 9M** e somente para contas de fluxo (DRE/DFC), nunca para balanço.
- **Reapresentações detectadas,** por exemplo o ITR 3T23 da Magalu na versão 3.

---

## ⚙️ Funcionamento

1. **Ingestão.**
   - `cli.py fetch --source cvm` baixa os ZIPs e o cadastro. É idempotente: só rebaixa se o
     SHA-256 mudar.
   - `cli.py fetch --source olist` usa a CLI oficial do Kaggle com a credencial do próprio usuário,
     nunca registrada em log. Sem credencial, o caminho é importar o ZIP manualmente.
2. **Build por caso** (`cli.py build --case lab|uci|olist|cvm|all`):
   - abre um `fpa_run`;
   - roda os gates de qualidade; se um gate crítico falhar, o run vira `failed_quality` e nada é
     publicado;
   - carrega os fatos de forma atômica;
   - calcula com o motor;
   - grava snapshots imutáveis e marca o run como `published`.
3. **Leitura.** A API serve o snapshot publicado mais recente por caso e chave (`meta`, `overview`,
   `pnl`, `budget`, `forecast`, `variance`, `profitability`, `campaigns`, `closing`, `alerts`,
   `quality`, `statements`, `benchmark`, `projection`), com cabeçalho `X-FPA-Run-Id`.
4. **Cálculo sob demanda.** What-if, simulação de campanha, importação de premissas `.xlsx` e
   rechecagem de fechamento disparam o CLI Python:
   - `execFile` com argumentos fixos, sem shell;
   - payload validado por zod e enviado por stdin;
   - timeout de 180 s, no máximo 2 jobs simultâneos, idempotency key opcional;
   - registro em `jobs`.
5. **Workflow:**
   - **budget:** draft → submitted → approved → locked;
   - **fechamento:** open → validating → reconciled → closed, com reabertura;
   - **ações:** aberta → em andamento → concluída/cancelada.
6. **Exportação.** `cli.py export` gera workbook, pacote de BI, PPTX (opcional), HTML e modelo de
   importação, com `export_manifest.json` (SHA-256 de cada arquivo).

**Fluxo ponta a ponta do fechamento** (executado no E2E):

```text
analista valida ago/2026 ──► C02 e C03 falham (GL ≠ subledger: lançamento duplicado AN-05)
      │
      ▼
motor detecta lançamentos com o mesmo conjunto de linhas no período e propõe o estorno balanceado
      │
      ▼
analista propõe o ajuste (5 linhas, débito = crédito) ──► controller aprova (autor ≠ aprovador)
      │
      ▼
revalidação aplica os ajustes aprovados por cima do GL (sem editá-lo) ──► reconciled
      │
      ▼
controller fecha ──► closed ──► reabertura só com motivo ≥ 10 caracteres ──► trilha append-only
```

**Fluxo ponta a ponta do budget** (executado no E2E):

```text
analista: what-if +5% preço sobre FY2027-B1 ──► "Salvar como draft" (resultado do motor guardado)
gestor: submete ──► controller: aprova (criador não pode) ──► trava (imutável por trigger)
```

---

## 📐 Regras financeiras

Política completa e versionada (`fpa-policy-1.0`) em [`FINANCIAL_POLICY.md`](FINANCIAL_POLICY.md).

### Dinheiro e nulos

- Valores persistidos em **centavos inteiros**, com arredondamento **ROUND_HALF_UP**.
- Cálculos exatos em `Decimal`/`Fraction`.
- Denominador zero ou ausente → **N/A**, nunca zero. Nulo nunca vira zero.
- Percentuais **ponderados** (razão das somas).
- Moeda por caso, **sem conversão de câmbio**.

### DRE do laboratório (convenção com sinal: receitas +, custos −)

```text
Receita bruta (RB)
(−) Deduções: descontos comerciais · devoluções · tributos sobre vendas (simplificado)
= Receita líquida (RL)
(−) CMV (custo vigente × unidades líquidas de devolução)
= Lucro bruto (LB)
(−) Despesas variáveis: frete · meios de pagamento · comissões (vendedores e marketplace)
= Margem de contribuição (MC)
(−) Despesas fixas: ocupação · pessoal de lojas · CD · TI · pessoal adm · serviços · marketing · mídia
= EBITDA gerencial
(−) Depreciação e amortização (CAPEX linear)
= EBIT
(±) Resultado financeiro (simplificado: −dívida líquida sintética × 1,05% a.m.)
= LAIR
(−) IR/CSLL (34% do LAIR mensal positivo; simplificação didática)
= Resultado líquido
```

Com valores assinados, **Δ = actual − base > 0 é favorável em qualquer linha** (um custo menor
que o orçado gera Δ positivo). Δ% = Δ / |base|, que fica N/A com base zero.

**Templates próprios para dado observado:**
- **UCI:** receita bruta de transações, cancelamentos, receita líquida de estornos; CMV, despesas
  e EBITDA ficam N/A.
- **Olist:** GMV, frete informado, GMV + frete; receita líquida da Olist e CMV ficam N/A.

### PVM — preço, volume e mix (convenção sequencial)

```text
Q0 = Σq0   Q1 = Σq1   mix0_i = q0_i/Q0   mix1_i = q1_i/Q1   p = valor/quantidade
Volume = (Q1 − Q0) · Σ mix0_i · p0_i
Mix    = Q1 · Σ (mix1_i − mix0_i) · p0_i
Preço  = Q1 · Σ mix1_i · (p1_i − p0_i)
Δ (comparáveis) = Volume + Mix + Preço         ← identidade verificada por assert, em Fraction
ΔR total = Volume + Mix + Preço + Novos + Descontinuados + Valor sem quantidade + Arredondamento
```

- Itens novos (q0 = 0), descontinuados (q1 = 0) e com valor sem quantidade têm linhas próprias.
- Quantidade negativa é excluída e listada, nunca zerada.
- **Golden cases da especificação, exatos em centavos:**

  | Base | Atual | Volume | Mix | Preço | Δ |
  |---|---|---|---|---|---|
  | A 60×10 + B 40×20 = 1.400 | A 50×11 + B 70×19 = 1.880 | +280 | +220 | −20 | 480 |
  | A 60×10 + B 40×20 = 1.400 | A 40×11 + B 80×19 = 1.960 | +280 | +320 | −40 | 560 |

- **Bridge de lucro bruto:** o custo C = Σq·c é decomposto com a mesma fórmula, e o efeito
  "preço" do custo é o **efeito de custo unitário**.

  ```text
  ΔLB = (Vol_R − Vol_C) + (Mix_R − Mix_C) + Preço_R − CustoUnit_C + novos + descontinuados + … + arredondamento
  ```

- **Grão declarado:**
  - categoria × canal (actual × budget, o grão do plano);
  - SKU (YoY do laboratório);
  - stock code (UCI);
  - produto e categoria (Olist).

  Bridges de grãos diferentes nunca são somados.

### Budget por drivers

**Grão do plano:**
- mês × categoria × canal: unidades, preço bruto médio, taxas de desconto, devolução, tributo,
  frete, meios de pagamento e comissão, custo por unidade;
- mês × folha da DRE: fixos e D&A.

**Árvore de drivers:**

```text
bruta = unidades × preço
descontos = bruta × taxa
devoluções = (bruta − desc) × taxa
tributos = (bruta − desc − dev) × alíquota
CMV = unidades × custo unitário
frete e comissões sobre (bruta − desc)
meios de pagamento sobre a bruta
```

**Bottom-up:**
- volume do mesmo mês do último ano × (1 + crescimento), com override por categoria;
- preço e custo médios dos 12 meses anteriores × reajuste;
- taxas dos 12 meses anteriores;
- fixos do mesmo mês × inflação;
- D&A do cronograma de CAPEX.

**Top-down:** RL dos 12 meses anteriores × (1 + meta), distribuída por pesos de sazonalidade que
somam exatamente 1. A reconciliação é reportada (gap) ou aplicada (`scale_units`, que escala as
unidades até o alvo).

**Versões geradas pelo motor:**
- `FY2026-B1`: preparado com dados até 2025-09, aprovado e **travado**;
- `FY2027-B1`: preparado com dados até 2026-09, em **draft**.

Premissas registradas com autor, fonte e justificativa em `fact_driver_assumption`.

### Forecast

**Modelos:**

| Modelo | Regra |
|---|---|
| naive | último valor |
| seasonal naive | mesmo mês do ano anterior; exige 12 observações |
| ETS/Holt-Winters | tendência aditiva amortecida + sazonalidade aditiva; exige 24 observações |

ML não é usado: são ~36 pontos por série, e a decisão está no [model card](MODEL_CARD.md).

**Validação:**
- **Rolling origin:** em cada origem t, o ajuste usa só y[:t].
  - Laboratório: treino mínimo de 24 meses e horizontes 1–6.
  - UCI e Olist: treino mínimo de 12 meses e horizontes 1–3.
- **Métricas:** WAPE = Σ\|real − prev\| / Σ\|real\|, bias = Σ(prev − real) / Σ\|real\| e MAE. Todas
  ficam N/A com denominador zero; MAPE não é usado.
- **Campeão:** menor WAPE fora da amostra. Um modelo mais simples dentro de 0,5 p.p. vence.
- **Intervalos:** quantis 10–90% da razão real/previsto por horizonte, estimados na 1ª metade das
  origens. A cobertura é **medida na 2ª metade**.
- **Hierarquia:** séries folha (categoria × canal), total pela soma.

**Rolling forecast financeiro (18 meses):**
- unidades do campeão;
- preço e taxas dos últimos 3 meses fechados, com reajuste em janeiro;
- fixos do mesmo mês × inflação.

**Outlook do ano** = actual até o corte + forecast.

### Rentabilidade e rateio

- **Contribuição** = RL − CMV − despesas variáveis atribuíveis.
- **ABC:** 80% e 95% da contribuição positiva acumulada; contribuição ≤ 0 é "deficitário".
- Fixos de loja são atribuídos diretamente. O **overhead central não é rateado na visão padrão**.
- A visão "após rateio" é separada: driver = RL, maior resto, soma alocada = total (teste
  property-based).

### Viabilidade e campanhas

| Métrica | Regra |
|---|---|
| Contribuição unitária | preço × (1 − desc) × (1 − dev) × (1 − tributo) − preço × (1 − desc) × variável − custo × (1 − dev) |
| ROI incremental | (contribuição incremental antes do investimento − investimento) / investimento; só com investimento > 0 |
| ROAS | receita da campanha / mídia (**métrica de receita, não de lucro**) |
| Break-even | (investimento + perda de margem nas vendas que já ocorreriam) / contribuição unitária da campanha; contribuição ≤ 0 → "inviável" |
| Canibalização e limite de estoque | reduzem o incremento |
| VPL / TIR / payback | VPL = Σ FCF_t/(1+r)^t; TIR por bisseção só com troca de sinal; payback simples e descontado |

- **Uplift é premissa.** O "uplift ingênuo" das campanhas históricas (contra meses vizinhos) é
  rotulado como **associação**.
- Evidência causal só com A/B randomizado. O exemplo usa `experimentation/` com dados sintéticos
  rotulados.

### Fechamento (laboratório)

| ID | Checagem | Severidade |
|---|---|---|
| C01 | GL em partidas dobradas (débito = crédito por lançamento) | crítica |
| C02 | Receita bruta: subledger de vendas × GL (3.1.01) | crítica |
| C03 | Deduções (desconto + devolução + tributo): subledger × GL | crítica |
| C04 | CMV: subledger × GL (3.2.01) | crítica |
| C05 | OPEX: subledger por centro de custo × GL (5.x) | crítica |
| C06 | Identidade por linha: líquida = bruta − deduções | crítica |
| C07 | Estoque: inicial + entradas − saídas − quebras = final | crítica |
| C08 | Estoque sem saldo negativo | crítica |
| C09 | Unidades vendidas líquidas: vendas × movimentação de estoque | crítica |
| C10 | Quebra de estoque abaixo da materialidade (R$ 5.000) | alerta |

- Uma falha crítica bloqueia o fechamento.
- Ajustes são lançamentos balanceados aplicados **por cima** do GL, nunca editando o original.

**Olist:**

| ID | Checagem |
|---|---|
| O01 | chave do item única |
| O02 | itens sem pedido |
| O03 | pagamentos sem pedido |
| O04 | pagamento × (itens + frete) por pedido (informativo; não força igualdade) |
| O05 | pedidos com itens e sem pagamento |
| O06 | pedidos com pagamento e sem itens |

---

## 🔐 Segurança, RBAC e workflow

### Papéis (personas fictícias)

| Papel | E-mail | Permissões |
|---|---|---|
| `viewer` | `viewer@retentiq.dev` | ler |
| `fpa_analyst` | `analista@retentiq.dev` | ler, what-if, criar/editar draft, submeter, preparar fechamento (validar, propor ajuste), ações, comentar |
| `commercial_manager` | `gestor@retentiq.dev` | ler, what-if, submeter, ações, comentar |
| `controller` | `controller@retentiq.dev` | ler, aprovar/rejeitar/travar budget, aprovar ajustes, fechar e reabrir período, ações, comentar |
| `admin` | admin demo existente | todas |

A senha das personas vem de `FPA_DEMO_PASSWORD` no `.env` local.

### Controles

- O papel vai no JWT. Tokens antigos sem papel caem para `viewer`.
- **Segregação de funções:** o autor não aprova, rejeita nem trava a própria versão; quem propõe
  um ajuste não o aprova.
- Concluir uma ação exige evidência. Reabrir um período exige motivo com no mínimo 10 caracteres.
- Validação zod `strict` em todos os payloads. Chaves desconhecidas, tipos errados e valores fora
  da faixa são rejeitados.
- Overrides permitidos no what-if:

  | Override | Faixa |
  |---|---|
  | `volume_change` | −50% a +100% |
  | `price_change` | ±50% |
  | `cost_change` | ±50% |
  | `discount_rate_delta` | −20 a +30 p.p. |
  | `opex_change` | ±50% |
  | `volume_growth_by_category` | só categorias existentes |

- Identificadores validados por regex (versão, conta contábil, período). Consultas SQL são sempre
  parametrizadas, e nomes de tabela passam por allowlist.
- Limite de JSON de 100 kB (2 MB só na importação de premissas). O rate limit é configurável
  (`RATE_LIMIT_PER_MIN`, padrão 120).
- Download de exportação só de arquivos listados no manifesto: `?path=../../.env` dá 404.
- Stack trace do motor não chega ao cliente. Mensagens de validação (exit 3) chegam.
- Credenciais nunca vão para o código nem para logs. O token Kaggle é lido do ambiente ou do
  arquivo do usuário.

---

## 🌐 API (`/api/fpa/v1`)

Todas as rotas exigem `Authorization: Bearer <JWT>`. Contrato completo em [`API.md`](API.md).

**Leitura (permissão `read`):**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/me` | e-mail e papel |
| GET | `/cases` | casos com o último run publicado, selo, período, corte, limitações, dimensões disponíveis |
| GET | `/:caseId/snapshots/:key` | payload do snapshot publicado (chave em allowlist) |
| GET | `/:caseId/runs` | histórico de runs + gates de qualidade |
| GET | `/:caseId/sources` | manifesto das fontes e proveniência por métrica |
| GET | `/jobs/:id` | status de um job |
| GET | `/exports` · `/exports/file?path=` | manifesto e download, só de arquivos listados |

**Cálculo sob demanda:**

| Método | Rota | Permissão |
|---|---|---|
| POST | `/lab_omni_brl/scenarios` (`{base_version, overrides}`) | `scenario:run` |
| POST | `/campaign-simulations` (`{inputs}`) | `scenario:run` |
| POST | `/lab_omni_brl/budgets/import` (`{filename: *.xlsx, content_base64}`) | `budget:edit` |

**Budget:**

| Método | Rota | Permissão / transição |
|---|---|---|
| GET | `/lab_omni_brl/budgets` · `/budgets/:id` | `read` (versões do motor + workflow; trilha) |
| POST | `/lab_omni_brl/budgets` | `budget:edit` → draft (roda o cenário e guarda o resultado) |
| PATCH | `/lab_omni_brl/budgets/:id` | `budget:edit`, só em draft |
| POST | `…/:id/submit` | `budget:submit` · draft → submitted |
| POST | `…/:id/approve` · `…/:id/reject` | `budget:approve` · submitted → approved/rejected (rejeição com motivo) |
| POST | `…/:id/lock` | `budget:approve` · approved → locked |

**Fechamento:**

| Método | Rota | Permissão |
|---|---|---|
| GET | `/lab_omni_brl/close-runs` · `/close-runs/:period` | `read` |
| POST | `…/:period/adjustments` (linhas balanceadas) | `close:prepare` |
| POST | `…/:period/adjustments/:id/approve` \| `reject` | `close:approve` (autor ≠ aprovador) |
| POST | `…/:period/validate` | `close:prepare` (job `close-recheck`) |
| POST | `…/:period/close` · `…/:period/reopen` | `close:approve` · `close:reopen` |

**Ações:**

| Método | Rota | Permissão |
|---|---|---|
| GET / POST | `/:caseId/actions` | `read` / `actions:write` |
| PATCH | `/:caseId/actions/:id` | `actions:write` |
| GET / POST | `/:caseId/actions/:id/comments` | `read` / `comment` |

**Códigos de resposta:** 400 payload inválido · 401 sem token · 403 papel ou segregação de funções
· 404 inexistente ou N/A no caso · 409 transição inválida · 422 rejeitado pelo motor · 429 fila
cheia · 503 `fpa.db` não gerado.

---

## 📈 Dashboard (`/fpa`)

O cabeçalho global mostra:
- seletor de caso, moeda, período e corte do actual;
- `run_id`, versão da política e do código;
- selo de origem: **SINTÉTICO**, **REAL — OBSERVADO**, **REAL — PÚBLICO (CVM)** ou **FIXTURE**;
- limitações do caso (expansível);
- usuário e papel.

Os casos sintéticos têm uma faixa permanente "DADOS SINTÉTICOS — empresa fictícia".

| # | Página | Conteúdo |
|---|---|---|
| 1 | Overview | KPIs YTD × budget (RL, LB, MC, EBITDA, EBIT, LL) com margens; linha actual × budget × forecast; alertas como hipóteses com "criar ação"; maiores desvios; status de fechamento; tour de demonstração. Casos observados: totais, série mensal com meses incompletos destacados, mix de status |
| 2 | DRE | hierarquia expansível com % da base, Δ e Δ% coloridos por favorabilidade; visões YTD, outlook do ano e mês; drill-down por categoria e canal; DRE pública CVM por entidade e exercício |
| 3 | Budget | versões do motor e do workflow; what-if (volume, preço, custo, desconto, OPEX); salvar como draft; submeter, aprovar, rejeitar e travar conforme o papel; trilha; importação `.xlsx` com pré-visualização e erros por linha; reconciliação top-down × bottom-up |
| 4 | Forecast | histórico + previsão + banda; KPIs de WAPE, viés e campeões; WAPE por horizonte e modelo; tabela das séries com cobertura da banda; outlook × budget |
| 5 | Variance/PVM | waterfall da receita (budget → actual), do lucro bruto (com custo unitário) e YoY por SKU; PVM mensal; desvios por linha com materialidade; Δ de margem por categoria; pontes YoY de UCI e Olist |
| 6 | Rentabilidade | por categoria e canal com ABC; scatter volume × MC por SKU; lojas antes e depois do rateio; SKUs com maior e menor contribuição; Olist por categoria, UF, vendedor e meio de pagamento; UCI por país e produto |
| 7 | Campanhas | simulador com preset por categoria; KPIs (lucro incremental, ROI, ROAS, break-even); matriz de sensibilidade uplift × desconto; campanhas históricas (associação); A/B sintético; business case VPL/TIR/payback |
| 8 | Fechamento | períodos com status do motor e do workflow; validar, fechar e reabrir; checagens; evidência e proposta de ajuste; aprovação de ajustes; trilha. Olist: conciliação por grão |
| 9 | Ações | criar ação (KPI, hipótese, dono, prazo, impacto); transições de status; evidência obrigatória para concluir; comentários; histórico |
| 10 | Benchmark CVM | barras por exercício (margem bruta, EBIT, líquida, EBITDA calculado) Magalu × Casas Bahia; tabela de razões; projeção autoral de cenários; reapresentações |
| 11 | Qualidade e fontes | gates do último run; manifesto das fontes; proveniência por métrica; gabarito das anomalias; conciliação UCI; trimestres × anual da CVM; histórico de runs |
| 12 | Exportações | manifesto com SHA-256, tamanho e descrição; download autenticado |

Recursos de UX:
- tabelas ordenáveis e paginadas;
- estados de carregando, vazio, erro e N/A;
- glossário em tooltips (RL, LB, MC, EBITDA, PVM, WAPE, GMV, ROAS);
- layout responsivo;
- navegação com `aria-current` e rótulos acessíveis.

---

## 📤 Exportações (`cli.py export`)

**Workbook Excel** (`fpa_workbook_<run_id>.xlsx`, xlsxwriter):

| Aba | Conteúdo |
|---|---|
| Readme | run_id, caso, política, aviso de dados sintéticos |
| Data | tabela estruturada `tData` (Cenário, Período, Ano, Código, Linha, Valor) |
| P&L | YTD actual × budget com `SUMIFS(tData[Valor], …)`, Δ, Δ% com N/A, favorabilidade, valor do motor e paridade |
| Actual / Budget / Forecast | KPIs mensais + gráfico |
| Inputs | premissas com validação de dados (−50% a +100%) |
| Variance | Δ e Δ% em fórmula + paridade |
| PVM | três pontes + checagem `base + Σ efeitos = atual` + gráficos |
| Profitability | escala de cor + MC% em fórmula |
| Campaigns | simulador inteiro em fórmulas (premissas amarelas editáveis) + valores do motor + paridade; campanhas observadas |
| Reconciliation | status de fechamento com formatação condicional |
| Actions | modelo de plano com lista validada de status |
| Benchmark | razões CVM (caso D, isolado) |
| KPIs | resumo |
| Checks | `AND` das colunas de paridade |

**Outros arquivos:**
- **Power BI** (`bi/`):
  - star schema em CSV e Parquet: `fact_pnl`, `fact_retail_sales`, `dim_account`, `dim_case`,
    `dim_product`, `dim_store`, `dim_date`, `plan_version`, `fact_public_statement_dre`,
    `fact_backtest_by_h`;
  - `measures.dax` com Revenue Net, Gross Profit, Gross Margin %, Contribution,
    Actual/Budget/Forecast, Variance, YTD, WAPE e Case Guard;
  - `load.pq` (Power Query M).
- **Pacote executivo:** PPTX (opcional) e HTML com KPIs, as duas pontes, alertas, metodologia e
  limitações.
- **Modelo de importação de premissas** (`budget_import_template.xlsx`).

Guia de relacionamentos e visuais em [`BI_GUIDE.md`](BI_GUIDE.md).

---

## 🧠 Verificação / Modelagem

| Camada | O que prova | Resultado |
|---|---|---|
| PVM golden | casos manuais independentes da especificação | Δ 480 e Δ 560 exatos em centavos |
| PVM property-based | 25 sementes com novos, descontinuados e valor sem quantidade | o bridge sempre fecha; arredondamento ≤ 3 centavos e explícito |
| Bridge de margem | efeito de custo unitário com cálculo manual | −R$ 50,00 esperado = obtido |
| DRE × subledger | bruta, líquida e CMV do laboratório | iguais ao centavo |
| Drivers | árvore de drivers com caso manual | RL 684,00 e LB 184,00 exatos |
| Top-down | `scale_units` | RL no alvo (resíduo < 0,1%); pesos somam 1 |
| Forecast sem vazamento | alterar o futuro não muda previsões anteriores | passa |
| Seleção de modelo | série sazonal → sazonal/ETS; série plana → naive | passa |
| Imutabilidade | UPDATE/DELETE em budget travado e snapshot publicado | rejeitados |
| Segregação de casos | fatos com um único `case_id`; moedas por caso | passa |
| Segurança dos jobs | injeção SQL, chaves extras, booleanos, faixas, contas malformadas | rejeitados |
| Ingestão | ZIP traversal, host fora da allowlist, http, escala desconhecida, schema divergente, ambiguidade no cadastro | rejeitados |
| CVM | soma dos trimestres = DFP; as-of antes da reapresentação usa a versão antiga | passa (sintético e dado real) |
| Olist real | contagens, chaves críticas, rateio exato | passa |
| UCI real | conciliação com a baseline | −2 centavos (tolerância 100) |
| Excel | 16 abas; SUMIFS emulados em pandas sobre `tData` = motor | passa (recálculo nativo pendente) |
| API | 4 personas, RBAC, SoD, workflow completo | 55/55 |
| Interface | budget e fechamento pela tela, casos reais | 4/4 |

**Não verificado nesta revisão:**
- recálculo nativo do Excel;
- PBIX e PDF;
- conferência CVM × site de RI;
- perfil `large`;
- M5 e macro.

---

## 🧪 Desenvolvimento Experimental

```text
F0 baseline (100 passed) → ADR-005 → F1 ingestão real → F2–F6 motor + golden tests
→ F7 API (smoke) + web → E2E → F8 exportações → F9 docs → regressão (208 passed) → CI 7/7
```

**Achados reais (não plantados):**

| Bug / hipótese | O que foi testado | Causa real | Correção |
|---|---|---|---|
| PVM perdia valor | property-based (falhou em 8 de 25 sementes) | item com quantidade 0 e valor ≠ 0 não caía em nenhum efeito | linha "Valor sem quantidade" |
| Margem bruta negativa | smoke do gerador | custo aplicado sobre preço bruto, antes de tributos e descontos | custo sobre preço líquido + recalibração |
| GL desbalanceado | checagem de partidas dobradas | a anomalia duplicava só 2 linhas do lançamento | duplica o lançamento inteiro (erro aparece só na conciliação) |
| Jan/2017 do Olist "incompleto" | inspeção do snapshot | regra por volume (é rampa de crescimento) | regra por cobertura de dias |
| Warehouse UCI sem auditoria | build UCI | banco local anterior à v2.2.0, sem `etl_load_audit` | leitura opcional |
| Crash nativo da API | benchmark de latência | Node 24 + better-sqlite3 11.10 finalizando statements no GC (`RemoveEnvironmentCleanupHook`) | cache de statements + cache de payload por `run_id` |
| Benchmark medindo 429 | tamanho das respostas | rate limit de 120 req/min | aguarda a janela; falha em qualquer status ≠ 200 |
| Falso positivo no E2E | teste de fechamento | "pode fechar" casava por substring com outro parágrafo | asserção com texto exato |
| Corrida no E2E | aprovação em laço | a tabela re-renderizava entre a contagem e o clique | espera a contagem diminuir |
| Estado herdado no E2E | 1ª validação já "reconciled" | exclusão do banco de estado falhou em silêncio (arquivo travado) | arquivo de estado novo por execução |
| pillow vulnerável | pip-audit no CI | `python-pptx` puxa o pillow 12.3.0; a correção (13.0) exige Python ≥ 3.11 | `python-pptx` em `requirements-optional.txt`; sem ele, o export gera HTML |

---

## 🛠️ Tecnologias

| Categoria | Tecnologia |
|---|---|
| **Linguagens** | Python 3.10, TypeScript, SQL |
| **Cálculo** | `decimal`, `fractions`, pandas, numpy, statsmodels (ExponentialSmoothing) |
| **Dados** | SQLite (`fpa.db`, `fpa_state.db`), requests, Kaggle CLI oficial, CSVs/ZIPs da CVM |
| **Backend** | Express, Zod, JWT, better-sqlite3, `child_process.execFile` |
| **Frontend** | Next.js 14 (App Router), React, Tailwind, Recharts, SWR |
| **Exportação** | xlsxwriter, openpyxl, pyarrow (Parquet), python-pptx (opcional), DAX, Power Query M |
| **Testes** | pytest (golden, property-based, integração, dado real), Vitest, Playwright, scripts de smoke e latência |
| **CI** | GitHub Actions: testes do FP&A + build offline com exportação no job `data-platform`; pip-audit e Trivy no job `security` |

---

## 📊 Resultados

### Laboratório sintético (perfil `medium`, jan–out 2026)

| Indicador | Actual | Budget | Leitura |
|---|---|---|---|
| Receita líquida | R$ 58,49 mi | R$ 53,30 mi | volume +4,20 mi · mix −0,73 mi · preço +1,73 mi |
| Lucro bruto / margem | R$ 14,98 mi / 25,6% | R$ 13,15 mi / 24,7% | custo unitário −0,81 mi; Smartphones −4,9 p.p. (AN-01) |
| Margem de contribuição | R$ 10,46 mi (17,9%) | R$ 9,03 mi (16,9%) | — |
| EBITDA gerencial | R$ 1,65 mi (2,8%) | R$ 0,51 mi (1,0%) | — |
| Resultado líquido | −R$ 1,00 mi | −R$ 2,12 mi | resultado financeiro sintético pesa |
| Forecast de volume | WAPE 3,4% · viés −2,8% | seasonal naive puro: 10,6% | campeões: ETS 16 séries, seasonal naive 8 |
| Fechamento | 35 de 36 meses reconciliados | — | ago/2026 bloqueado (C02/C03) até o estorno aprovado |

> Números de dado sintético. Eles validam o motor e o fluxo, não o desempenho de uma empresa real.

### Dados reais

| Caso | Indicador | Valor |
|---|---|---|
| Olist | pedidos · itens · linhas de pagamento | 99.441 · 112.650 · 103.886 |
| Olist | pedidos com pagamento = itens + frete (±R$ 0,01) | 99,69% |
| Olist | forecast do GMV mensal | naive 8,6% × seasonal naive 52,0% (série em rampa) |
| Olist | PVM YoY do GMV (1º semestre 2017 → 2018) por categoria | volume +R$ 3,76 mi · mix +0,42 mi · preço −0,66 mi |
| UCI | conciliação | −2 centavos |
| UCI | forecast da receita mensal | seasonal naive = ETS 9,0% × naive 30,8% |
| CVM | receita líquida Magazine Luiza 2024 / 2025 | R$ 38.038,1 mi / R$ 38.703,4 mi |
| CVM | margem bruta 2025 Magalu × Casas Bahia | 29,9% × 30,5% |
| CVM | EBITDA **calculado** 2025 (EBIT + D&A da DFC) | Magalu 8,3% · Casas Bahia 8,2% |
| CVM | validação trimestres × anual | diferença 0 em todas as contas verificadas |

### API (latência local, Intel i5-9400F, 80 requisições sequenciais por endpoint)

| Endpoint | Payload | p50 | p95 |
|---|---:|---:|---:|
| `/cases` | 4,4 kB | 48,6 ms | 92,2 ms |
| `/lab_omni_brl/snapshots/overview` | 15,6 kB | 32,1 ms | 104,5 ms |
| `/lab_omni_brl/snapshots/pnl` | 400 kB | 96,3 ms | 179,6 ms |
| `/lab_omni_brl/snapshots/variance` | 20,3 kB | 15,2 ms | 22,4 ms |
| `/olist_brl/snapshots/overview` | 11,2 kB | 46,0 ms | 114,6 ms |
| `/cvm_public_brl/snapshots/benchmark` | 2,3 kB | 15,3 ms | 20,3 ms |

### Tempos de build (máquina local, projeto em pasta do Google Drive)

| Caso | Tempo |
|---|---:|
| Laboratório `medium` | 67 s |
| UCI | 17 s |
| Olist | 136 s |
| CVM | 45 s |
| Exportação completa | ~1 min |

### Testes do módulo

| Arquivo | Testes |
|---|---:|
| `test_variance_pvm.py` | 34 |
| `test_core_finance.py` | 34 |
| `test_sources.py` | 14 |
| `test_forecast_planning.py` | 8 |
| `test_pipeline_integration.py` | 15 |
| `test_real_data_optional.py` (SKIP sem os dados) | 3 |
| **Total Python** | **108** |
| `apps/api/src/fpa/workflow.test.ts` | 9 |
| Smoke da API | 55 passos |
| E2E Playwright | 4 cenários |

---

## 🖼️ Evidências

<p align="center">
  <a href="evidence/screenshots/01-overview-lab.png"><img src="evidence/screenshots/01-overview-lab.png" width="860" alt="Overview"></a><br>
  <sub>Overview do laboratório: KPIs YTD × budget, actual × budget × forecast, alertas e status de fechamento</sub>
</p>

<p align="center">
  <a href="evidence/screenshots/02-dre.png"><img src="evidence/screenshots/02-dre.png" width="420" alt="DRE"></a>
  <a href="evidence/screenshots/05-variance.png"><img src="evidence/screenshots/05-variance.png" width="420" alt="Variance"></a><br>
  <sub>DRE hierárquica com favorabilidade · pontes PVM e de lucro bruto</sub>
</p>

<p align="center">
  <a href="evidence/screenshots/13-budget-draft-analista.png"><img src="evidence/screenshots/13-budget-draft-analista.png" width="420" alt="Budget draft"></a>
  <a href="evidence/screenshots/14-budget-travado-controller.png"><img src="evidence/screenshots/14-budget-travado-controller.png" width="420" alt="Budget travado"></a><br>
  <sub>What-if salvo como draft pelo analista · versão aprovada e travada pelo controller, com trilha</sub>
</p>

<p align="center">
  <a href="evidence/screenshots/15-fechamento-bloqueado.png"><img src="evidence/screenshots/15-fechamento-bloqueado.png" width="420" alt="Fechamento bloqueado"></a>
  <a href="evidence/screenshots/16-fechamento-fechado.png"><img src="evidence/screenshots/16-fechamento-fechado.png" width="420" alt="Fechamento fechado"></a><br>
  <sub>Ago/2026 bloqueado por C02/C03 com a evidência da duplicidade · fechado após o ajuste aprovado</sub>
</p>

<p align="center">
  <a href="evidence/screenshots/04-forecast.png"><img src="evidence/screenshots/04-forecast.png" width="420" alt="Forecast"></a>
  <a href="evidence/screenshots/06-profitability.png"><img src="evidence/screenshots/06-profitability.png" width="420" alt="Rentabilidade"></a><br>
  <sub>Forecast com banda e backtest · rentabilidade com ABC e rateio separado</sub>
</p>

<p align="center">
  <a href="evidence/screenshots/10-benchmark.png"><img src="evidence/screenshots/10-benchmark.png" width="420" alt="Benchmark"></a>
  <a href="evidence/screenshots/17-overview-olist.png"><img src="evidence/screenshots/17-overview-olist.png" width="420" alt="Olist"></a><br>
  <sub>Benchmark CVM (dados públicos) · Olist real</sub>
</p>

| Evidência | Arquivo |
|---|---|
| Manifesto (SHA-256 de evidências, código, runs publicados, fontes e resultados dos testes) | [`EVIDENCE_MANIFEST.json`](EVIDENCE_MANIFEST.json) |
| Smoke da API (55 passos, status e resumo) | [`evidence/api_smoke.json`](evidence/api_smoke.json) |
| E2E Playwright | [`evidence/e2e_results.json`](evidence/e2e_results.json) |
| Latência | [`evidence/api_latency.json`](evidence/api_latency.json) |
| 20 screenshots | [`evidence/screenshots/`](evidence/screenshots/) |

---

## 🚀 Aplicações

- Demonstração de ponta a ponta de um processo de FP&A comercial: planejar, projetar, explicar o
  desvio, decidir, conciliar, fechar e reportar.
- Laboratório de treino de análise de desvios: o caso sintético tem anomalias com gabarito, e dá
  para conferir se a análise as encontra.
- Referência de ingestão responsável de dados públicos brasileiros (CVM e Kaggle), com versões e
  reapresentações preservadas.
- Base para estudar controles (segregação de funções, imutabilidade, trilha) em workflows
  financeiros.

---

## 🔭 Visão de Longo Prazo

```text
hoje: núcleo de FP&A validado localmente e no CI (v2.3.0)
   ↓
validar Excel nativo e conferir a CVM com o RI; corrigir o gráfico de PVM mensal
   ↓
fontes opcionais: M5 (vendas diárias Walmart, backtest de 28 dias) e macro (IPCA/Selic, PMC)
   ↓
intervalos conformais por horizonte; benchmark do perfil large (~0,9 mi linhas)
   ↓
PostgreSQL para o fpa.db; eventos (BudgetApproved, PeriodClosed) no bus existente; deploy
```

---

## 🗺️ Roadmap

- **F0 — Baseline e ADR** ✅ Concluída: 100 passed antes de qualquer mudança; ADR-005.
- **F1 — Dados** ✅ Concluída: Olist, CVM e UCI reais e o gerador sintético. 🟡 M5 e macro
  planejados.
- **F2 — DRE e rentabilidade** ✅ Concluída: DRE concilia ao centavo; rateio exato.
- **F3 — Budget e forecast** ✅ Concluída: FY2026 travado, FY2027 em draft; backtest sem
  vazamento.
- **F4 — Variance e PVM** ✅ Concluída: golden cases exatos; bridge de margem.
- **F5 — Campanhas e viabilidade** ✅ Concluída: simulador, sensibilidade, VPL/TIR.
- **F6 — Fechamento, ações e RBAC** ✅ Concluída: C01–C10, SoD, trilha append-only.
- **F7 — API e web** ✅ Concluída: smoke 55/55, E2E 4/4.
- **F8 — Excel, BI e pacote executivo** 🟡 Parcial: gerados; recálculo nativo, PBIX e PDF
  pendentes.
- **F9 — Hardening e docs** ✅ Concluída: regressão 208 passed; CI 7/7.

---

## 🕓 Histórico e Mudanças

| Versão | Data | O que mudou |
|---|---|---|
| v2.3.0 | 2026-11-30 → 2026-12-02 | criação do módulo: motor, 4 casos, API, 12 páginas, exportações, testes e documentação |
| v2.3.0 (CI) | 2026-12-02 | `python-pptx` passa a ser opcional (pillow vulnerável em Python 3.10) |

Detalhes em [`../../CHANGELOG.md`](../../CHANGELOG.md) e [`../HISTORICO.md`](../HISTORICO.md).

---

## 🔮 Próximos Passos

**Concluído nesta versão:**
- ✅ Motor completo e testado.
- ✅ Ingestão real de Olist, CVM e UCI.
- ✅ API com RBAC e workflow.
- ✅ 12 páginas; E2E com screenshots.
- ✅ Exportações; CI verde.

**Dependem de ferramenta ou decisão:**
- [ ] Recalcular o workbook no Excel/LibreOffice e conferir a aba `Checks`.
- [ ] Gerar e validar PBIX no Power BI Desktop.
- [ ] Conferência amostral CVM × site de RI (2–3 trimestres).

**Próximos técnicos:**
- Corrigir o gráfico "PVM mensal vs budget" (barras espremidas; dados corretos).
- Adaptadores M5 (DuckDB/Parquet, wide → long em chunks) e macro (SGS e SIDRA com data de
  disponibilidade).
- Intervalos conformais; benchmark do perfil `large` com p50/p95 e RAM medidos.
- Eventos de domínio no bus `platform/` e migração do `fpa.db` para PostgreSQL.

---

## ▶️ Como rodar localmente

Pré-requisitos:
- Python 3.10 com `pip install -r data-platform/requirements.txt`;
- opcional: `requirements-optional.txt` (PPTX e CLI do Kaggle);
- Node.js ≥ 18 com `node_modules` em `apps/api` e `apps/web`.

```bash
# Quickstart offline (sem rede): laboratório small + fixture Olist rotulada
python data-platform/fpa/cli.py build --case lab --profile small --db data-platform/warehouse/fpa_demo.db
python data-platform/fpa/cli.py build --case olist --fixture --db data-platform/warehouse/fpa_demo.db
python data-platform/fpa/cli.py export --db data-platform/warehouse/fpa_demo.db --out data-platform/warehouse/fpa_exports_demo

# Dados reais (rede). Olist exige a credencial Kaggle da SUA conta (KAGGLE_API_TOKEN,
# ~/.kaggle/access_token ou ~/.kaggle/kaggle.json) e os termos aceitos no site.
python data-platform/fpa/cli.py fetch --source cvm
python data-platform/fpa/cli.py fetch --source olist
python data-platform/ingestion/extract_transform_load.py        # UCI, se o retentiq.db ainda não existir
python data-platform/fpa/cli.py build --case all --profile medium
python data-platform/fpa/cli.py export

# Jobs pelo CLI (o mesmo que a API chama)
echo '{"case_id":"lab_omni_brl","base_version":"FY2027-B1","overrides":{"price_change":0.05}}' \
  | python data-platform/fpa/cli.py scenario

# Testes
python -m pytest data-platform/tests/fpa -q
cd apps/api && npm test

# API e web (apps/api/.env a partir de .env.example: JWT_SECRET, DEMO_ADMIN_*, FPA_DEMO_PASSWORD, FPA_PYTHON_BIN)
cd apps/api && npm run dev       # http://localhost:4000
cd apps/web && npm run dev       # http://localhost:3000 → login com uma persona → /fpa

# Smoke e E2E (com API e web rodando; use um FPA_STATE_DB_PATH novo para o E2E)
BASE_URL=http://localhost:4000 FPA_DEMO_PASSWORD=... node apps/api/scripts/fpa-smoke.mjs
cd apps/web && NODE_PATH=$PWD/node_modules FPA_WEB_URL=http://localhost:3000 E2E_FPA_PASSWORD=... \
  node_modules/.bin/playwright test -c playwright.fpa.config.ts
```

| Variável | Uso |
|---|---|
| `FPA_DB_PATH`, `FPA_EXPORT_DIR` | onde a API lê o warehouse e as exportações |
| `FPA_PYTHON_BIN`, `FPA_JOB_TIMEOUT_MS`, `FPA_MAX_CONCURRENT_JOBS` | executor de jobs |
| `FPA_STATE_DB_PATH` | banco do workflow (padrão `apps/api/data/fpa_state.db`) |
| `FPA_DEMO_PASSWORD` | senha das personas fictícias |
| `RATE_LIMIT_PER_MIN` | rate limit global (padrão 120) |

Operação detalhada e problemas conhecidos: [`RUNBOOK.md`](RUNBOOK.md).

---

## 📁 Estrutura

```text
data-platform/fpa/
  __init__.py            versão (2.3.0) e POLICY_VERSION (fpa-policy-1.0)
  money.py provenance.py
  pnl.py variance.py planning.py forecast.py profitability.py viability.py closing.py
  warehouse.py pipeline.py pipeline_real.py jobs.py reporting.py cli.py
  sql/schema_fpa.sql
  sources/ fetch.py uci.py olist.py cvm.py synthetic_retail.py
data-platform/tests/fpa/   108 testes
apps/api/src/fpa/          rbac.ts workflow.ts workflow.test.ts fpaDb.ts fpaState.ts pythonJobs.ts
apps/api/src/routes/fpa.ts
apps/api/src/lib/stmtCache.ts
apps/api/scripts/          fpa-smoke.mjs fpa-latency.mjs
apps/web/app/fpa/          layout + 12 páginas
apps/web/components/fpa/   FpaShell.tsx ui.tsx
apps/web/lib/fpa.ts
apps/web/playwright.fpa.config.ts
tests/e2e/fpa/fpa-flow.spec.ts
docs/fpa/                  este README + políticas, cards, API, runbook, BI, rastreabilidade, evidências
docs/adr/ADR-005-fpa-bounded-context.md
```

**Não versionados:**
- brutos do Olist e da CVM (`data-platform/datasets/raw/fpa/`);
- bancos `fpa.db` e `fpa_state.db`;
- exportações (`data-platform/warehouse/fpa_exports/`);
- `.env`.

---

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [`FINANCIAL_POLICY.md`](FINANCIAL_POLICY.md) | política financeira completa e versionada |
| [`DATA_CARD.md`](DATA_CARD.md) | casos, contagens, licenças, anomalias |
| [`MODEL_CARD.md`](MODEL_CARD.md) | forecast: modelos, validação, resultados, limites |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | camadas, modelo de dados, RBAC, segurança |
| [`API.md`](API.md) | contrato `/api/fpa/v1` |
| [`RUNBOOK.md`](RUNBOOK.md) | operação, testes, problemas conhecidos |
| [`BI_GUIDE.md`](BI_GUIDE.md) | Excel e Power BI: verificado × não verificado |
| [`TRACEABILITY.md`](TRACEABILITY.md) | requisitos R01–R11 → código → teste → evidência |
| [`LIMITATIONS.md`](LIMITATIONS.md) | limitações e pendências |
| [`INTERVIEW_GUIDE.md`](INTERVIEW_GUIDE.md) | como explicar o módulo sem exagerar |
| [`IMPLEMENTATION_STATE.md`](IMPLEMENTATION_STATE.md) | checkpoint por fase |
| [`../adr/ADR-005-fpa-bounded-context.md`](../adr/ADR-005-fpa-bounded-context.md) | decisão de arquitetura |

### Cobertura de requisitos (R01–R11)

| Req | Tema | Estado |
|---|---|---|
| R01 | Budget anual e consolidação mensal | TESTADO |
| R02 | Forecast e rolling forecast | TESTADO (volume) / IMPLEMENTADO (financeiro derivado) |
| R03 | Manipulação e auditoria de grandes bases | TESTADO |
| R04 | Modelos financeiros e Excel | PARCIAL (recálculo nativo pendente) |
| R05 | Business partnering e ações | TESTADO (workflow simulado) |
| R06 | Viabilidade, campanhas, rentabilidade | TESTADO |
| R07 | Variance e PVM | TESTADO |
| R08 | Conciliação e fechamento | TESTADO |
| R09 | Dashboards e apresentações | TESTADO (web) / PARCIAL (BI) |
| R10 | DRE/P&L | TESTADO |
| R11 | SQL, rastreabilidade, documentação | TESTADO |

---

## ⚠️ Limitações

- **Laboratório 100% sintético:** margens, budget, GL e rentabilidade dele não são reais.
  Tributos sobre vendas e IR/CSLL são simplificados.
- **O que a fonte não tem fica N/A:**
  - Olist: sem receita líquida, CMV, canal, loja nem budget;
  - UCI: sem custo;
  - CVM: EBITDA **calculado**, não o ajustado divulgado; Casas Bahia em recuperação judicial.
- **Forecast:** bandas mal calibradas em várias séries (cobertura fora da amostra abaixo de 80%);
  no Olist o naive vence por série curta em rampa.
- **Uplift das campanhas** é premissa; o A/B é sintético.
- **Não verificados / não gerados:**
  - recálculo nativo do Excel;
  - tabelas dinâmicas nativas;
  - PBIX e PDF;
  - conferência CVM × RI;
  - perfil `large`;
  - M5 e macro.
- **PPTX opcional:** o `python-pptx` puxa o pillow 12.3.0, que tem vulnerabilidades conhecidas em
  Python 3.10. Fica fora do `requirements.txt` e do CI.
- **Defeito visual:** o gráfico "PVM mensal vs budget" desenha as barras espremidas (os dados
  estão corretos).
- **Ambiente:**
  - a API em Node 24 teve crash nativo do better-sqlite3 (mitigado); recomenda-se Node 20/22 LTS;
  - na pasta do Google Drive, o build do Next é lento.
- **Business partnering e usuários são simulação** (personas fictícias), não reuniões nem clientes
  reais.

---

## Status

🟡 **Em desenvolvimento — v2.3.0 (núcleo concluído).** Motor, dados reais, laboratório, API, web
e exportações estão implementados e testados: 108 testes Python, 9 vitest, smoke 55/55, E2E
4/4, CI 7/7. Pendentes: validações dependentes de Excel e Power BI nativos, conferência CVM × RI e
as fontes opcionais.

---

## Contexto / Observações

- Módulo de um projeto de portfólio, sem afiliação com nenhuma empresa citada.
- As companhias da CVM aparecem só por meio de demonstrações públicas.
- Os brutos de terceiros não são redistribuídos; cada fonte tem licença e manifesto.
- Números de laboratório são medições sobre dado sintético. Latência e tempos de build são
  medidas locais, não SLOs.
- A projeção da CVM é uma estimativa autoral de cenários, não guidance nem orçamento corporativo.

---

## 🔗 Projetos Relacionados

| Projeto | Relação |
|---|---|
| [RetentIQ (README principal)](../../README.md) | plataforma onde o módulo vive |
| [M&A / Investment Banking (DealLab)](https://github.com/Yuri-Fernando/M-A-Investment-Banking) | modelagem financeira (DRE/BP/DFC, cenários) |
| [AuditFlow](https://github.com/Yuri-Fernando/Projeto-RPA-Contabil_Inteligente) | conciliação contábil e tratamento de exceções |
| [Argus](https://github.com/Yuri-Fernando/Argus) | qualidade de dados, linhagem e contratos |

---

## 🤖 Autor

**Yuri Fernando Dubbern**

Engenharia Elétrica · Ciência da Computação · Inteligência Artificial ·
Sistemas Embarcados · Projeto de Hardware · Pesquisa e Desenvolvimento

[LinkedIn](https://www.linkedin.com/in/yuridubbern) · [GitHub](https://github.com/Yuri-Fernando) · [Lattes](http://lattes.cnpq.br/7151392692642166) · [Linktree](https://linktr.ee/yuri.f.dubbern)

---

## Licença

Segue o repositório: ainda sem arquivo `LICENSE` formal (ver [README principal](../../README.md#licença)).
