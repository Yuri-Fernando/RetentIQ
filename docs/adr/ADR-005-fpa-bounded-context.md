# ADR-005 — Retail FP&A como bounded context dentro do RetentIQ

- **Status:** Aceito
- **Data:** 2026-11-30
- **Contexto do processo:** laboratório de portfólio (decisão do autor; não houve
  comitê de arquitetura real)
- **Relacionados:** [ADR-002](ADR-002-cqrs-read-models.md), [ADR-003](ADR-003-keep-nextjs.md),
  [ADR-004](ADR-004-dimensional-model.md), [docs/fpa/ARCHITECTURE.md](../fpa/ARCHITECTURE.md)

## Contexto

A v2.2.0 tem: ETL UCI (GBP) → warehouse SQLite estrela → ML (churn, demanda,
recomendação) → API Express (JWT, REST/GraphQL) → Next.js. `data-platform/revenue/`
e `experimentation/` são bibliotecas Python standalone, sem rota HTTP.

A especificação de escopo pede um módulo de
FP&A comercial de varejo (DRE, budget, forecast, variance/PVM, rentabilidade,
campanhas, fechamento, business partnering, benchmark CVM, Excel/BI) com casos de
dados **segregados**: UCI (GBP, observado), Olist (BRL, observado), laboratório
omnichannel (BRL, sintético) e CVM/RI (BRL, demonstrações públicas).

## Decisão

1. **Pacote Python `data-platform/fpa/`** (mesmo padrão de `revenue/`): é a
   **única fonte de cálculo financeiro**. Dinheiro em centavos inteiros
   (`int`) e `Decimal`/`Fraction` nos cálculos exatos (PVM); nunca `float` para
   totais publicados.
2. **Warehouse FP&A separado: `data-platform/warehouse/fpa.db`** (SQLite, gerado e
   git-ignored). Não altera o `retentiq.db` legado (UCI é lido dele, read-only).
   Toda tabela de fato e de snapshot tem `case_id`; nenhuma query soma casos.
3. **Snapshots imutáveis** (`fpa_run`, `fact_metric_snapshot`) com `run_id`,
   `case_id`, `dataset_hash`, `policy_version`, `cutoff`, `scenario_id`,
   `currency`. A API lê snapshots; não recalcula nada em TypeScript.
4. **API: novo router `/api/fpa/v1`** no Express existente, atrás do mesmo JWT,
   com RBAC por papel (claim `role` no token). Estado de workflow (versões de
   budget, aprovações, ações, fechamentos) num banco gravável próprio
   `apps/api/data/fpa_state.db`, no mesmo padrão de `appDb.ts`.
5. **Cálculos sob demanda** (what-if de budget, simulação de campanha) rodam o
   CLI Python via `execFile` (sem shell), payload JSON validado por zod e enviado
   por stdin, com timeout e registro de job (`queued/running/succeeded/failed`).
   Sem FastAPI e sem serviço novo.
6. **Web: rota `/fpa/*`** no Next.js existente (App Router), sem tocar nas páginas
   de churn/retenção.

## Alternativas consideradas

- **FastAPI para o motor financeiro**: rejeitado. É um serviço a mais para operar,
  e a especificação proíbe novos serviços sem necessidade.
- **Calcular no TypeScript**: rejeitado. Criaria um segundo motor divergente.
- **Escrever no `retentiq.db`**: rejeitado. O warehouse UCI é reconstruído pelo
  ETL legado e tem schema versionado com drift check no CI.
- **PostgreSQL obrigatório**: rejeitado para o MVP local. O DDL do FP&A é escrito
  em SQL portável, e o PostgreSQL fica como evolução.

## Consequências

- `+` Isolamento: o legado continua idêntico e a suíte antiga roda sem mudanças.
- `+` Os números do dashboard, do Excel e do BI saem do mesmo `run_id`.
- `−` Dois arquivos SQLite novos para gerenciar (gerados, fora do Git).
- `−` O what-if depende de Python instalado na máquina da API (documentado no RUNBOOK).
