# Rastreabilidade — requisitos R01–R11 → implementação → teste → evidência

Estados: **TESTADO** (código + teste automatizado executado), **IMPLEMENTADO** (código
executado, sem teste automatizado dedicado), **PARCIAL**, **PLANEJADO**, **BLOQUEADO**.

Os requisitos R01–R11 descrevem as competências típicas de FP&A comercial de varejo cobertas pelo
módulo. São escopo técnico, não alegação de experiência profissional.

| Req | Descrição | Estado | Implementação | Testes | Evidência |
|---|---|---|---|---|---|
| R01 | Budget anual e consolidação mensal | **TESTADO** | `fpa/planning.py` (drivers, sazonalidade, top-down/bottom-up), versões em `plan_version`/`fact_plan`, workflow na API | `test_driver_tree_manual_case`, `test_budget_top_down_reconciliation_scale_units`, `test_locked_budget_is_immutable_in_database`, `workflow.test.ts` | FY2026-B1 travado; API smoke: draft→submit→approve→lock (`evidence/api_smoke.json`) |
| R02 | Forecast / rolling forecast de vendas, margem, despesas e contribuição | **TESTADO** (volume) / **IMPLEMENTADO** (financeiro derivado) | `fpa/forecast.py` (rolling-origin, campeão, intervalos), `planning.rolling_forecast_drivers` | `test_backtest_has_no_leakage`, `test_seasonal_series_prefers_seasonal_model…`, `test_interval_calibration…` | MODEL_CARD: WAPE 3,4% vs 10,6% (laboratório); UCI 9,0%; Olist 8,6% |
| R03 | Manipulação, cruzamento e auditoria de grandes bases | **TESTADO** | Adaptadores Olist (112 mil itens) / CVM (5 DFP + 5 ITR) / UCI (793 mil linhas); gates de qualidade; grãos separados | `test_olist_*`, `test_cvm_*`, `test_real_data_optional.py`, `test_case_segregation_in_fact_tables` | Gates U01–U04, O01–O09, D01–D05 publicados |
| R04 | Modelos financeiros e Excel avançado | **PARCIAL** | `fpa/reporting.py`: SUMIFS sobre tabela estruturada, validação de dados, formatação condicional, gráficos, simulador em fórmulas | `test_exports_workbook_bi_and_pack_from_same_run` (paridade emulada) | Recálculo nativo **não executado** (sem Excel/LibreOffice); sem tabelas dinâmicas nativas |
| R05 | Business partnering e ações (simulado) | **TESTADO** (workflow) | Alertas no snapshot; API `/actions` (hipótese, dono, prazo, evidência, comentários, trilha) | `workflow.test.ts` (actions), smoke (concluir exige evidência) | **Simulação de workflow, não experiência empresarial** |
| R06 | Viabilidade, campanhas e rentabilidade | **TESTADO** | `fpa/viability.py` (ROI, ROAS, break-even, VPL, TIR, payback, sensibilidade), `fpa/profitability.py` (ABC, rateio explícito) | `test_campaign_*`, `test_npv_irr_payback_known_values`, `test_property_allocation_preserves_total`, `test_campaign_job_validates_and_simulates` | Página 7; `/campaign-simulations` |
| R07 | Variance analysis e PVM | **TESTADO** | `fpa/variance.py` (PVM exato, novos/descontinuados, arredondamento explícito, bridge de lucro bruto), materialidade | `test_variance_pvm.py` (golden 480 e 560, property-based em 25 seeds), `test_bridges_reconcile_exactly` | Pontes do laboratório, da UCI e do Olist fecham ao centavo |
| R08 | Conciliação e fechamento mensal | **TESTADO** | `fpa/closing.py` (C01–C10, Olist O01–O06), estados na API, ajustes balanceados com SoD, reabertura auditada | `test_close_blocks_injected_gl_duplicate_and_adjustment_fixes`, `workflow.test.ts` | Smoke: 2026-08 bloqueado (C02/C03) → ajuste aprovado → reconciliado → fechado → reaberto com motivo |
| R09 | Dashboards e apresentações | **TESTADO** (web) / **PARCIAL** (BI) | 12 páginas Next.js `/fpa/*`; PPTX/HTML; pacote Power BI (CSV/Parquet + DAX + M) | `tests/e2e/fpa/fpa-flow.spec.ts` 4/4 (`evidence/e2e_results.json`) | 20 screenshots em `evidence/screenshots/`; PBIX não gerado; defeito visual no gráfico de PVM mensal (LIMITATIONS) |
| R10 | DRE / P&L | **TESTADO** | `fpa/pnl.py` (templates por caso, sinais, subtotais, N/A), DRE pública CVM | `test_lab_statement_*`, `test_uci_template_*`, `test_olist_template_*`, `test_pnl_reconciles_to_subledger_cents` | DRE do laboratório concilia ao centavo com o subledger |
| R11 | SQL, lógica, rastreabilidade e documentação | **TESTADO** | `fpa/sql/schema_fpa.sql` (CHECK, triggers), consultas parametrizadas, run_id/dataset_hash/policy_version, docs/fpa/* | `test_published_snapshot_is_immutable`, `test_scenario_job_validates_and_computes` (injeção), smoke (allowlist) | EVIDENCE_MANIFEST.json com SHA-256 |

## Cobertura da especificação por fase

| Fase | Estado | Observação |
|---|---|---|
| F0 baseline/ADR | concluída | IMPLEMENTATION_STATE |
| F1 dados | concluída (núcleo) | M5 e macro: PLANEJADO |
| F2 DRE/rentabilidade | concluída | — |
| F3 budget/forecast | concluída | ML não usado (justificado) |
| F4 variance/PVM | concluída | — |
| F5 campanhas/viabilidade | concluída | A/B sintético rotulado |
| F6 fechamento/ações/RBAC | concluída | — |
| F7 API/Next.js | concluída | E2E: ver EVIDENCE_MANIFEST |
| F8 Excel/BI/pack | parcial | recálculo nativo, PBIX e PDF pendentes |
| F9 hardening/docs | concluída | ver LIMITATIONS |
