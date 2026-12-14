# 📈 RetentIQ — inteligência de receita, retenção e FP&A comercial, do dado bruto à decisão de negócio

### Python · TypeScript · Node.js · Express · Next.js · GraphQL · Kafka · RabbitMQ · CQRS · scikit-learn · statsmodels · SQLite/PostgreSQL · Redis · Docker · Prometheus · Playwright

[![ci](https://github.com/Yuri-Fernando/retentiq/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuri-Fernando/retentiq/actions/workflows/ci.yml)
![testes python](https://img.shields.io/badge/testes%20python-208%20passed%20%2B%206%20skip-0a8a0a)
![e2e](https://img.shields.io/badge/E2E%20FP%26A-4%2F4-0a8a0a)
![smoke api](https://img.shields.io/badge/smoke%20API-55%2F55-0a8a0a)
![PVM](https://img.shields.io/badge/PVM-fecha%20ao%20centavo-2a78d6)
![qualidade](https://img.shields.io/badge/regras%20de%20qualidade-30-0a8a0a)
![p95](https://img.shields.io/badge/p95%20snapshots-%E2%89%A4180%20ms-c8742a)
![versão](https://img.shields.io/badge/vers%C3%A3o-v2.3.0-4a5563) ![license](https://img.shields.io/badge/license-MIT-4a5563)

## Status

🟡 **Em desenvolvimento — v2.3.0.** A aplicação está completa e funcional localmente. Pipeline de
dados, modelos de ML, API, dashboard, camada event-driven/CQRS, experimentação, métricas de
receita SaaS, administração e modelagem de dados e, nesta versão, o módulo **Retail FP&A &
Commercial Intelligence** foram implementados e testados de ponta a ponta.

Resultado da regressão de 2026-12-02:
- 208 testes Python passaram e 6 foram pulados (PostgreSQL de laboratório).
- vitest 12/12 e build de produção do dashboard OK.
- E2E Playwright 4/4 e smoke da API 55/55.

Falta o deploy num provedor de nuvem.

| Área | Estado | Evidência |
|---|---|---|
| ETL → Data Warehouse dimensional (UCI, dado real) | ✅ | 793.609 vendas, 30 regras de qualidade no CI |
| ML: churn · previsão de demanda · recomendação | ✅ | ROC-AUC 0,813 · MAPE 24,1% · 18.742 pares |
| API REST + GraphQL + WebSocket + fila | ✅ | Vitest, smoke da API |
| Dashboard Next.js + Kanban de retenção | ✅ | `next build`, Playwright |
| Event-driven (Kafka/RabbitMQ) + read models CQRS | ✅ | testes contra Redpanda + RabbitMQ reais |
| Experimentação (A/B, power, CUPED, mSPRT, Bayes, uplift) | ✅ | 30 testes vs. `statsmodels`/`scipy`/Monte Carlo |
| Receita SaaS (MRR/ARR/GRR/NRR, bridge) — sintético | ✅ | 26 testes, bridge exato mês a mês |
| Administração e modelagem de dados (v2.2.0) | ✅ | schema físico íntegro, dicionário gerado, CR-001, laboratório PostgreSQL 16 |
| **Retail FP&A — motor financeiro** (v2.3.0) | ✅ | 108 testes, golden cases de PVM exatos |
| **Retail FP&A — dados públicos reais** (v2.3.0) | ✅ | Olist (Kaggle), UCI e CVM DFP/ITR ingeridos e conciliados |
| **Retail FP&A — API, workflow e dashboard** (v2.3.0) | ✅ | smoke 55/55 · E2E 4/4 · 20 screenshots |
| Retail FP&A — Excel/Power BI/pacote executivo | 🟡 | gerados e conferidos em Python; recálculo nativo do Excel e PBIX **não validados** |
| Deploy em nuvem pública | 🗺️ | planejado (ver `ROADMAP.md`) |

---

## Descrição / Contexto

O RetentIQ é uma plataforma full-stack de inteligência de receita para varejo e e-commerce.
Ela cobre o caminho completo:

```mermaid
flowchart LR
    n0["Ingestão de<br/>dados públicos"]
    n1["Data Warehouse<br/>dimensional"]
    n2["Modelos de ML e<br/>motor financeiro"]
    n3["API<br/>REST · GraphQL · WebSocket · jobs"]
    n4["Dashboard web"]
    n5["Observabilidade"]
    n6["Testes automatizados"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```

O produto responde a dois conjuntos de perguntas:

1. **Receita e retenção** (pipeline original):
   - Quanto a loja fatura?
   - Quais clientes têm risco de cancelar?
   - Quanto se deve esperar vender?
   - O que oferecer a um cliente em risco?
2. **Planejamento financeiro comercial** (módulo FP&A, v2.3.0):
   - Como está o resultado contra o orçamento?
   - O desvio veio de preço, volume, mix ou custo?
   - Qual a margem por categoria, canal e loja?
   - Uma campanha se paga?
   - O mês pode ser fechado?
   - Como a empresa se compara a pares listados na CVM?

É uma peça de portfólio construída com o mesmo cuidado de um sistema real:
- validação de dados com gates que bloqueiam publicação;
- dinheiro em centavos inteiros;
- separação rígida entre dado observado, derivado e sintético;
- controle de acesso por papel e trilha de auditoria;
- testes em todas as camadas.

---

## 🧭 Origem do Projeto

O RetentIQ começou como um único produto de dados ponta a ponta, em vez de projetos isolados.
Ele combina engenharia full-stack (autenticação, tempo real, filas, APIs, testes, CI/CD) com
engenharia e ciência de dados (ETL, modelagem dimensional, ML, estatística) no mesmo domínio de
negócio. As decisões que definiram a construção:

1. **Domínio único: varejo/e-commerce, receita e clientes.** Toda peça técnica precisa servir a
   uma pergunta de negócio desse domínio, e nenhuma ferramenta entra sem finalidade explicável.
2. **Dado real no núcleo.** O UCI Online Retail II foi escolhido por ser público, não exigir
   credenciais e ser rico o bastante para sustentar as análises sem inventar colunas.
3. **Funil de retenção** (alto risco → contatado → em andamento → resolvido) como espinha do
   módulo de ações, ligando o modelo de churn a uma ação concreta (win-back recomendado).
4. **Bibliotecas de cálculo em Python, produto em TypeScript.** Estatística e finanças ficam em
   Python (`experimentation/`, `revenue/`, `fpa/`); a API e a web consomem os resultados.
5. **v2.2.0:** a engenharia reversa do próprio warehouse revelou 13 incompatibilidades entre o
   SQLite e o DDL PostgreSQL "equivalente". Daí nasceu a camada de administração e modelagem de
   dados.
6. **v2.3.0:** o módulo de FP&A comercial foi construído como bounded context separado
   ([ADR-005](docs/adr/ADR-005-fpa-bounded-context.md)), com quatro casos de dados segregados e
   um único motor de cálculo.

**Plano em fases com gates de evidência:** cada fase só foi marcada como concluída com teste
executado e evidência versionada. O FP&A seguiu as fases F0 (baseline e ADR) a F9 (hardening e
documentação), com checkpoint em
[`docs/fpa/IMPLEMENTATION_STATE.md`](docs/fpa/IMPLEMENTATION_STATE.md). O histórico completo de
decisões está em [`docs/HISTORICO.md`](docs/HISTORICO.md).

---

## 🎯 Objetivo

- Demonstrar um pipeline de dados completo, com dataset real, do bruto à decisão de negócio.
- Construir a aplicação inteira (frontend, backend, ML, infraestrutura) com validação de dados,
  testes automatizados, tratamento de erro e observabilidade, não só o caminho feliz.
- Demonstrar rigor estatístico de experimentação de produto (A/B sem inflar falso-positivo,
  CUPED, inferência bayesiana, uplift) e de métricas de receita recorrente.
- Implementar FP&A comercial de varejo verificável:
  - DRE gerencial;
  - budget por drivers com aprovação e trava;
  - rolling forecast com backtest honesto;
  - variance e preço-volume-mix exatos ao centavo;
  - rentabilidade, viabilidade de campanhas, fechamento com conciliação;
  - benchmark com demonstrações públicas da CVM.
- Manter **proveniência por métrica** (real, derivado, sintético, misto, indisponível) e nunca
  somar casos, moedas ou fontes incompatíveis.

---

## 🔬 Linha de Desenvolvimento

- ETL e modelagem dimensional (esquema estrela) sobre dataset real de e-commerce.
- Machine Learning aplicado a negócio (churn, séries temporais, recomendação).
- Arquitetura orientada a eventos e CQRS (Kafka/RabbitMQ, read models materializados).
- Experimentação de produto e inferência causal (A/B, power, CUPED, testes sequenciais, Bayes, uplift).
- Métricas de receita SaaS (MRR/ARR, GRR/NRR, cohorts, revenue bridge, cenários).
- Administração de dados (modelagem em 3 níveis, dicionário, linhagem, controle de mudanças, LGPD).
- **FP&A comercial de varejo:**
  - DRE com convenção de sinais;
  - PVM exato e bridge de margem;
  - planejamento driver-based (bottom-up × top-down);
  - forecast com validação temporal;
  - rateio explícito, unit economics, VPL/TIR;
  - fechamento e controladoria;
  - ingestão de dados públicos brasileiros (Kaggle/Olist e CVM).
- Engenharia full-stack (RBAC, workflow com segregação de funções, jobs seguros, dashboards, E2E).

---

## 🏗️ Arquitetura

### Sistema

```text
                    FONTES PÚBLICAS E LABORATÓRIO
  UCI Online Retail II (GBP)   Olist/Kaggle (BRL)   CVM DFP/ITR (BRL)   Gerador sintético (BRL)
              │                       │                     │                     │
              ▼                       ▼                     ▼                     ▼
   ETL legado (pandas)         fetch seguro: allowlist de hosts · SHA-256 · escrita atômica ·
   DW estrela + 30 regras      ZIP sem path traversal · manifest por fonte · validação de schema
              │                                    │
              │                                    ▼
              │                   gates de qualidade (críticos bloqueiam publicação)
              │                                    │
              ├──────────────► retentiq.db         ▼
              │                (read-only p/ FP&A) fpa.db — case_id em toda tabela, CHECK, triggers
              │                                    │
   ┌──────────┼──────────┐                         ▼
   ▼          ▼          ▼              MOTOR FINANCEIRO ÚNICO (Python, data-platform/fpa)
 Churn    Demanda   Recomendação     DRE · PVM · budget · forecast · rentabilidade · viabilidade · fechamento
 (RF/RFM) (Holt-W.) (coocorrência)                 │
   └──────────┬──────────┘                         ▼
              │                    snapshots imutáveis (run_id · dataset_hash · policy_version)
              ▼                                    │
   API Node.js/TypeScript (Express) ◄──────────────┘
   REST · GraphQL · WebSocket · BullMQ/Redis · /metrics · /api/fpa/v1 (JWT + RBAC + workflow)
              │                 └── jobs Python via execFile sem shell (what-if, campanha,
              │                     importação .xlsx, rechecagem de fechamento)
      ┌───────┴────────┐
      ▼                ▼
 Web Next.js        platform/ (event-driven + CQRS)
 Dashboard · Kanban bus Kafka/RabbitMQ · read models
 · 12 páginas /fpa
      │
 Excel · Power BI (CSV/Parquet + DAX + M) · PPTX · HTML  ← mesmo run_id

 (bibliotecas Python standalone: experimentation/ · data-platform/revenue/)
```

### Bounded context de FP&A

```mermaid
flowchart LR
  subgraph Fontes
    UCI[(retentiq.db · GBP)]
    OL[Olist · Kaggle CLI]
    CVM[CVM DFP/ITR + cadastro]
    LAB[Gerador sintético]
  end
  SRC[sources/* + manifest] --> QG{gates de qualidade}
  UCI & OL & CVM & LAB --> SRC
  QG --> WH[(fpa.db)] --> ENG[motor: pnl · variance · planning · forecast · profitability · viability · closing]
  ENG --> SNAP[(snapshots imutáveis)] --> API[/api/fpa/v1 · RBAC/] --> WEB[Next.js /fpa]
  API -- execFile + JSON por stdin --> JOBS[jobs] --> ENG
  API <--> ST[(fpa_state.db · workflow + auditoria append-only)]
  SNAP --> REP[Excel · BI · PPTX · HTML]
```

### Módulos

| Módulo | Função | Teste |
|---|---|---|
| `data-platform/ingestion/` | ETL xlsx (ou fixture) → Data Warehouse dimensional | `test_etl_fixture.py` + 30 regras |
| `data-platform/quality/` | 30 regras de qualidade com severidade | `test_quality_checks.py` |
| `data-platform/governance/` | engenharia reversa, schema diff, dicionário, privacidade, laboratório PostgreSQL, benchmark | 28 testes (6 contra PostgreSQL 16) |
| `data-platform/ml/` | churn (RF/RFM), demanda (Holt-Winters), recomendação | métricas reais sobre o UCI |
| `experimentation/` | A/B, power, CUPED, mSPRT, Bayes, uplift | 30 testes |
| `data-platform/revenue/` | MRR/ARR, GRR/NRR, cohorts, bridge, forecast, cenários | 26 testes |
| `data-platform/fpa/money.py`, `provenance.py` | centavos, HALF_UP, N/A ≠ 0; origens e guarda de segregação de casos | `test_core_finance.py` |
| `data-platform/fpa/pnl.py` | DRE com sinais; templates por caso (laboratório, UCI, Olist) | `test_core_finance.py`, integração |
| `data-platform/fpa/variance.py` | desvios, materialidade, PVM exato (`Fraction`), bridge de lucro bruto | `test_variance_pvm.py` (34, com golden e property-based) |
| `data-platform/fpa/planning.py` | árvore de drivers, budget bottom-up/top-down, what-if, rolling forecast | `test_forecast_planning.py` |
| `data-platform/fpa/forecast.py` | naive/seasonal naive/ETS, rolling-origin, campeão por WAPE, intervalos calibrados | `test_backtest_has_no_leakage` e outros |
| `data-platform/fpa/viability.py`, `profitability.py` | ROI/ROAS/break-even/VPL/TIR/payback; rentabilidade, ABC, rateio exato | `test_core_finance.py` |
| `data-platform/fpa/closing.py` | 10 checagens de fechamento (GL × subledgers, estoque) e conciliação Olist | integração |
| `data-platform/fpa/sources/` | fetch seguro, adaptadores UCI/Olist/CVM, gerador sintético | `test_sources.py`, `test_real_data_optional.py` |
| `data-platform/fpa/pipeline*.py`, `warehouse.py`, `jobs.py`, `reporting.py`, `cli.py` | publicação com gates, jobs validados, exportações | `test_pipeline_integration.py` (15) |
| `apps/api` | REST + GraphQL + WebSocket + fila + `/api/fpa/v1` (RBAC, workflow, jobs) | Vitest (12) + smoke 55/55 |
| `apps/web` | dashboard, Kanban, PWA, 12 páginas `/fpa` | `next build`, Playwright (E2E FP&A 4/4) |
| `platform/messaging`, `platform/read-models` | bus event-driven, read model CQRS | testes contra brokers reais |

---

## ⚙️ Funcionamento

### Pipeline de receita e retenção

1. O ETL lê o xlsx do UCI Online Retail II (com SHA-256 do arquivo), limpa, deduplica, aplica o
   DDL físico versionado e grava a trilha `etl_load_audit`.
2. `quality/checks.py` roda 30 regras e falha com código 1 se uma regra crítica quebrar.
3. Os modelos de ML geram scores de churn, previsão de demanda e recomendações.
4. A API expõe tudo via REST/GraphQL, emite alertas de churn por WebSocket e processa a fila de
   win-back.
5. O dashboard mostra KPIs, gráficos e o Kanban de ações de retenção (chat em tempo real, notas,
   funil).

### Módulo de FP&A

1. **Ingestão.**
   - `fpa/cli.py fetch` baixa a CVM (DFP/ITR + cadastro) e o Olist (CLI oficial do Kaggle) com
     manifesto e SHA-256.
   - O UCI é lido do warehouse legado em modo somente leitura.
   - O laboratório sintético é gerado com seed fixa.
2. **Publicação.** `fpa/cli.py build` valida cada caso com gates (identidade da receita líquida,
   chaves, órfãos, escala CVM, soma dos trimestres = anual etc.). Só então grava o `fpa.db` e
   publica snapshots imutáveis com `run_id`.
3. **Cálculo.** Tudo sai do motor Python:
   - DRE por mês, YTD e outlook;
   - budget FY2026 travado e FY2027 em draft;
   - forecast de 18 meses;
   - pontes PVM;
   - rentabilidade por categoria, canal, loja e SKU;
   - campanhas;
   - fechamento dos 36 meses do laboratório.
4. **Consumo.** A API serve os snapshots. O what-if, a simulação de campanha, a importação de
   premissas `.xlsx` e a rechecagem de fechamento rodam como jobs Python (`execFile` sem shell,
   payload validado por zod).
5. **Workflow.**
   - Budget: draft → submitted → approved → locked, com o autor impedido de aprovar a própria
     versão.
   - Fechamento: validar → propor ajuste balanceado → aprovação por outra pessoa → revalidar →
     fechar → reabrir só com motivo.
   - Ações de business partnering com hipótese, dono, prazo e evidência obrigatória.
6. **Saídas.** As 12 páginas `/fpa` mostram caso, moeda, período, corte, run e selo de origem.
   `fpa/cli.py export` gera Excel, pacote de BI, PPTX e HTML do mesmo run.

Fluxo ponta a ponta de fechamento (executado no E2E):

```mermaid
flowchart TB
    n0["Analista valida ago/2026<br/>do laboratório"]
    n1["Motor detecta lançamentos idênticos<br/>e propõe o estorno balanceado"]
    n2["Analista propõe o ajuste"]
    n3["Controller aprova"]
    n4["Revalidação com o ajuste<br/>reconciled"]
    n5["Controller fecha<br/>trilha append-only"]
    n0 -->|"C02/C03 falham"| n1
    n1 --> n2
    n2 -->|"autor ≠ aprovador"| n3
    n3 --> n4
    n4 --> n5
```

C02/C03 falham porque a receita do GL ≠ subledger (lançamento duplicado injetado).

---

## 💹 Retail FP&A & Commercial Intelligence (v2.3.0)

Documentação completa em [`docs/fpa/`](docs/fpa/README.md). Os dados da Magazine Luiza e do
Grupo Casas Bahia são **demonstrações públicas da CVM**, usadas como referência de mercado. Não
há vínculo nem uso de dado interno de nenhuma empresa.

| Caso | Origem | Moeda | O que demonstra |
|---|---|---|---|
| A — UCI Online Retail II | real observado | GBP | receita de transações conciliada com a baseline do legado; PVM YoY por stock code; forecast mensal |
| B — Olist Brazilian E-Commerce | real observado (Kaggle, CC BY-NC-SA 4.0) | BRL | GMV, frete e pagamentos em grãos separados; rateio exato do pagamento; conciliação pedidos × itens × pagamentos; PVM YoY; forecast. Sem receita líquida e sem CMV (N/A) |
| C — Varejo omnichannel de laboratório | **sintético** (seed 42) | BRL | DRE até o lucro líquido, budget travado + draft, rolling forecast, PVM e bridge de margem, rentabilidade, campanhas, fechamento com GL em partidas dobradas e 5 anomalias injetadas com gabarito |
| D — CVM DFP/ITR | real público (ODbL) | BRL | DRE consolidada da Magazine Luiza e do Grupo Casas Bahia (em recuperação judicial); trimestres derivados e validados; benchmark de razões; projeção autoral de cenários |

**Regras que o código garante:**
- Casos nunca são somados (`case_id` em toda tabela e um guarda que proíbe a operação).
- Não há conversão de moeda implícita.
- Ausência não vira zero (N/A com motivo).
- Percentuais são ponderados.
- O budget aprovado é imutável por trigger.
- O snapshot publicado é imutável.
- O caso real nunca cai para fixture sem pedido explícito.

---

## 🗄️ Modelagem e Governança de Dados (v2.2.0)

Pacote de administração de dados com código, testes e evidências. Entradas recomendadas:
[matriz de rastreabilidade](docs/data-governance/TRACEABILITY.md) e
[caso técnico](docs/data-governance/PORTFOLIO_CASE.md).

| Achado (v2.1.0) | Como foi descoberto | Consequência |
|---|---|---|
| Warehouse SQLite sem PK, FK, UNIQUE, NOT NULL e sem a view `vw_customer_kpis` | engenharia reversa dos catálogos SQLite × PostgreSQL | [13 diferenças incompatíveis](docs/data-governance/evidence/baseline-v2.1.0-schema-diff.md) |
| Job de qualidade do CI pulava os checks | leitura do `ci.yml` | CI sempre verde sem validar nada |
| ETL imprimia "[OK]" com check falhando | leitura do `main()` | falhas passavam despercebidas |

```mermaid
erDiagram
    dim_customer ||--o{ fact_sales : "customer_id"
    dim_product  ||--o{ fact_sales : "stock_code"
    dim_country  ||--o{ fact_sales : "country_id"
    dim_date     ||--o{ fact_sales : "date_id"
    fact_sales {
        integer sale_id PK
        text invoice "dimensão degenerada"
        integer quantity "CHECK > 0"
        real revenue "quantity x price"
    }
```

| Tema | Onde |
|---|---|
| Modelagem conceitual, lógica e física; normalização; ADR-004 | [docs/data-governance/](docs/data-governance/README.md) |
| Dicionário gerado do catálogo, glossário, catálogo, linhagem | [dicionário](docs/data-governance/data-dictionary.csv) · [linhagem](docs/data-governance/data-lineage.md) |
| Engenharia reversa, schema diff, ferramenta CASE (`@dbml/cli`) | [`governance/`](data-platform/governance/) · [evidências](docs/data-governance/evidence/case-tool/) |
| Controle de mudanças (CR-001 com up/down) e rollback | [processo](docs/data-governance/change-control.md) |
| Privacidade, acesso por papel, pseudonimização HMAC | [classificação](docs/data-governance/data-classification.md) · [acesso](docs/data-governance/access-matrix.md) |
| Segurança (STRIDE, riscos, ISO 27001/NIST CSF/LGPD) | [docs/security/](docs/security/) |

---

## 🧠 Verificação / Modelagem

| Camada | O que prova | Resultado |
|---|---|---|
| Qualidade de dados (30 regras) | schema, PK/FK, domínios, reconciliação origem → warehouse | carga real: 28 OK + 1 aviso esperado |
| Laboratório PostgreSQL 16 | DDL × modelo, CR-001 up/down, papéis | 6/6 |
| Churn | classificação sem vazamento (snapshot + holdout futuro) | precision 0,782 · recall 0,791 · F1 0,787 · ROC-AUC 0,813 |
| Previsão de demanda | holdout real de 30 dias | MAE 13.758 · RMSE 28.347 · MAPE 24,1% |
| `experimentation/` | contra implementações independentes | z-test = `statsmodels` a 1e-9; mSPRT com 2.000 streams Monte Carlo |
| `revenue/` | identidade do bridge de MRR | exata mês a mês |
| **FP&A — PVM** | golden cases independentes da especificação | base 1.400 → 1.880 = volume +280, mix +220, preço −20 (Δ 480); variante Δ 560 = +280/+320/−40 — ambos exatos em centavos |
| **FP&A — PVM property-based** | 25 sementes aleatórias com itens novos, descontinuados e valor sem quantidade | o bridge sempre fecha; arredondamento ≤ 3 centavos e explícito |
| **FP&A — DRE × subledger** | receita bruta, receita líquida e CMV do laboratório | iguais ao centavo |
| **FP&A — UCI × baseline** | receita do warehouse FP&A × README v2.2.0 | −2 centavos (arredondamento linha a linha do `REAL` legado; tolerância 100) |
| **FP&A — CVM** | Q1+Q2+Q3+Q4 derivados = DFP anual | diferença 0 em todas as contas × exercícios verificados |
| **FP&A — forecast** | rolling-origin sem vazamento (teste altera o futuro e confere que o passado não muda) | laboratório: WAPE 3,4% vs 10,6% do seasonal naive |
| **FP&A — imutabilidade** | triggers em budget travado e snapshot publicado | UPDATE/DELETE rejeitados (teste) |
| **FP&A — segurança dos jobs** | injeção SQL, chaves não permitidas, faixas, path traversal em ZIP | todos rejeitados (testes) |
| **API FP&A** | RBAC, segregação de funções, workflow completo com 4 personas | smoke 55/55 ([evidência](docs/fpa/evidence/api_smoke.json)) |
| **Web FP&A** | fluxo pela interface (Chromium headless) | E2E 4/4 ([resultado](docs/fpa/evidence/e2e_results.json)) |

**Não verificado nesta revisão:**
- recálculo nativo do workbook Excel (não havia Excel nem LibreOffice; a paridade foi emulada em
  Python);
- PBIX no Power BI Desktop;
- conferência CVM × site de RI;
- perfil `large` do gerador sintético.

---

## 🧪 Desenvolvimento Experimental

```mermaid
flowchart LR
    n0["Baseline<br/>100 passed"]
    n1["ADR"]
    n2["Ingestão real"]
    n3["Motor +<br/>golden tests"]
    n4["API + RBAC"]
    n5["Web"]
    n6["E2E"]
    n7["Regressão<br/>208 passed"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```

**Achados reais (não plantados):**

| Bug / hipótese | O que foi testado | Causa real | Correção |
|---|---|---|---|
| `dim_product` reportava 4.631 linhas mas ficava com 0 | carga inicial do DW | falha silenciosa do `pandas.to_sql` | checagem pós-insert de `COUNT(*)` |
| `DELETE` de card do Kanban quebrava com comentários | teste ponta a ponta do Kanban | FK real bloqueando o comportamento documentado | vínculo lógico sem constraint |
| DDL PostgreSQL "equivalente" ao SQLite (v2.2.0) | engenharia reversa + diff | `to_sql(replace)` criava tabelas sem restrições | DDL aplicado pelo ETL + diff no CI |
| CI de qualidade sempre verde (v2.2.0) | leitura do `ci.yml` | o job pulava os checks | fixture determinística |
| **PVM perdia valor** (v2.3.0) | teste property-based (falhou em 8 de 25 sementes) | item com quantidade 0 e valor ≠ 0 não caía em nenhum efeito | linha explícita "Valor sem quantidade" |
| **Margem bruta negativa no gerador** (v2.3.0) | smoke do gerador | razão de custo aplicada sobre preço bruto, antes de tributos | custo sobre preço líquido; recalibração |
| **GL duplicado desbalanceado** (v2.3.0) | checagem de partidas dobradas | a anomalia duplicava só 2 linhas do lançamento | duplica o lançamento inteiro (erro aparece só na conciliação, como num caso real) |
| **Jan/2017 do Olist marcado como incompleto** (v2.3.0) | inspeção do snapshot | regra baseada em volume (é rampa de crescimento) | regra por cobertura de dias com compra |
| **Crash nativo da API** (v2.3.0) | benchmark de latência | Node 24 + better-sqlite3 11.10 finalizando statements no GC (`RemoveEnvironmentCleanupHook`) | cache de statements + cache de payload por `run_id` |
| **Benchmark medindo 429** (v2.3.0) | tamanho das respostas | rate limit de 120 req/min | script aguarda a janela e falha em qualquer status ≠ 200 |
| **Falso positivo no E2E** (v2.3.0) | E2E de fechamento | "pode fechar" casava por substring com um parágrafo da proposta | asserção com texto exato |
| `npm install` travava na pasta sincronizada | instalação direta no Google Drive | o cliente do Drive não aguenta milhares de arquivos pequenos | instalar fora e copiar `node_modules` |

Log cronológico completo em [`docs/HISTORICO.md`](docs/HISTORICO.md).

---

## 🛠️ Tecnologias

| Categoria | Tecnologia |
|---|---|
| **Linguagens** | Python 3.10, TypeScript, SQL, JavaScript |
| **Dados / ML** | pandas, numpy, scikit-learn, statsmodels (Holt-Winters/ETS, testes estatísticos), scipy, pyarrow, duckdb (disponível) |
| **Finanças / FP&A** | `decimal`/`fractions` para cálculo exato, motor próprio de DRE, PVM, drivers, VPL/TIR |
| **Experimentação** | testes z/t, power analysis, CUPED, mSPRT, A/B bayesiano, uplift/CATE |
| **Data Warehouse** | SQLite (`retentiq.db`, `fpa.db`), PostgreSQL 16 (laboratório), DDL com CHECK e triggers |
| **Fontes públicas** | UCI ML Repository, Kaggle (CLI oficial), Portal de Dados Abertos da CVM |
| **Backend** | Node.js, Express, GraphQL (`graphql-yoga`), Socket.io, BullMQ, Zod, JWT, better-sqlite3 |
| **Frontend** | Next.js 14 (App Router), React, Tailwind CSS, Recharts, SWR |
| **Exportação** | xlsxwriter (fórmulas, tabelas, validação, gráficos), openpyxl, python-pptx, DAX, Power Query M |
| **Event-driven / CQRS** | Kafka (`kafkajs`), RabbitMQ (`amqplib`), `node:sqlite` |
| **Observabilidade / Infra** | Prometheus, Grafana, Redis, Docker, Docker Compose |
| **Testes** | pytest (golden, property-based, integração), Vitest, Playwright |
| **Segurança** | pip-audit, Trivy, pseudonimização HMAC-SHA256, RBAC, segregação de funções |
| **CI/CD** | GitHub Actions (`data-platform` com FP&A, `data-model-postgres`, `security`, `api`, `web`, `platform`, `platform-integration`) |

---

## 📊 Resultados

### Pipeline principal (UCI Online Retail II, dado real)

| Métrica | Valor | Origem |
|---|---|---|
| Linhas lidas | 1.067.371 | log do ETL |
| Vendas válidas / cancelamentos | 793.609 / 18.688 | ETL v2.2.0 |
| Dimensões | 5.878 clientes · 4.631 produtos · 41 países | idem |
| Receita bruta / líquida de estornos | £ 17.685.460,64 / £ 16.593.393,01 | consulta ao warehouse |
| Churn (RF, janela 90 dias, 5.281 clientes) | ROC-AUC 0,813 · F1 0,787 | `ml/churn_model.py` |
| Demanda (739 dias, holdout 30) | MAPE 24,1% | `ml/demand_forecast.py` |
| Recomendação | 18.742 pares · 17.603 recomendações | `ml/recommendation.py` |

### Retail FP&A — dados reais (runs de 2026-11-30 e 2026-12-02)

| Caso | Indicador | Valor | Origem |
|---|---|---|---|
| Olist | pedidos · itens · linhas de pagamento | 99.441 · 112.650 · 103.886, sem perda no ETL | gate O01–O09 |
| Olist | pedidos com pagamento = itens + frete (±R$ 0,01) | 99,69% (diferenças: parcelamento e vouchers) | `closing.olist_reconciliation` |
| Olist | status | entregue 96.478 · em trânsito 1.729 · cancelado 625 · indisponível 609 | snapshot `overview` |
| Olist | forecast do GMV mensal (backtest) | naive vence: WAPE 8,6% vs 52,0% do seasonal naive (série em rampa) | `MODEL_CARD.md` |
| UCI | conciliação com a baseline | −2 centavos | gates U01–U04 |
| UCI | forecast da receita mensal | seasonal naive = ETS: WAPE 9,0% (naive 30,8%) | idem |
| CVM | receita líquida Magazine Luiza 2024 / 2025 | R$ 38.038,1 mi / R$ 38.703,4 mi (DFP consolidada) | `fact_public_statement` |
| CVM | margem bruta 2025: Magalu × Casas Bahia | 29,9% × 30,5% | snapshot `benchmark` |
| CVM | EBITDA **calculado** (EBIT + D&A da DFC) 2025 | Magalu 8,3% · Casas Bahia 8,2% da receita | idem (não é o ajustado divulgado) |

### Retail FP&A — laboratório sintético (empresa fictícia, perfil `medium`)

| Indicador (jan–out 2026) | Actual | Budget | Leitura |
|---|---|---|---|
| Receita líquida | R$ 58,49 mi | R$ 53,30 mi | volume +4,20 mi, mix −0,73 mi, preço +1,73 mi |
| Lucro bruto / margem | R$ 14,98 mi / 25,6% | R$ 13,15 mi / 24,7% | custo unitário −0,81 mi (choque injetado em Smartphones: −4,9 p.p.) |
| EBITDA gerencial | R$ 1,65 mi (2,8%) | R$ 0,51 mi (1,0%) | — |
| Forecast de volume | WAPE 3,4% · viés −2,8% | seasonal naive puro 10,6% | campeão por série: ETS 16 · seasonal naive 8 |
| Fechamento | 35 de 36 meses reconciliados | — | ago/2026 bloqueado (C02/C03) até o estorno aprovado |

> São números de dado sintético. Eles validam o motor e o fluxo, não o desempenho de uma empresa real.

### Desempenho local da API FP&A (Intel i5-9400F, sequencial, mesma máquina)

| Endpoint | Payload | p50 | p95 |
|---|---:|---:|---:|
| `/cases` | 4,4 kB | 48,6 ms | 92,2 ms |
| `/lab_omni_brl/snapshots/overview` | 15,6 kB | 32,1 ms | 104,5 ms |
| `/lab_omni_brl/snapshots/pnl` | 400 kB | 96,3 ms | 179,6 ms |
| `/lab_omni_brl/snapshots/variance` | 20,3 kB | 15,2 ms | 22,4 ms |
| `/olist_brl/snapshots/overview` | 11,2 kB | 46,0 ms | 114,6 ms |
| `/cvm_public_brl/snapshots/benchmark` | 2,3 kB | 15,3 ms | 20,3 ms |

Fonte: [`docs/fpa/evidence/api_latency.json`](docs/fpa/evidence/api_latency.json), com 80
requisições por endpoint, todas 200. Não é SLO de produção.

### Testes

| Suíte | Resultado (2026-12-02) |
|---|---|
| Python — legado (experimentação, revenue, ETL, qualidade, governança) | 100 passed + 6 skipped (PostgreSQL sem DSN) |
| Python — FP&A (`data-platform/tests/fpa`) | 108 passed |
| **Total Python** | **208 passed, 6 skipped** |
| API — Vitest | 12/12 (9 novos de workflow/RBAC) |
| API — smoke FP&A (4 personas) | 55/55 |
| Web — `next lint` + `next build` | OK (18 rotas) |
| Web — E2E Playwright FP&A | 4/4 |

---

## 🖼️ Evidências

Screenshots reais capturadas pelo E2E Playwright em 2026-12-02 (`docs/fpa/evidence/screenshots/`):

<p align="center">
  <a href="docs/fpa/evidence/screenshots/01-overview-lab.png"><img src="docs/fpa/evidence/screenshots/01-overview-lab.png" width="100%" alt="Overview executivo do laboratório"></a><br>
  <sub>Overview: KPIs YTD × budget, actual × budget × forecast, alertas como hipóteses, status de fechamento — selo SINTÉTICO no topo</sub>
</p>

<p align="center">
  <a href="docs/fpa/evidence/screenshots/05-variance.png"><img src="docs/fpa/evidence/screenshots/05-variance.png" width="49%" alt="Variance e PVM"></a>
  <a href="docs/fpa/evidence/screenshots/16-fechamento-fechado.png"><img src="docs/fpa/evidence/screenshots/16-fechamento-fechado.png" width="49%" alt="Fechamento"></a><br>
  <sub>Pontes PVM e de lucro bruto (efeito de custo unitário) · fechamento de ago/2026 após o ajuste aprovado, com trilha de auditoria</sub>
</p>

<p align="center">
  <a href="docs/fpa/evidence/screenshots/10-benchmark.png"><img src="docs/fpa/evidence/screenshots/10-benchmark.png" width="49%" alt="Benchmark CVM"></a>
  <a href="docs/fpa/evidence/screenshots/17-overview-olist.png"><img src="docs/fpa/evidence/screenshots/17-overview-olist.png" width="49%" alt="Olist"></a><br>
  <sub>Benchmark CVM (dados públicos) · Olist real: GMV, pedidos, lead time e meses incompletos marcados</sub>
</p>

| Evidência | Arquivo |
|---|---|
| Manifesto com SHA-256 de evidências, código, runs e fontes | [`docs/fpa/EVIDENCE_MANIFEST.json`](docs/fpa/EVIDENCE_MANIFEST.json) |
| Smoke da API (55 passos) | [`api_smoke.json`](docs/fpa/evidence/api_smoke.json) |
| E2E Playwright | [`e2e_results.json`](docs/fpa/evidence/e2e_results.json) |
| Latência | [`api_latency.json`](docs/fpa/evidence/api_latency.json) |
| As 20 screenshots | [`docs/fpa/evidence/screenshots/`](docs/fpa/evidence/screenshots/) |
| Diff do warehouse v2.1.0 × modelo | [baseline-v2.1.0-schema-diff.md](docs/data-governance/evidence/baseline-v2.1.0-schema-diff.md) |
| Benchmark PostgreSQL (planos e buffers) | [benchmark-2026-11-10.json](docs/data-governance/evidence/benchmark-2026-11-10.json) |
| Execuções do CI | [GitHub Actions](https://github.com/Yuri-Fernando/retentiq/actions/workflows/ci.yml) |

---

## 🚀 Aplicações

- Referência de pipeline de dados ponta a ponta para e-commerce (ETL → DW → ML → API → dashboard).
- Laboratório de FP&A comercial para estudar e demonstrar:
  - DRE, budget com aprovação, rolling forecast, PVM, rentabilidade e fechamento;
  - um caso sintético com anomalias conhecidas (gabarito) para treinar análise de desvios.
- Exemplo de ingestão responsável de dados públicos brasileiros (CVM e Kaggle), com manifesto,
  licença, versões e reapresentações preservadas.
- Material de referência para experimentação de produto e métricas de receita recorrente.
- Exemplo de arquitetura orientada a eventos e CQRS aplicada a um domínio de negócio.

---

## 🔭 Visão de Longo Prazo

```mermaid
flowchart TB
    n0["Hoje: v2.3.0 local"]
    n1["Workbook e CVM"]
    n2["Fontes opcionais"]
    n3["Forecast calibrado"]
    n4["Deploy"]
    n5["experimentation/ e revenue/"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```

| Etapa | Detalhe |
|---|---|
| Hoje | Aplicação completa validada localmente (v2.3.0), nunca implantada em nuvem pública |
| Workbook e CVM | Recalcular o workbook no Excel e conferir a CVM com o site de RI |
| Fontes opcionais | M5 (Walmart, diário) e séries macro (IPCA/Selic, PMC) com data de disponibilidade |
| Forecast calibrado | Intervalos de forecast calibrados (conformal) e benchmark do perfil large (~0,9 mi linhas) |
| Deploy | Deploy (provedor a escolher) + PostgreSQL real + provedor de e-mail real |
| Módulos novos | `experimentation/` e `revenue/` conectados ao dashboard |

---

## 🗺️ Roadmap

- **F0 — Escopo inicial (v1.0.0)** ✅ Concluída — ETL, DW, churn/forecast, API, dashboard, CI/E2E.
- **F1 — Ações de Retenção (v2.0.x)** ✅ Concluída — Kanban, chat em tempo real, recomendação,
  GraphQL, fila, PWA, `/metrics`.
- **F2 — Event-driven + CQRS** ✅ Concluída — bus testado contra broker real; read models com
  equivalência replay ↔ incremental.
- **F3 — Experimentação + Revenue (v2.1.0)** ✅ Concluída — 30 + 26 testes.
- **F3.5 — Administração e modelagem de dados (v2.2.0)** ✅ Concluída — schema íntegro,
  dicionário, CR-001, LGPD, segurança.
- **F4 — Retail FP&A (v2.3.0)** ✅ Concluída no núcleo — 108 testes, smoke 55/55, E2E 4/4.
  🟡 Parcial em Excel nativo/PBIX/PDF.
- **F5 — Fontes opcionais do FP&A (M5, macro)** ⏳ Planejada.
- **F6 — Deploy em produção** ⏳ Planejada — provedor de nuvem, PostgreSQL, e-mail real.
- **F7 — Conectar `experimentation/`/`revenue/` ao produto** ⏳ Planejada.

---

## 🕓 Histórico e Mudanças

| Versão | Data | O que mudou |
|---|---|---|
| v1.0.0 | 2026-08-19 | ETL → DW → churn/forecast → API → dashboard → Docker/CI/E2E |
| v2.0.0 | 2026-08-19 | Kanban de retenção, chat em tempo real, recomendação, GraphQL, fila, PWA, `/metrics` |
| v2.0.1 | 2026-08-20 | bugs de TypeScript, ESLint nas duas apps, teste unitário |
| v2.0.2 | 2026-08-21 | `node_modules` na pasta real, bug do `DELETE` do Kanban, error handler JSON |
| v2.1.0 | 2026-10-07 | `experimentation/` e `data-platform/revenue/` (56 testes) |
| v2.2.0 | 2026-11-10 | administração e modelagem de dados + segurança (50 testes novos) |
| v2.3.0 | 2026-12-02 | Retail FP&A & Commercial Intelligence: motor financeiro, 4 casos (UCI, Olist, laboratório, CVM), API `/api/fpa/v1` com RBAC e workflow, 12 páginas, Excel/BI/PPTX (108 testes Python + 9 vitest, E2E 4/4) |

Changelog completo em [`CHANGELOG.md`](CHANGELOG.md); decisões e sessões em [`docs/HISTORICO.md`](docs/HISTORICO.md).

---

## 🔮 Próximos Passos

**Concluído nesta versão (v2.3.0):**
- ✅ Motor de FP&A com golden cases e testes property-based.
- ✅ Ingestão real de Olist e CVM; conciliação do UCI.
- ✅ API com RBAC e workflow (budget, fechamento, ações).
- ✅ 12 páginas `/fpa`; E2E com screenshots reais.
- ✅ Excel, pacote de BI e PPTX do mesmo run.

**Dependem de ferramenta ou decisão do usuário:**
- [ ] Recalcular o workbook no Excel/LibreOffice e conferir a aba `Checks`.
- [ ] Gerar e validar PBIX no Power BI Desktop.
- [ ] Escolher provedor de deploy; PostgreSQL de produção; provedor de e-mail.
- [ ] Definir uma licença (ex.: MIT).

**Próximos técnicos:**
- Corrigir o gráfico "PVM mensal vs budget" (barras espremidas; dados corretos).
- Conferência amostral CVM × site de RI.
- Adaptador M5 em DuckDB/Parquet e séries macro (BCB SGS, IBGE SIDRA).
- Intervalos conformais por horizonte e benchmark do perfil `large`.
- DT-05: API consumir `vw_customer_kpis`; carga atômica no ETL legado.

---

## ▶️ Como rodar localmente

Pré-requisitos:
- Python 3.10 com `pip install -r data-platform/requirements.txt`;
- opcional: `pip install -r data-platform/requirements-optional.txt` para o PPTX executivo e a CLI
  do Kaggle. O `python-pptx` puxa um `pillow` com vulnerabilidades conhecidas em Python 3.10, por
  isso fica fora do CI. Sem ele, o export gera só o HTML;
- Node.js 18+ com `node_modules` em `apps/api` e `apps/web`;
- Docker (opcional: Postgres, Redis, Kafka/RabbitMQ, Prometheus/Grafana).

```bash
# 1) Testes Python (legado + FP&A). Os 6 de PostgreSQL rodam só com RETENTIQ_PG_DSN;
#    os testes de dado real do FP&A fazem SKIP se os arquivos não foram baixados.
python -m pytest experimentation/tests data-platform/tests -q

# 2) Pipeline principal (UCI): ETL + qualidade + ML
python data-platform/ingestion/extract_transform_load.py
python data-platform/quality/checks.py
python data-platform/ml/churn_model.py

# 3) FP&A — quickstart offline (sintético + fixture rotulada, sem rede)
python data-platform/fpa/cli.py build --case lab --profile small --db data-platform/warehouse/fpa_demo.db
python data-platform/fpa/cli.py build --case olist --fixture --db data-platform/warehouse/fpa_demo.db

# 4) FP&A — dados reais (rede). O Olist exige a CLI oficial do Kaggle e a SUA credencial.
python data-platform/fpa/cli.py fetch --source cvm
python data-platform/fpa/cli.py fetch --source olist
python data-platform/fpa/cli.py build --case all --profile medium
python data-platform/fpa/cli.py export          # Excel, BI, PPTX, HTML

# 5) API e web (copie apps/api/.env.example para .env e defina JWT_SECRET, DEMO_ADMIN_*, FPA_DEMO_PASSWORD)
cd apps/api && npm run lint && npm run build && npm test && npm run dev    # :4000
cd apps/web && npm run lint && npm run build && npm run dev                # :3000 → login → /fpa

# 6) Smoke e E2E do FP&A (com API e web rodando)
BASE_URL=http://localhost:4000 FPA_DEMO_PASSWORD=... node apps/api/scripts/fpa-smoke.mjs
cd apps/web && NODE_PATH=$PWD/node_modules FPA_WEB_URL=http://localhost:3000 E2E_FPA_PASSWORD=... \
  node_modules/.bin/playwright test -c playwright.fpa.config.ts
```

Personas fictícias do FP&A: `analista@`, `gestor@`, `controller@` e `viewer@retentiq.dev`, com a
senha `FPA_DEMO_PASSWORD`. O admin demo tem todas as permissões.

| Ambiente | Observação |
|---|---|
| Pasta sincronizada (Google Drive) | `npm install` direto falha: instalar fora e copiar `node_modules`. O build do Next é lento (sem cache do webpack; `staticPageGenerationTimeout: 300`) |
| Node 24 | o better-sqlite3 11.10 teve crash nativo sob carga, mitigado com cache de statements; Node 20/22 LTS é recomendado |
| Docker Compose (`infra/docker/`) | Postgres, Redis, API, Web, Prometheus, Grafana (copiar `.env.example`) |
| CI (GitHub Actions) | `data-platform` roda os testes Python (inclui FP&A) + build offline do FP&A com exportação; `data-model-postgres`, `security`, `api`, `web`, `platform`, `platform-integration` |

Runbook completo do FP&A: [`docs/fpa/RUNBOOK.md`](docs/fpa/RUNBOOK.md).

---

## 📁 Estrutura do repositório

```text
data-platform/
  ingestion/  quality/  governance/  warehouse/  ml/  revenue/    pipeline original (UCI)
  fpa/                       Retail FP&A — motor financeiro único
    money.py provenance.py   centavos/N-A; origens e guarda de segregação de casos
    pnl.py variance.py       DRE e templates; desvios, PVM exato, bridge de margem
    planning.py forecast.py  drivers/budget/what-if/rolling; backtest e campeão
    profitability.py viability.py closing.py
    sources/                 fetch seguro, uci, olist, cvm, synthetic_retail
    sql/schema_fpa.sql       warehouse FP&A (CHECK, triggers de imutabilidade)
    pipeline.py pipeline_real.py warehouse.py jobs.py reporting.py cli.py
  tests/                     testes do legado + tests/fpa (108)
experimentation/             A/B, power, CUPED, mSPRT, Bayes, uplift (30 testes)
apps/
  api/src/fpa/               RBAC, workflow (puro), acesso a snapshots, estado, executor de jobs
  api/src/routes/fpa.ts      /api/fpa/v1
  api/scripts/               fpa-smoke.mjs, fpa-latency.mjs
  web/app/fpa/               12 páginas;  web/components/fpa/  shell e componentes
platform/                    messaging (Kafka/RabbitMQ) e read-models (CQRS)
infra/                       docker-compose, Prometheus
tests/e2e/                   Playwright (legado + fpa/)
docs/
  fpa/                       documentação do FP&A + evidence/ (JSONs e screenshots)
  data-governance/  security/  adr/  HISTORICO.md
```

Não versionados (`.gitignore`): datasets brutos (`data-platform/datasets/raw/`, incluindo
Olist e CVM, por licença e tamanho), bancos gerados (`*.db`), exportações do FP&A
(`data-platform/warehouse/fpa_exports/`), segredos (`.env`), `node_modules` e material de
trabalho local.

---

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [`docs/fpa/README.md`](docs/fpa/README.md) | índice do módulo FP&A |
| [`docs/fpa/FINANCIAL_POLICY.md`](docs/fpa/FINANCIAL_POLICY.md) | dinheiro, sinais, DRE, PVM, budget, rateio, campanhas, fechamento, CVM |
| [`docs/fpa/DATA_CARD.md`](docs/fpa/DATA_CARD.md) | os 4 casos, contagens reais, licenças, anomalias injetadas |
| [`docs/fpa/MODEL_CARD.md`](docs/fpa/MODEL_CARD.md) | forecast: modelos, validação, resultados e limites |
| [`docs/fpa/ARCHITECTURE.md`](docs/fpa/ARCHITECTURE.md) · [`API.md`](docs/fpa/API.md) | camadas, modelo de dados, RBAC, segurança; contrato `/api/fpa/v1` |
| [`docs/fpa/RUNBOOK.md`](docs/fpa/RUNBOOK.md) · [`BI_GUIDE.md`](docs/fpa/BI_GUIDE.md) | operação, testes, problemas conhecidos; Excel e Power BI |
| [`docs/fpa/TRACEABILITY.md`](docs/fpa/TRACEABILITY.md) | requisitos R01–R11 → código → teste → evidência |
| [`docs/fpa/LIMITATIONS.md`](docs/fpa/LIMITATIONS.md) · [`INTERVIEW_GUIDE.md`](docs/fpa/INTERVIEW_GUIDE.md) | o que é sintético, parcial ou pendente; como explicar sem exagerar |
| [`docs/adr/`](docs/adr/) | ADR-001 (Kafka × RabbitMQ) · 002 (CQRS) · 003 (Next.js) · 004 (estrela) · 005 (FP&A) |
| [`docs/data-governance/`](docs/data-governance/README.md) | modelagem, metadados, mudanças, qualidade, LGPD, benchmark |
| [`docs/security/`](docs/security/) | STRIDE, riscos, incidentes, vulnerabilidades, controles |
| [`CHANGELOG.md`](CHANGELOG.md) · [`ROADMAP.md`](ROADMAP.md) · [`docs/HISTORICO.md`](docs/HISTORICO.md) | mudanças por versão; pendências; diário técnico |

---

## ⚠️ Limitações

- Deploy em produção ainda não realizado: a aplicação foi validada localmente.
- **FP&A:**
  - O laboratório é **100% sintético**: margens, budget, GL e rentabilidade dele não são reais.
  - Tributos sobre vendas e IR/CSLL são simplificados.
  - Olist não tem receita líquida, CMV, canal, loja nem budget (N/A).
  - UCI não tem custo.
  - O EBITDA da CVM é **calculado** (EBIT + D&A da DFC), não o ajustado divulgado.
  - O Grupo Casas Bahia está em recuperação judicial: compare com cautela.
- Não verificados:
  - recálculo nativo do Excel;
  - PBIX (não gerado) e PDF (não gerado);
  - conferência CVM × site de RI;
  - perfil `large`;
  - fontes M5 e macro (não implementadas).
- Intervalos de forecast mal calibrados em várias séries: a cobertura fora da amostra ficou
  abaixo de 80%.
- Defeito visual: o gráfico "PVM mensal vs budget" desenha as barras espremidas (os dados estão
  corretos).
- `experimentation/` e `data-platform/revenue/` seguem como bibliotecas Python sem rota HTTP;
  `revenue/` usa dataset sintético.
- O envio de e-mail da fila de win-back é simulado em log local.
- Governança (v2.2.0): aprovações e papéis de owner/steward são simulação de processo;
  benchmark e papéis PostgreSQL testados só em laboratório.
- O business partnering do FP&A é workflow simulado com personas fictícias, não reunião ou
  cliente real.

---

## Status

🟡 **Em desenvolvimento — v2.3.0**, deploy público pendente.

Pipeline, ML, API, dashboard, event-driven/CQRS, experimentação, receita SaaS, modelagem de
dados e o módulo Retail FP&A estão completos e testados localmente: 208 testes Python, vitest
12/12, E2E 4/4, smoke 55/55. Faltam o deploy e as validações que dependem de Excel e Power BI
nativos.

---

## Contexto / Observações

- Peça de portfólio, pública, sem dados privados nem credenciais de terceiros.
- Não é afiliada a nenhuma empresa citada.
- As companhias da CVM aparecem apenas por meio de demonstrações financeiras públicas.
- Dados reais usados: UCI Online Retail II, Olist (Kaggle) e CVM, cada um com licença e
  manifesto; os brutos não são redistribuídos no repositório.
- Dados sintéticos (laboratório do FP&A, `revenue/`) são rotulados em toda a interface e
  documentação. Os números deles são medições sobre dado de laboratório, não resultados de
  empresa.
- Métricas de latência e tempos de build são medidas locais numa máquina de desenvolvimento,
  não SLOs.

---

## 🔗 Projetos Relacionados

| Projeto | Relação |
|---|---|
| [FleetCam](https://github.com/Yuri-Fernando/FleetCam-IoT-Video-Platform) | modelagem operacional multitenant (Flyway, laboratório de upgrade, dicionário), complementar ao modelo analítico do RetentIQ |
| [M&A / Investment Banking (DealLab)](https://github.com/Yuri-Fernando/M-A-Investment-Banking) | modelagem financeira (DRE/BP/DFC, cenários), referência de domínio para o FP&A |
| [AuditFlow](https://github.com/Yuri-Fernando/Projeto-RPA-Contabil_Inteligente) | conciliação contábil, exceções e logs, padrões próximos ao fechamento do FP&A |
| [Argus](https://github.com/Yuri-Fernando/Argus) | qualidade de dados, data warehouse, linhagem e contratos |

---

## 🤖 Autor

**Yuri Fernando Dubbern**

Engenharia Elétrica · Ciência da Computação · Inteligência Artificial ·
Sistemas Embarcados · Projeto de Hardware · Pesquisa e Desenvolvimento

[LinkedIn](https://www.linkedin.com/in/yuridubbern) · [GitHub](https://github.com/Yuri-Fernando) · [Lattes](http://lattes.cnpq.br/7151392692642166) · [Linktree](https://linktr.ee/yuri.f.dubbern)

---

## Licença

MIT — ver [LICENSE](LICENSE).
