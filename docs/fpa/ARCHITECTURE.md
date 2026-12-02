# Arquitetura — Retail FP&A & Commercial Intelligence

Decisão registrada em [ADR-005](../adr/ADR-005-fpa-bounded-context.md). O RetentIQ original
(ETL UCI, churn, demanda, recomendação, revenue SaaS, experimentação, Kanban) continua
intacto. O FP&A é um bounded context ao lado dele.

```mermaid
flowchart LR
  subgraph Fontes
    UCI[(retentiq.db legado<br/>UCI · GBP · read-only)]
    OL[Olist CSVs<br/>Kaggle CLI oficial]
    CVM[CVM DFP/ITR + cadastro<br/>dados.cvm.gov.br]
    LAB[Gerador sintético<br/>seed + versão]
  end
  subgraph "data-platform/fpa (motor único, Python)"
    SRC[sources/*<br/>fetch seguro + manifest + schema]
    QG{gates de qualidade<br/>críticos bloqueiam}
    WH[(warehouse/fpa.db<br/>case_id em tudo)]
    ENG[pnl · variance/PVM · planning · forecast<br/>profitability · viability · closing]
    SNAP[(fpa_run + fact_metric_snapshot<br/>imutáveis)]
    JOBS[jobs: scenario · campaign<br/>close-recheck · import-assumptions]
    REP[reporting: xlsx · BI · pptx · html]
  end
  subgraph "apps/api (Express, JWT)"
    R[/api/fpa/v1<br/>RBAC + zod/]
    ST[(fpa_state.db<br/>workflow + auditoria)]
  end
  WEB[apps/web /fpa/*<br/>12 páginas Next.js]
  UCI & OL & CVM & LAB --> SRC --> QG --> WH --> ENG --> SNAP
  SNAP --> R --> WEB
  R -- execFile sem shell, JSON por stdin --> JOBS --> ENG
  R <--> ST
  SNAP --> REP
```

## Camadas

| Camada | Onde | Responsabilidade |
|---|---|---|
| Ingestão | `fpa/sources/` (`fetch`, `uci`, `olist`, `cvm`, `synthetic_retail`) | allowlist de hosts, timeout/retry, escrita atômica, SHA-256, ZIP sem traversal, manifest por fonte, validação de schema |
| Warehouse | `fpa/sql/schema_fpa.sql`, `fpa/warehouse.py` | dimensões e fatos com `case_id`; CHECKs (identidade da receita líquida, débito/crédito ≥ 0); carga atômica por caso com conferência de COUNT |
| Motor | `pnl`, `variance`, `planning`, `forecast`, `profitability`, `viability`, `closing` | **única fonte de cálculo financeiro** |
| Publicação | `pipeline.py`, `pipeline_real.py` | run com `run_id`, `dataset_hash`, `policy_version`, `code_version`, `cutoff`, `currency`; snapshots imutáveis por trigger; quality gates |
| Jobs | `jobs.py` + `cli.py` | cálculos sob demanda com validação rígida de entrada (faixas, allowlist de chaves, regex) |
| API | `apps/api/src/routes/fpa.ts`, `src/fpa/*` | leitura de snapshots, workflow (budget, fechamento, ações), RBAC, trilha append-only, executor de jobs |
| Web | `apps/web/app/fpa/*`, `components/fpa/*` | 12 páginas; o cabeçalho global mostra caso, moeda, período, corte, run, selo de origem e limitações |
| Exportação | `reporting.py` | workbook, star schema CSV/Parquet + DAX + Power Query, PPTX e HTML do mesmo run |

## Modelo de dados (resumo)

- **Dimensões:** `dim_case`, `dim_source`, `dim_metric_provenance`, `dim_account` (hierarquia por
  template), `dim_product`, `dim_store`.
- **Fatos:**
  - `fact_retail_sales` (grão mês × SKU × loja × canal), `fact_opex`, `fact_gl` (partidas
    dobradas), `fact_inventory` (snapshot mensal), `fact_campaign_cost`;
  - `fact_order_item` e `fact_order_payment` (**grãos separados**);
  - `fact_public_statement` (entidade + escopo + período + conta + versão + data de publicação).
- **Planejamento:** `plan_version`, `fact_plan`, `fact_plan_driver`, `fact_plan_fixed`,
  `fact_driver_assumption`.
- **Publicação:** `fpa_run`, `fact_metric_snapshot`, `fpa_quality_check`.
- **Imutabilidade:** triggers barram UPDATE/DELETE em versão aprovada/travada, mudança de estado
  de versão travada e qualquer alteração em snapshot publicado.

## RBAC (personas fictícias)

| Papel | Pode |
|---|---|
| `viewer` | ler |
| `fpa_analyst` | ler, what-if, criar/editar draft, submeter, preparar fechamento (validar, propor ajuste), ações, comentar |
| `commercial_manager` | ler, what-if, submeter, ações, comentar |
| `controller` | ler, aprovar/rejeitar/travar budget, aprovar ajustes, fechar e reabrir período, ações, comentar |
| `admin` | tudo (o usuário demo existente) |

Segregação de funções: o autor de uma versão não a aprova; quem propõe um ajuste não o aprova.

## Segurança

- JWT existente; tokens antigos sem papel caem para `viewer`.
- Validação zod (`strict`) em todos os payloads.
- `execFile` com argumentos fixos e sem shell.
- Limite de payload de 100 kB (2 MB só na importação de premissas).
- Rate limit global existente.
- Download de exportação só de arquivos listados no manifesto, sem caminho arbitrário.
- Stack trace do motor não é devolvido ao cliente.
- Nenhuma credencial no código: o token Kaggle é lido do ambiente ou do arquivo do usuário e
  nunca é registrado.
