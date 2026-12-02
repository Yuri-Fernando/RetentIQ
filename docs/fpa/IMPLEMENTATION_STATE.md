# FP&A — Estado da implementação (checkpoint persistente)

> Arquivo de retomada. Cada fase registra arquivos, comandos, resultados reais,
> pendências e próximo passo. Estados: IMPLEMENTADO · TESTADO · PARCIAL ·
> PLANEJADO · BLOQUEADO. Nada aqui é afirmado sem execução real.

## Próximo passo (sempre atualizado)

**Entrega v2.3.0 concluída localmente em 2026-12-02.**

| Verificação | Resultado |
|---|---|
| Regressão Python | 208 passed, 6 skipped |
| vitest | 12/12 |
| tsc da API | ok |
| `next build` | OK |
| E2E | 4/4 |
| Smoke da API | 55/55 |
| `EVIDENCE_MANIFEST.json` | gerado |

Nada foi commitado nem enviado (aguardando autorização do usuário).

Próximos passos:
1. Corrigir o gráfico de PVM mensal (página 5).
2. Recalcular o Excel nativamente.
3. Conferência CVM × RI.
4. M5 e macro.
5. Perfil `large`.

(Histórico das etapas abaixo.)

0. (2026-12-02) `next build` OK: exit 0, 18 rotas, 36 min no Drive. README, CHANGELOG, ROADMAP e
   HISTORICO atualizados; `readme-check` ok.
   - E2E (1ª rodada completa): viewer com 12 páginas OK e workflow de budget OK. O teste de
     fechamento tinha uma condição de corrida no laço de aprovação (corrigida); rodando de novo
     com banco de estado limpo.
   - Para rodar: `NODE_PATH=apps/web/node_modules` (os specs ficam fora de apps/web) e
     `PW_CHROMIUM_PATH` apontando para o Chromium 1255 já instalado.
1. `next build` da web até o fim (lento no Drive; `staticPageGenerationTimeout: 300`).
2. E2E Playwright (`apps/web/playwright.fpa.config.ts`, spec em `tests/e2e/fpa/`) com a API na
   porta 4000 (`RATE_LIMIT_PER_MIN=2000`, state DB novo) e `next start -p 3100` → screenshots em
   `docs/fpa/evidence/screenshots/`.
3. Rebuild UCI (texto de limitação corrigido) + export; regressão completa; EVIDENCE_MANIFEST.json;
   README raiz, CHANGELOG 2.3.0, ROADMAP, HISTORICO.

## F7–F9 (2026-12-01) — status

- API `/api/fpa/v1`: IMPLEMENTADO e TESTADO.
  - tsc ok, lint ok, vitest 12/12 (9 novos de workflow/RBAC).
  - Smoke real 55/55 (`evidence/api_smoke.json`).
  - Latência p95 ≤ 180 ms (`evidence/api_latency.json`).
- Bug real: crash nativo `RemoveEnvironmentCleanupHook` (Node 24 + better-sqlite3 11.10) →
  `src/lib/stmtCache.ts` + cache de payload por run_id. O benchmark completo rodou sem queda.
- Web `/fpa/*`: 12 páginas + shell. tsc ok, `next lint` ok. O 1º build compilou mas estourou o
  timeout de coleta (Drive + pytest concorrente).
- Python FP&A: 107 passed + 1 falha de teste (chave errada no próprio teste, corrigida); o arquivo
  de integração foi rodado de novo: 15 passed (inclui paridade Excel emulada, importação de
  premissas, job de campanha).
- Docs escritas: FINANCIAL_POLICY, DATA_CARD, MODEL_CARD, ARCHITECTURE, API, RUNBOOK, BI_GUIDE,
  LIMITATIONS, TRACEABILITY, INTERVIEW_GUIDE, README (docs/fpa).
- CI: o job data-platform roda tests/fpa e faz o build offline com export.

## F1–F6 (motor Python) — 2026-11-30 — IMPLEMENTADO e TESTADO

- Código: `data-platform/fpa/` (money, provenance, pnl, variance, forecast, planning, viability,
  profitability, closing, warehouse, pipeline, pipeline_real, jobs, reporting, cli, sources/*, sql/schema_fpa.sql).
- Dados reais baixados (fora do Git, `data-platform/datasets/raw/fpa/`):
  - **Olist:** CLI oficial `kaggle` 1.7.4.5, instalada no Python canônico; token do usuário passado via
    `KAGGLE_API_TOKEN`; ZIP de 44.717.580 bytes.
  - **CVM:** DFP 2021–2025, ITR 2022–2026 e cadastro, 11 arquivos com SHA-256 em `manifest.json`.
  - **Companhias resolvidas pelo cadastro:** MGLU CD_CVM 22470 / CNPJ 47.960.950/0001-21; BHIA CD_CVM 6505
    (em recuperação judicial).
- Build real: `python data-platform/fpa/cli.py build --case all --profile medium` → 4 runs `published`
  (lab 67 s, UCI 17 s, Olist 136 s, CVM 45 s), 2026-11-30T23:03–23:07Z. Export: `cli.py export` OK.
- Conciliações reais:
  - UCI × baseline do README: −2 centavos, de arredondamento linha a linha do REAL legado; tolerância 100.
  - CVM: Q1..Q4 = DFP em todas as contas × anos (D04).
  - Olist: chaves sem órfãos/duplicatas; rateio de pagamento exato.
- Bugs reais encontrados e corrigidos nesta fase:
  - PVM: valor com quantidade 0 sumia do bridge, achado por teste property-based. Virou a linha "Valor sem quantidade".
  - Gerador: margem negativa (custo aplicado sobre o preço bruto) e duplicata de GL desbalanceada.
  - Olist: jan/2017 era marcado como mês incompleto por volume; agora a regra é cobertura de dias.
  - UCI: warehouse legado sem `etl_load_audit` (anterior à v2.2.0); a auditoria passou a ser opcional.
- Testes: `data-platform/tests/fpa/` (variance/PVM golden, core finance, forecast/planning, sources,
  integração, dados reais opcionais).

## F0 — Baseline e auditoria (2026-11-30) — CONCLUÍDA

- **Branch/HEAD:** `main`. A pasta local estava 9 commits atrás de `origin/main`
  (v2.1.0, `80a10a5`). Fast-forward para `55558c7` (v2.2.0, merge do PR #1), sem
  conflito e sem descartar nada. Arquivos locais de especificação foram preservados fora do Git.
- **Incidente de ambiente:** o Google Drive devolveu 0 bytes para todos os arquivos
  do `G:` durante parte da sessão (o disco do cache do Drive estava ausente). Nada
  foi gravado nesse intervalo. O trabalho começou depois que a leitura voltou.
- **Baseline de testes (antes de qualquer mudança):**
  `python -m pytest experimentation/tests data-platform/tests -q` →
  **100 passed, 6 skipped** (6 = laboratório PostgreSQL sem `RETENTIQ_PG_DSN`),
  59,95 s, exit 0, 2026-11-30T21:34Z, Python 3.10.8, Windows 11.
- **README v2.2.0 × código:** a estrutura descrita (ingestion, quality, governance,
  warehouse, ml, revenue, experimentation, apps/api, apps/web, platform, infra,
  tests/e2e) existe. Não havia módulo FP&A anterior, então nada foi duplicado.
- **Reuso identificado:**
  - `retentiq.db` (UCI) como fonte read-only do Caso A.
  - `requireAuth`/JWT e o padrão `appDb.ts` na API.
  - `KpiCard`, Recharts, SWR e Tailwind na web.
  - O padrão de pacote de `revenue/` para o Python.
  - `experimentation/` (A/B) para as campanhas.
- **Ambiente:**
  - Python: pandas 2.2.3, statsmodels 0.14.6, duckdb 1.4.2, openpyxl 3.1.5,
    xlsxwriter 3.2.9, python-pptx 1.0.2, lightgbm 4.6.0.
  - `hypothesis` ausente. LibreOffice e Power BI Desktop ausentes, então não há
    recálculo nativo de fórmulas nem PBIX validado.
  - Node v24.19.0, com `node_modules` já presente nas duas apps.
- **Rede:** CVM (`dados.cvm.gov.br`) 200; BCB SGS 200; Kaggle API 200 (existe
  credencial local do usuário, cujo conteúdo não foi lido); SIDRA raiz 403.
- **Decisão de arquitetura:** [ADR-005](../adr/ADR-005-fpa-bounded-context.md).

## Fases

| Fase | Estado | Observação |
|---|---|---|
| F0 baseline/ADR | CONCLUÍDA | ver acima |
| F1 dados/fundação | EM ANDAMENTO | |
| F2 DRE/rentabilidade | PLANEJADO | |
| F3 budget/forecast | PLANEJADO | |
| F4 variance/PVM | PLANEJADO | |
| F5 campanhas/viabilidade | PLANEJADO | |
| F6 fechamento/ações/RBAC | PLANEJADO | |
| F7 API/Next.js | PLANEJADO | |
| F8 Excel/BI/pack | PLANEJADO | |
| F9 hardening/docs | PLANEJADO | |
