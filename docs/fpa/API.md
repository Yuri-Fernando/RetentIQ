# API — `/api/fpa/v1`

Todas as rotas exigem `Authorization: Bearer <JWT>` (login em `POST /auth/login`). O papel vem
do token. Erros são JSON `{ "error": "..." }`.

| Código | Significado |
|---|---|
| 400 | payload inválido |
| 401 | sem token ou token inválido |
| 403 | papel sem permissão ou violação de segregação de funções |
| 404 | caso, snapshot ou recurso inexistente (inclui "N/A para este caso") |
| 409 | transição de workflow inválida |
| 422 | payload rejeitado pelo motor |
| 429 | fila de jobs cheia |
| 503 | `fpa.db` ainda não gerado |

`caseId ∈ {lab_omni_brl, olist_brl, uci_gbp, cvm_public_brl}`.

## Leitura (permissão `read`)

| Método e rota | Descrição |
|---|---|
| `GET /me` | e-mail e papel |
| `GET /cases` | casos com o último run publicado, selo, período, corte e limitações |
| `GET /:caseId/snapshots/:key` | payload do último snapshot publicado. Chaves: `meta, overview, pnl, budget, forecast, variance, profitability, campaigns, closing, alerts, quality, statements, benchmark, projection`. Cabeçalho `X-FPA-Run-Id` |
| `GET /:caseId/runs` | histórico de runs + gates de qualidade |
| `GET /:caseId/sources` | manifesto das fontes e proveniência por métrica |
| `GET /jobs/:id` | status de um job (`queued/running/succeeded/failed`) |
| `GET /exports` · `GET /exports/file?path=` | manifesto e download, só de arquivos listados |

## Cálculo sob demanda (jobs Python)

| Método e rota | Permissão | Corpo |
|---|---|---|
| `POST /lab_omni_brl/scenarios` | `scenario:run` | `{ base_version, overrides }` |
| `POST /campaign-simulations` | `scenario:run` | `{ inputs: { baseline_units, uplift_pct, list_price, discount_pct, unit_cost, … } }` |
| `POST /lab_omni_brl/budgets/import` | `budget:edit` | `{ filename: "*.xlsx", content_base64 }`. Devolve preview + erros por linha, sem aplicar |

`overrides` aceita só `volume_change`, `price_change`, `cost_change`, `discount_rate_delta`,
`opex_change` (frações, com faixas limitadas) e `volume_growth_by_category`. O cabeçalho
opcional `Idempotency-Key` (8–64 caracteres) reaproveita o resultado de um job já concluído.

## Budget (laboratório)

| Método e rota | Permissão | Transição |
|---|---|---|
| `GET /lab_omni_brl/budgets` | read | versões do motor + versões do workflow |
| `GET /lab_omni_brl/budgets/:id` | read | detalhe + trilha de auditoria |
| `POST /lab_omni_brl/budgets` | budget:edit | cria draft (roda o cenário e guarda o resultado) |
| `PATCH /lab_omni_brl/budgets/:id` | budget:edit | só em draft |
| `POST …/:id/submit` | budget:submit | draft → submitted |
| `POST …/:id/approve` | budget:approve | submitted → approved (autor ≠ aprovador) |
| `POST …/:id/reject` | budget:approve | submitted → rejected (`reason` obrigatório) |
| `POST …/:id/lock` | budget:approve | approved → locked (imutável por trigger) |

## Fechamento (laboratório)

| Método e rota | Permissão | Efeito |
|---|---|---|
| `GET /lab_omni_brl/close-runs` | read | períodos com o status do motor e do workflow + propostas de ajuste |
| `GET /lab_omni_brl/close-runs/:period` | read | estado, última checagem, ajustes, trilha |
| `POST …/:period/adjustments` | close:prepare | `{ lines: [{account_code, debit_cents, credit_cents, reason}] }`, precisa estar balanceado |
| `POST …/:period/adjustments/:id/approve\|reject` | close:approve | autor ≠ aprovador |
| `POST …/:period/validate` | close:prepare | roda `close-recheck` com os ajustes aprovados → `reconciled` ou `validating` |
| `POST …/:period/close` | close:approve | só se `reconciled` e sem falha crítica |
| `POST …/:period/reopen` | close:reopen | `reason` com no mínimo 10 caracteres |

## Ações (business partnering simulado)

| Método e rota | Permissão |
|---|---|
| `GET /:caseId/actions` | read |
| `POST /:caseId/actions` | actions:write |
| `PATCH /:caseId/actions/:id` | actions:write (concluir exige evidência) |
| `GET/POST /:caseId/actions/:id/comments` | read / comment |

## Evidência

O roteiro `apps/api/scripts/fpa-smoke.mjs` percorre todo o fluxo acima com as quatro personas
(55 passos). A execução real de 2026-11-30 está em
[`evidence/api_smoke.json`](evidence/api_smoke.json): 55/55 OK. A latência está em
[`evidence/api_latency.json`](evidence/api_latency.json).
