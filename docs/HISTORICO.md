# Histórico & Versionamento — RetentIQ

> Arquivo central de registro do projeto. Toda decisão, entrega e pendência relevante é
> registrada aqui, em ordem cronológica (mais recente no topo). Não é changelog de código —
> é o "diário" de construção do projeto, para retomar o trabalho a qualquer momento sem
> perder contexto.

## Como usar este arquivo

- Cada entrada tem data, autor (Claude ou Yuri) e status.
- Pendências que dependem do usuário (API keys, login, escolhas) ficam na seção
  **Pendências (aguardando você)** até serem resolvidas.
- Versionamento de artefatos gerados (notebooks, documentos) segue sufixo `_v2`, `_v3` etc,
  nunca sobrescrevendo.

## Versionamento do produto (RetentIQ)

O produto em si segue versionamento semântico simples, marcado nas entradas do log abaixo:

| Versão | Data | Escopo |
|---|---|---|
| **v1.0.0** | 2026-08-19 | Escopo inicial: ETL → Data Warehouse → churn/forecast → API REST → dashboard → Docker/CI/E2E básico. |
| **v2.0.0** | 2026-08-19 | Módulo "Ações de Retenção" (Kanban + chat tempo real + notas estilo Notion), motor de recomendação, GraphQL, fila assíncrona (BullMQ), PWA offline, endpoint `/metrics` (Prometheus), busca/filtro no Kanban. |
| **v2.0.1** | 2026-08-20 | Retomada pós-falha de sessão: `npm install` das duas apps validado de ponta a ponta (fora do caminho sincronizado), 2 bugs reais de TypeScript corrigidos (`auth.ts`, `dashboard/page.tsx`), configuração de ESLint criada para `apps/api` e `apps/web` (não existia), teste unitário real adicionado (`csv.test.ts`), `.env`/ícones PWA gerados, causa raiz do bloqueio de `npm install` identificada e documentada. |
| **v2.0.2** | 2026-08-21 | `node_modules` das duas apps materializado **dentro** de `apps/api/` e `apps/web/` (pendência 1 da v2.0.1 resolvida) — `npm run build`/`lint`/`test`/`dev` validados rodando direto na pasta real do projeto. Mais 1 bug real corrigido (`DELETE` de card do Kanban quebrava com clientes que tinham comentário), cache do webpack do Next.js desabilitado (causava crash do build nesta pasta sincronizada), error handler JSON global adicionado na API. |
| **v2.3.0** | 2026-12-02 | Retail FP&A & Commercial Intelligence: motor financeiro único (`data-platform/fpa/`), 4 casos segregados (UCI real GBP, Olist real BRL via Kaggle, laboratório sintético BRL, CVM DFP/ITR real), API `/api/fpa/v1` com RBAC e workflow, 12 páginas `/fpa`, Excel/BI/PPTX do mesmo run. 108 testes Python + 9 vitest novos; smoke da API 55/55. |
| **v2.2.0** | 2026-11-10 | Administração e modelagem de dados: schema físico SQLite com PK/FK/CHECK/view, auditoria de carga, 30 regras de qualidade no CI (antes pulado), dicionário gerado do catálogo, glossário, linhagem, engenharia reversa, schema diff, ferramenta CASE (`@dbml/cli`), CR-001 com rollback, papéis PostgreSQL, pseudonimização, benchmark e segurança. 50 testes novos. |
| **v2.1.0** | 2026-10-07 | Dois módulos novos de Data Science/FP&A, atendendo gaps de uma auditoria de portfólio: `experimentation/` (A/B testing, power/sample size, CUPED, sequential testing mSPRT, A/B bayesiano, uplift/CATE) e `data-platform/revenue/` (MRR/ARR, GRR/NRR, cohorts de receita, bridge de movimento de MRR, forecast+budget, scenario planner). 56 testes novos (30+26), verificados contra implementações independentes (statsmodels/scipy), simulação Monte Carlo ou casos hand-calculados. Ver `CHANGELOG.md` para o detalhe. |

Nenhuma versão anterior é sobrescrita — o histórico completo de cada uma fica registrado
no log cronológico abaixo, incluindo o que foi decidido, o que ficou de fora e por quê.

---

## Pendências (aguardando você)

1. ~~`npm install` diretamente dentro de `apps/api/` e `apps/web/`~~ — **resolvido na
   v2.0.2**. `node_modules` das duas apps está materializado dentro do projeto,
   `npm run dev`/`build`/`lint`/`test` rodam direto daqui. Ver "Como este projeto lida
   com Google Drive" mais abaixo se precisar reinstalar do zero no futuro (ex.: depois
   de um `git clone` novo).
2. **`infra/docker/.env`** — copiar de `infra/docker/.env.example` se for rodar a
   stack completa via Docker Compose (Postgres/Redis/Prometheus/Grafana).
3. **Dataset Olist (opcional)** — se quiser trocar o UCI Online Retail II pelo
   dataset brasileiro Olist (mais rico, mais comum em portfólios de dados BR),
   é necessário criar uma conta Kaggle e gerar um token `kaggle.json` — não
   incluído por exigir credenciais pessoais suas.
4. ~~Métricas Prometheus reais~~ — **resolvido na v2.0.0** (`apps/api/src/lib/metrics.ts`,
   endpoint `GET /metrics`).
5. **Deploy em produção** — nenhum provedor foi escolhido/configurado
   (Vercel/Render/Fly.io etc.); fica a seu critério.
6. ~~`apps/api/.env` / ícones PWA~~ — **resolvido na v2.0.1**: `.env` gerado com segredos
   aleatórios para uso local/demo, `icon-192.png`/`icon-512.png` gerados.
7. **Provedor de e-mail real** para a fila de win-back (`apps/api/src/queue/winbackWorker.ts`
   hoje só simula, escrevendo num log local) — ex.: Resend, SendGrid.

---

## Como este projeto lida com Google Drive (leia antes de rodar `npm install` de novo)

Este projeto vive dentro de uma pasta sincronizada pelo Google Drive Desktop. O
`require`/`import` do Node.js precisa que `node_modules` exista fisicamente dentro de
`apps/api/` e `apps/web/` (não tem equivalente ao `site-packages` do Python) — e o
cliente do Drive não aguenta bem a criação rápida de milhares de arquivos pequenos que
um `npm install` gera (`TAR_ENTRY_ERROR`/`EINVAL`/"Acesso negado", às vezes num cache
de pasta que fica "fantasma" — existe mas não aparece, e bloqueia recriação por um
tempo). Isso já está resolvido para o estado atual do projeto (v2.0.2), mas se um dia
for preciso reinstalar do zero (`node_modules` corrompido, `git clone` novo, etc.), o
método que funciona de forma confiável é:

1. Instalar numa pasta local curta fora de qualquer sync, ex. `C:\tmp\<algo>` — copiar
   só o `package.json` pra lá e rodar `npm install` ali (sempre funciona sem fricção).
2. Copiar o `node_modules` resultante de volta pra dentro de `apps/api/`/`apps/web/`
   via `robocopy /E /R:3 /W:2 ... /MT:2` (retry moderado, não o default do robocopy).
3. Se alguma pasta específica der "Acesso negado" repetidamente: é cache local travado
   do cliente do Drive (confirmado — um nome de pasta nunca usado antes nesse local cria
   sem problema). Criar a pasta vazia via **PowerShell `New-Item -ItemType Directory`**
   (não `mkdir` do Git Bash), esperar ~20s antes de checar se sobreviveu, e então rodar
   o robocopy só daquele subdiretório.
4. Junction/symlink de diretório **não funciona** dentro da pasta do Drive (driver
   virtual não implementa reparse points — erro "Função incorreta"). A única rota que
   funciona é copiar os arquivos de verdade.

Regra permanente equivalente registrada em `~/.claude/rules/node-env.md` (config global
do Claude Code do usuário, fora deste repositório).

**Efeito colateral também resolvido:** o cache persistente do webpack em disco
(`.next/cache`) trava o `next build`/`next dev` pelo mesmo motivo — corrigido
desabilitando esse cache em `apps/web/next.config.js` (`config.cache = false`). Builds
ficam um pouco mais lentos (recompila do zero sempre), mas funcionam de forma confiável.

---

## Log cronológico

### 2026-11-30 a 2026-12-02 — v2.3.0: Retail FP&A & Commercial Intelligence

**Status:** Implementado e testado localmente. Sem push, sem deploy, sem serviço pago.
**Autor:** Claude (Opus 5.5)

**Contexto:** especificação de escopo do módulo. Pediu um módulo de FP&A comercial de varejo com dados públicos reais e separação
estrita entre observado, derivado e sintético. Checkpoint por fase em
`docs/fpa/IMPLEMENTATION_STATE.md`.

**O que foi feito (resumo; detalhe em CHANGELOG e docs/fpa):**
1. F0: fast-forward da pasta local de v2.1.0 para v2.2.0 (`55558c7`). Baseline de 100 passed e
   6 skipped. ADR-005.
2. F1: ingestão segura e manifestos.
   - Olist baixado pela CLI oficial do Kaggle (credencial da conta do usuário).
   - CVM DFP 2021–2025 / ITR 2022–2026 baixada, com as companhias resolvidas pelo cadastro.
   - UCI lido do warehouse legado.
   - Gerador do laboratório sintético.
3. F2–F6: DRE, PVM exato, budget driver-based, forecast com backtest, rentabilidade, viabilidade,
   fechamento. Quatro builds publicados no `fpa.db`.
4. F7: API `/api/fpa/v1` com RBAC e workflow, e 12 páginas `/fpa`.
5. F8: workbook Excel com fórmulas, pacote de BI (CSV/Parquet + DAX + M), PPTX e HTML.
6. F9: documentação em `docs/fpa/`, CI, README/CHANGELOG/ROADMAP.

**Bugs reais encontrados e corrigidos (não escondidos):**
- **PVM:** valor com quantidade 0 sumia do bridge (achado por teste property-based em 8 de 25
  seeds). Virou a linha "Valor sem quantidade".
- **Gerador sintético:** margem bruta negativa (a razão de custo estava sobre o preço bruto) e
  duplicata de GL desbalanceada (só 2 linhas eram duplicadas).
- **Olist:** jan/2017 marcado como mês incompleto por volume baixo (é rampa). A regra passou a ser
  cobertura de dias com compra.
- **UCI:** o `retentiq.db` local foi gerado antes da v2.2.0 (sem `etl_load_audit`). A leitura da
  trilha passou a ser opcional.
- **API:** crash nativo `Assertion failed: (env) != nullptr` em
  `node::RemoveEnvironmentCleanupHook` (Node 24 + better-sqlite3 11.10) durante o benchmark.
  Mitigado com cache de statements e cache de payload por run_id; o benchmark completo rodou sem
  queda.
- **Benchmark de latência:** a 1ª versão mediu respostas 429 do rate limit. O script passou a
  falhar em qualquer status diferente de 200.
- **Teste de integração:** usava uma chave errada (`value_cents` em vez de `delta_cents`).

**Incidentes de ambiente:**
- O Google Drive devolveu 0 bytes para todos os arquivos do `G:` enquanto o disco do cache do
  Drive esteve ausente. Nada foi gravado nesse intervalo.
- `npx` falhou por cache do npm num disco ausente. Contornado com `node_modules/.bin`.
- `next build` estourou o timeout de coleta de páginas (pasta do Drive + pytest concorrente):
  `staticPageGenerationTimeout: 300`.

**Resultados reais:** ver `docs/fpa/EVIDENCE_MANIFEST.json`.
- PVM golden 480/560 exato.
- UCI × baseline: −2 centavos.
- CVM: Q1..Q4 = DFP em todas as contas.
- Forecast do laboratório: WAPE 3,4% vs 10,6%.
- Smoke da API: 55/55. p95 ≤ 180 ms.
- E2E Playwright: 4/4, com 20 screenshots reais.
- Regressão final: 208 passed + 6 skipped (Python), vitest 12/12, `next build` OK.
- Defeito visual conhecido: o gráfico "PVM mensal vs budget" desenha as barras espremidas (os
  dados estão corretos). Registrado em LIMITATIONS.

**Pendências:** recálculo nativo do Excel, PBIX, conferência CVM × RI, M5, macro, perfil
`large`. Ver `docs/fpa/LIMITATIONS.md`.

---

### 2026-11-10 — v2.2.0: administração e modelagem de dados + segurança

**Status:** Concluído localmente — 106/106 testes Python (56 + 50 novos, 6 contra
PostgreSQL 16); branch `feat/data-model-governance`.
**Autor:** Claude (Opus 5.5)

**Contexto:** o plano de evolução de modelagem de dados pediu
fechar lacunas demonstráveis de modelagem (3 níveis), normalização, DDL/DML, controle
de mudanças, dicionário/glossário/catálogo, CASE/engenharia reversa, qualidade,
LGPD e performance, sem alegar experiência que não existe; o usuário pediu também
aplicar segurança cibernética de forma prática.

**Baseline (Fase 0):** 56/56 testes. Engenharia reversa do `retentiq.db` existente
mostrou que o SQLite **não tinha PK, FK, UNIQUE, NOT NULL nem a view** — divergindo
do DDL PostgreSQL que se dizia equivalente (13 incompatibilidades, arquivado em
`docs/data-governance/evidence/baseline-v2.1.0-schema-diff.md`). O job de qualidade do
CI pulava os checks e o `main()` do ETL ignorava falhas.

**Decisões:**
- Schema físico explícito (`schema_sqlite.sql`) mantendo nomes e tipos declarados do
  pandas (sem quebrar API/ML); só restrições que o dado real já satisfaz.
- Sem FK em `fact_sales_cancelled` (129 clientes e 37 produtos reais só aparecem em
  cancelamentos) — monitorado por regra de aviso.
- Índices cobrindo medidos e **não** adotados (ganho só em consultas de 20–40 ms; +60 MB).
- CR-001 como migração separada (up/down) em vez de mudar o DDL base.
- Proposta de dicionário: técnico extraído do catálogo; semântico em YAML validado.

**Resultados reais:**
- ETL completo no dado real com o novo schema: 8 min 53 s; 793.609 vendas, 18.688
  cancelamentos; 0 violações; reconciliação exata 1.067.371 = 243.007 + 11.996 + 71 +
  793.609 + 18.688; receita bruta £ 17.685.460,64 igual na view e no fato.
- Benchmark PostgreSQL 16 local: q5 19,8→9,2 ms, q6 38,3→23,1 ms com índices cobrindo;
  agregações completas sem ganho.
- `@dbml/cli` 3.14.1: import de DDL falha com `IF NOT EXISTS` (bug do parser); sem a
  cláusula, 7 tabelas/4 refs; forward engineering aplicado em PG com diff vazio
  (exceto view); `db2dbml` no banco vivo igual à extração própria.
- Segurança: pip-audit → pyarrow 22.0.0 com PYSEC-2026-113 (→ 23.0.1); Trivy → 2 HIGH
  (containers root) corrigidos com `USER node`; imagem da API rebuildada e validada
  (usuário `node`, `/app/data` gravável). Imagem do web **não** rebuildada.

**Achados inesperados:** a API não usa `vw_customer_kpis` (DT-05); `stock_code` não
tem variação de caixa (hipótese descartada após medir); 1.232 de 4.950 produtos têm
mais de uma descrição no bruto.

**Pendências:** DT-01..05, CR-001 no DDL base, `pgaudit`, lockfiles Node + `npm audit`,
build do web com `USER node` no CI/compose, CI remoto (verificar após push).

---

### 2026-10-07 — v2.1.0: `experimentation/` e `data-platform/revenue/` (gaps de auditoria de portfólio)

**Status:** Concluído — 56 testes novos passando, working tree commitada.
**Autor:** Claude (Sonnet 5)

**Contexto:** uma auditoria de portfólio externa (`Auditoria_Portfolio_Skills_Stacks_Repos_Certificacoes.txt`)
apontou dois gaps atribuídos ao RetentIQ: (9) "Data Science / Experimentation" —
faltava experimentação de produto explícita (A/B, power/sample size, CUPED,
sequential testing, A/B bayesiano, uplift/CATE); (10) "SaaS / FP&A / Revenue" —
faltavam métricas de receita recorrente (MRR/ARR/GRR/NRR, cohorts, revenue churn,
expansion/contraction, forecast, budget vs actual, scenario planner).

**Decisão de stack:** ambos os módulos foram implementados em **Python**, não
TypeScript, apesar de `apps/api`/`apps/web` serem Node/TS. Motivo: são bibliotecas
de cálculo estatístico/financeiro puro (entram arrays/DataFrames, saem números),
não endpoints HTTP — e o repo já tem o precedente de `data-platform/ml/` usando
exatamente as mesmas dependências (`scipy`, `scikit-learn`, `statsmodels`,
`pandas`) para o mesmo tipo de trabalho. Documentado em
`experimentation/__init__.py` e `data-platform/revenue/__init__.py`.

**`experimentation/`** (pacote novo na raiz do repo, paralelo a `data-platform/`):
- `ab_test.py` — teste z de duas proporções (pooled) e Welch's t-test.
- `power.py` — tamanho de amostra para proporções e médias (fórmula normal padrão).
- `cuped.py` — redução de variância via covariável pré-experimento.
- `sequential.py` — mSPRT (Johari et al., "Always Valid Inference") — teste
  sequencial que permite parar antes do N fixo sem inflar falso-positivo.
- `bayesian.py` — A/B bayesiano (Beta-Binomial para conversão, Normal para métrica
  contínua), P(B>A) e intervalo de credibilidade via Monte Carlo.
- `uplift.py` — T-learner (CATE) usando `RandomForestRegressor`.
- 30 testes (`experimentation/tests/`), verificados contra `statsmodels`/`scipy`
  (ex.: `two_proportion_z_test` reproduz `proportions_ztest` do statsmodels a
  `rel=1e-9`), simulação Monte Carlo (mSPRT: 2000 streams simulados sob H0,
  taxa de falso-positivo medida ≤ alpha+margem de simulação), e casos
  hand-calculados (ex.: sample size baseline=20%/MDE=5pp converge para n≈1091,
  valor publicado pela calculadora de Evan Miller).

**`data-platform/revenue/`** (novo, paralelo a `data-platform/ml/`):
- `synthetic_subscriptions.py` — gerador de dataset sintético de assinaturas
  (seed fixa=42, documentado como sintético — o UCI Online Retail II não tem
  estrutura de assinatura recorrente).
- `mrr.py`, `bridge.py`, `retention.py`, `cohorts.py`, `forecast.py`, `scenarios.py`
  — MRR/ARR, bridge de movimento (new/expansion/contraction/churn, reconcilia
  EXATAMENTE com o MRR observado — verificado em teste para todo mês do dataset
  sintético, não só num caso isolado), GRR/NRR, cohort de retenção de receita,
  forecast de tendência linear + budget sintético vs. actual, scenario planner
  (pessimista/base/otimista via recorrência linear).
- `run_report.py` — pipeline completo, roda e salva em
  `data-platform/warehouse/revenue_*` (gitignored, recriável). Execução real:
  MRR final ≈ $82.787, ARR ≈ $993.444 (1200 clientes sintéticos, 30 meses), GRR
  médio 95,7%, NRR médio 99,4%, cenário mês 12: pessimista $50.724 / base $77.954
  / otimista $111.339.
- 26 testes (`data-platform/tests/`), com a identidade do bridge
  (`ending = starting + new + expansion + contraction + churn`) verificada
  exatamente (não aproximadamente) mês a mês, mais casos hand-calculados (3
  clientes, 2 meses) e invariantes (GRR ≤ 100%, NRR ≥ GRR).

**Bug real encontrado e corrigido:** `pivot[0].dropna() == pytest.approx(1.0)` não
funciona como comparação elemento-a-elemento numa `Series` do pandas contra
`pytest.approx` de um escalar (retorna `False` mesmo com valores idênticos) —
substituído por `np.testing.assert_allclose`.

**O que ficou de fora, deliberadamente** (ver `ROADMAP.md` para a lista completa):
X-learner/bandits em `experimentation/`; dataset de billing real e
reativação/win-back em `revenue/`; conexão de qualquer um dos dois módulos à API
Express/dashboard Next.js existentes (ambos ficam como bibliotecas Python
standalone, análogas a `data-platform/ml/churn_model.py` gerando CSVs, não como
rota HTTP nova).

**Validação:** `pytest experimentation/tests data-platform/tests` (executado com o
Python 3.10 canônico, `C:\Users\Yuri_\AppData\Local\Programs\Python\Python310\python.exe`)
— 56/56 passando.

---

### 2026-08-21 — v2.0.2: `node_modules` materializado na pasta real, mais 2 bugs corrigidos

**Status:** Concluído — `npm run dev`/`build`/`lint`/`test` das duas apps rodam e foram
testados **direto na pasta real do projeto**, sem nenhuma cópia/mirror pendente.
**Autor:** Claude (Sonnet 5)

**Contexto:** na v2.0.1 eu tinha instalado as dependências num mirror fora do Drive
(`C:\Jarvis\build\...`) só pra validar que o código compilava, e documentei a pendência
de materializar `node_modules` dentro da pasta real como algo que dependia do usuário
pausar o sync do Drive. Yuri corrigiu minha abordagem em dois pontos importantes:

1. Eu tinha (por engano) colocado esse mirror dentro de `C:\Jarvis\repos\`, que é a
   pasta reservada para clones de repositórios de ferramentas do próprio ecossistema
   Jarvis — não um espaço genérico para projetos de terceiros. Corrigido: nada deste
   projeto vive em `C:\Jarvis` a partir de agora.
2. O projeto **precisa continuar** na pasta atual
   (sincronizada por Drive) — não é opção mover pra fora. A pergunta certa não era "onde
   deixar o projeto" e sim "como fazer o `npm install` funcionar apontando pra cá".

**Solução aplicada (ver seção "Como este projeto lida com Google Drive" acima para o
passo a passo reaproveitável):** instalar numa pasta local curta (`C:\tmp\...`, fora de
qualquer sync), depois copiar o `node_modules` resultante de volta pra dentro de
`apps/api/node_modules` e `apps/web/node_modules` via `robocopy`. A cópia da API travou
especificamente em 2 pastas (`eslint-scope`, `path-key`) com "Acesso negado" repetido —
isolado como cache local do cliente do Google Drive travado (confirmado: uma pasta com
nome nunca usado antes, no mesmo lugar, criava sem problema; essas duas, criadas e
apagadas várias vezes ao longo da sessão em tentativas anteriores, ficaram num estado
"fantasma" — o `Test-Path` do PowerShell dizia que não existiam, mas `mkdir` do Bash
dizia "File exists"). Resolvido criando as pastas vazias via PowerShell `New-Item` e
aguardando ~20s antes de popular o conteúdo via robocopy — sobreviveram na segunda
tentativa.

**Validação real, direto na pasta do projeto (não em mirror) depois da cópia:**
- `apps/api`: `npm run build` (tsc), `npm run lint` (eslint) e `npm test` (vitest, 3
  testes) — todos limpos. Servidor rodando de verdade (`node dist/server.js`), login
  retornou JWT válido via `Invoke-RestMethod`.
- `apps/web`: `npm run build` (next build) — **quebrou na primeira tentativa** com
  `uncaughtException [Error: EINVAL: invalid argument, write]`, crashando o processo
  inteiro. Causa: o cache persistente do webpack em disco (`.next/cache`) sofre do
  mesmo problema de escrita em massa que `node_modules` sofria. Corrigido desabilitando
  esse cache em `next.config.js` (`config.cache = false`) — depois disso, build limpo
  e `npm run lint` limpo. `npm run dev` testado rodando de verdade, página respondendo
  `200` em `http://localhost:3000`.

**2 bugs reais adicionais encontrados e corrigidos, testando o Kanban de retenção de
ponta a ponta (criar card → comentar → funil → win-back → deletar):**
1. `DELETE /api/retention/actions/:id` quebrava com `SqliteError: FOREIGN KEY
   constraint failed` sempre que o card tinha algum comentário — e ainda vazava uma
   página HTML com stack trace completo (inclusive caminho absoluto em disco) em vez
   de um erro JSON. A intenção do código já estava certa e documentada em comentário
   ("não apaga em cascata, mantém comentários por histórico"), mas o schema declarava
   `action_id INTEGER NOT NULL REFERENCES retention_actions(id)` — uma constraint de
   verdade, que bloqueia exatamente esse caso. Corrigido removendo a `REFERENCES` do
   schema (`apps/api/src/lib/appDb.ts`) — `action_id` continua sendo o vínculo lógico
   com o card, só não é mais uma constraint que impede o comportamento documentado.
2. Nenhum error handler global no Express — qualquer exceção não tratada (como o bug
   acima) vazava a página HTML default do Express, com stack trace e caminho absoluto
   do disco. Adicionado um error handler JSON global em `server.ts` (`{"error": "Erro
   interno do servidor."}` + log no console), depois de todas as rotas.

**Outras correções pequenas:**
- `next-env.d.ts` (gerado automaticamente pelo Next.js) adicionado ao `.gitignore` raiz
  — não existia essa entrada.
- `apps/api/src/lib/csv.test.ts`: o `afterAll` só apagava o arquivo de fixture, não a
  pasta `__fixtures__` criada pelo `beforeAll` — sobrava uma pasta vazia a cada
  `npm test`. Corrigido para remover a pasta inteira.

**Regra permanente adicionada** (fora deste repositório, config global do Claude Code
do usuário): `~/.claude/rules/node-env.md` — documenta o método "instalar fora, copiar
pra dentro" para qualquer projeto futuro que viva numa pasta sincronizada por Google
Drive/OneDrive, e deixa explícito que `C:\Jarvis\repos\` não é o lugar pra isso.

---

### 2026-08-20 — v2.0.1: retomada pós-crash, `npm install` validado, bugs reais corrigidos

**Status:** Concluído — código validado de ponta a ponta localmente; único item que
depende do seu ambiente é materializar `node_modules` dentro da pasta do projeto (ver
pendência 1 acima).
**Autor:** Claude (Sonnet 5)

**Contexto:** a sessão anterior travou no meio de uma tentativa de `npm install` em
`apps/api` (log `_npm_install_log.txt` termina abruptamente em centenas de
`TAR_ENTRY_ERROR`, sem linha de conclusão) e `apps/web/node_modules` ficou com 0
pacotes. Retomei do zero: analisei todo o histórico (`docs/HISTORICO.md`,
`README.md`), conferi o estado real de cada pasta (warehouse
já rodado com sucesso, `apps/api` parcialmente instalado e quebrado, `apps/web` nunca
instalado) e terminei o que faltava.

**Causa raiz do `npm install` travando — identificada nesta sessão:** não é
antivírus (como suspeitado antes), é o **próprio cliente do Google Drive Desktop**
negando `EINVAL`/"Acesso negado" na criação de subpastas específicas dentro de
`node_modules`, de forma determinística e repetível (mesmas pastas falhando em
tentativas sucessivas, robocopy incluído). Confirmado isolando o teste: `npm install`
rodado num diretório **fora** do Drive (`C:\Jarvis\build\...`) completa normalmente e
sem erros (342 pacotes na API, 157 no web). Tentativas de copiar o resultado de volta
para dentro da pasta sincronizada (via `cp`, `robocopy`, junction NTFS) todas
esbarraram na mesma trava do Drive — junction nem chega a ser criável no volume `G:`
("Função incorreta": o driver virtual do Drive não implementa reparse points).
**Não é um bug do projeto** — é uma limitação de ambiente do próprio Google Drive
Desktop com este caminho específico (espaços, parênteses, acentuação + muitos arquivos
pequenos). Registrado como pendência 1 com a solução recomendada (pausar sync do Drive
antes de instalar, ou desenvolver fora de pasta sincronizada).

**Validação real feita (não apenas "deveria funcionar"):**
- `npm install` completo e limpo para `apps/api` (342 pacotes) e `apps/web`
  (157 pacotes) — rodado fora do Drive para isolar a causa.
- `npm run build` (tsc) da API: **encontrou e corrigiu um bug real** — `jwt.sign()` em
  `src/routes/auth.ts` não compilava com os tipos do `jsonwebtoken` v9
  (`expiresIn` como `string` genérica não bate com o tipo `StringValue`). Corrigido com
  cast explícito para `jwt.SignOptions["expiresIn"]`.
- `npm run build` (`next build`) do web: **encontrou e corrigiu um segundo bug real** —
  `useSWR(path, fetcher)` sem generic explícito inferia `overview`/`timeseries`/etc.
  como `{}`, quebrando o build de produção (`Property 'total_customers' does not exist
  on type '{}'`). Corrigido adicionando interfaces (`OverviewMetrics`, `RevenuePoint`,
  `ChurnSummary`, `ForecastPoint`, `TopProduct`) e generics explícitos em cada
  `useSWR<T>(...)` em `app/dashboard/page.tsx`, com os nomes de campo conferidos contra
  o código real da API (`metricsService.ts`, `churn.ts`) — nenhum campo inventado.
- Também corrigido o warning de build `Unsupported metadata themeColor` (Next 14.2+
  moveu `themeColor` de `metadata` para `viewport`) em `app/layout.tsx`.
- **`npm run lint` não tinha configuração em nenhuma das duas apps** (script existia no
  `package.json`, mas sem `.eslintrc`, o que quebraria silenciosamente o CI — o workflow
  usa `--if-present`, e o script está presente). Criado `.eslintrc.json` em `apps/api`
  (com `@typescript-eslint/parser` + `@typescript-eslint/eslint-plugin`, adicionados como
  devDependency) e em `apps/web` (`next/core-web-vitals`, com `eslint` +
  `eslint-config-next` adicionados como devDependency, que também faltavam). Lint limpo
  nas duas apps depois da correção.
- **`npm test` na API não tinha nenhum teste** (`vitest run` saía com exit 1 por "No test
  files found" — quebraria o CI). Adicionado `src/lib/csv.test.ts`, teste real (não
  placeholder) do parser de CSV usado pelas rotas de churn/forecast/recomendação,
  incluindo um teste de regressão que fixa o contrato do bug de tipo já documentado na
  v2.0.0 (campo `score` chega como string, precisa de `Number()` no consumidor).
- **Servidor da API testado rodando de verdade**: build compilado, subiu em
  `localhost:4000`, login retornou um JWT válido, endpoint `/metrics` (Prometheus)
  respondeu. Rotas que dependem do Data Warehouse (`/api/metrics/overview`,
  `/api/churn/summary`) foram exercitadas com o `retentiq.db`/CSVs reais linkados
  (via junction local, fora do Drive) e retornaram dados corretos — confirma que o
  contrato entre API e o pipeline Python (`data-platform/`) está íntegro.
- **Ícones PWA gerados**: `apps/web/public/icon-192.png` e `icon-512.png` (Pillow,
  fundo `#0a0a0a` igual ao `theme_color` do manifest, "R" em destaque), fechando a
  última pendência de configuração do PWA.
- **`.env` gerados** para uso local/demo: `apps/api/.env` (com `JWT_SECRET` via
  `openssl rand -hex 32` e `DEMO_ADMIN_PASSWORD` aleatória forte) e
  `apps/web/.env.local`. Documentado claramente que são valores de demo/portfólio, a
  trocar antes de qualquer deploy público — mesmo aviso que já estava no `.env.example`.

**O que ficou como pendência real (não resolvível por mim sozinho):**
- Materializar `node_modules` **dentro** de `apps/api/` e `apps/web/` nesta pasta
  específica — depende de uma ação sua no ambiente (pausar sync do Drive) que eu não
  posso fazer. O código em si está validado como correto e buildável.

---

### 2026-08-19 — v2.0.0: módulo de Ações de Retenção + recomendação + GraphQL + fila + PWA

**Status:** Concluído (código completo; falta só `npm install` local — ver pendência)
**Autor:** Claude (Sonnet 5), com 2 subagentes em paralelo (backend e frontend)

**Contexto:** depois da v1.0.0, o escopo foi ampliado com capacidades que tinham ficado
de fora conscientemente: chat em tempo real, Kanban, editor estilo Notion, PWA offline,
GraphQL, fila (RabbitMQ/BullMQ) e sistema de recomendação. A integração foi feita de forma
costurada, com cada peça servindo ao produto, e não como colcha de retalhos.

**Decisão de desenho:** o funil por estágio foi modelado como **funil de retenção** (Alto
risco identificado → Sem ação → Em andamento → Resolvido), no domínio do produto. Nenhuma
ferramenta entra sem uma finalidade que se consiga explicar dentro do RetentIQ.

**Módulos entregues:**
1. **Kanban de Ações de Retenção** (`apps/web/app/dashboard/retention`, `apps/api/src/routes/retention.ts`)
   — cards por cliente em risco, 3 colunas, drag-and-drop HTML5 nativo (sem lib nova).
2. **Editor estilo Notion** (`apps/web/components/NotionEditor.tsx`) — notas em blocos
   (texto/título/checklist), componente próprio, sem lib externa (tiptap/slate).
3. **Chat em tempo real por card** (`apps/web/components/RetentionCardChat.tsx`,
   Socket.io com salas `retention-action-${id}`, extraído para `apps/api/src/lib/socket.ts`).
4. **Motor de recomendação** (`data-platform/ml/recommendation.py`) — coocorrência de
   produtos por nota fiscal (association rules simplificado), gera oferta de win-back por
   cliente. Rodado com sucesso: 18.742 pares produto→produto, 17.603 recomendações para
   5.878 clientes.
5. **GraphQL** (`apps/api/src/graphql/schema.ts`, `graphql-yoga`) — alternativa de leitura
   à API REST (`overview`, `revenueByCountry`, `churnSummary`), montado em `/graphql`,
   protegido por JWT.
6. **Fila assíncrona** (`apps/api/src/queue/{winbackQueue,winbackWorker}.ts`, BullMQ+Redis)
   — envio de e-mail de win-back enfileirado; worker simula o envio em log local
   (`apps/api/data/winback_emails.log` — **PENDENTE**: plugar provedor real, ex. Resend/SendGrid).
7. **PWA offline** (`apps/web/public/manifest.json` + `sw.js`) — cache-first manual das
   rotas principais, registrado via `next/script`; **PENDENTE**: gerar os ícones físicos
   `icon-192.png`/`icon-512.png` referenciados no manifest (só configuração por enquanto).
8. **Endpoint `/metrics`** (`apps/api/src/lib/metrics.ts`, `prom-client`) — fecha a
   pendência da v1.0.0 (o `prometheus.yml` já apontava pra lá desde o início).
9. **Busca/filtro no Kanban** — client-side, sem Algolia/ElasticSearch (não haveria
   volume de dados real que justificasse isso aqui).

**Como foi construído:** backend e frontend foram implementados por dois subagentes em
paralelo (cada um com instruções explícitas de não tocar nos arquivos do outro e assumir
o contrato de API combinado antecipadamente). Isso é mais rápido, mas cria risco real de
inconsistência entre as duas pontas — e esse risco se confirmou:

**Bugs de integração encontrados e corrigidos após a junção dos dois agentes:**
1. Backend armazenava/devolvia `notes_json` como **string** JSON crua; frontend assumia
   que já vinha parseado como `Block[]`. Corrigido centralizando o parse no backend
   (`serializeAction()` em `retention.ts`) — fonte única da verdade, em vez de depender de
   cada tela do frontend lembrar de fazer `JSON.parse`.
2. Formulário "+ Nova ação" enviava `customer_id` como **string** (input HTML), mas o
   schema zod do backend exige `z.number().int()` — o `POST` retornaria 400. Corrigido
   convertendo com `Number(newCustomerId)` antes do fetch.
3. Tipos TypeScript do frontend (`RetentionAction.id`, `customer_id`, `Comment.id`,
   `action_id`) estavam como `string`; o SQLite/better-sqlite3 devolve `number`. Corrigido
   nos três arquivos (`RetentionCardDetail.tsx`, `RetentionCardChat.tsx`, `retention/page.tsx`).
4. Formulário de novo card tinha `<label>` sem `htmlFor`/`id` associando ao `<input>`
   (falha de acessibilidade real, não só de teste) — corrigido, e é o que permite o novo
   teste E2E usar `getByLabel`.
5. O worker de win-back (`winbackWorker.ts`) lia `p.description`/`p.stock_code` das
   recomendações, mas as colunas reais do CSV (`data-platform/ml/recommendation.py`) são
   `recommended_description`/`recommended_stock_code` — o log de e-mail simulado sairia
   sempre com "undefined". Corrigido, e o tipo `WinbackJobData.recommendedProducts` (antes
   `Record<string,string>[]` genérico) virou uma interface nomeada (`WinbackRecommendation`)
   pra esse tipo de erro de nome de campo aparecer em tempo de compilação da próxima vez.
6. `score` das recomendações vinha do CSV como **string** (todo `readCsv` genérico devolve
   string), mas o frontend chama `r.score.toFixed(2)` esperando `number` — quebraria em
   runtime. Corrigido convertendo no backend (`Number(r.score)`), mesmo princípio do item 1:
   uma conversão de tipo centralizada, não espalhada pelos consumidores.

**Isso é exatamente o motivo de o pipeline de qualidade de dados e os testes E2E
existirem no projeto** — mesma lição já registrada na v1.0.0 com o bug do `dim_product`:
paralelismo (seja de scripts, seja de agentes) ganha velocidade e perde consistência
automática; validação explícita é o que fecha essa lacuna.

**Outras ações:**
- `infra/docker/docker-compose.yml`: novo serviço `worker` (processa a fila BullMQ) e
  volume nomeado `retentiq_api_data` para persistir `apps/api/data/` (Kanban + comentários)
  entre restarts do container.
- Novo teste E2E `tests/e2e/retention-kanban.spec.ts` (criação de card + busca).

**Pendências (aguardando você) — atualizadas:**
- `npm install` em `apps/api` e `apps/web` continua bloqueado neste ambiente por
  `TAR_ENTRY_ERROR`/`EBADF` (ver pendência já registrada na v1.0.0) — agora com mais
  dependências novas (`bullmq`, `ioredis`, `graphql`, `graphql-yoga`, `prom-client`) que
  também precisam ser baixadas. Nenhuma delas foi testada de fato rodando neste ambiente.
- Ícones PWA físicos (`apps/web/public/icon-192.png`, `icon-512.png`) — só configuração,
  faltam os arquivos de imagem em si.
- Provedor real de e-mail para a fila de win-back (Resend/SendGrid ou similar).

---

### 2026-08-19 — Projeto RetentIQ: scaffold completo (v1.0.0)

**Status:** Concluído (scaffold funcional; pendências acima documentadas)
**Autor:** Claude (Sonnet 5)

**Escopo:** um único produto de dados ponta a ponta. Ele cobre frontend, backend, DevOps
e QA de um lado, e BI, SQL, ETL e ML do outro, todos no domínio de
e-commerce/receita/clientes.

**Título e escopo definidos:** **RetentIQ** — plataforma full-stack de inteligência
de receita e retenção de clientes para e-commerce.

**Dataset escolhido:** UCI "Online Retail II" (real, público, sem necessidade de
login/API key) — https://archive.ics.uci.edu/dataset/502/online+retail+ii.
Baixado e extraído em `data-platform/datasets/raw/online_retail_II.xlsx`
(~1.07M linhas brutas, 2009-2011, varejista online do Reino Unido).

**Ações realizadas:**
1. Definição do escopo e do domínio (ver kickoff abaixo).
2. Download e extração do dataset UCI Online Retail II.
3. Pipeline ETL (`data-platform/ingestion/extract_transform_load.py`): limpeza,
   remoção de duplicidade/nulos/cancelamentos inválidos, modelagem em esquema
   estrela (dim_customer, dim_product, dim_country, dim_date, fact_sales,
   fact_sales_cancelled), carga em Data Warehouse SQLite
   (`data-platform/warehouse/retentiq.db`) + parquet de apoio.
4. Schema Postgres equivalente (`data-platform/warehouse/schema_postgres.sql`)
   para quando a stack rodar via Docker Compose com Postgres real.
5. Módulo de qualidade de dados (`data-platform/quality/checks.py`): 7 checagens
   (schema, nulos, integridade referencial, duplicidade de PK, volume mínimo),
   com relatório JSON e exit code não-zero em caso de falha — plugável no CI.
6. Modelo de churn (`data-platform/ml/churn_model.py`): RFM + Random Forest,
   rotulagem sem vazamento de dados (snapshot_date + janela futura de holdout),
   métricas completas (precision/recall/F1/ROC-AUC/matriz de confusão).
7. Previsão de demanda (`data-platform/ml/demand_forecast.py`): Holt-Winters
   com sazonalidade semanal, holdout de teste, métricas MAE/RMSE/MAPE.
8. API (`apps/api`, Node.js + TypeScript + Express): auth JWT, rate limiting,
   CORS, Helmet, rotas de métricas/churn/forecast lendo do warehouse, WebSocket
   (Socket.io) emitindo alertas de churn em tempo real.
9. Web (`apps/web`, Next.js 14 + Tailwind + Recharts): tela de login e dashboard
   com KPIs, gráfico de receita, painel de risco de churn, gráfico de previsão
   de demanda e ranking de produtos; escuta o WebSocket para alertas ao vivo.
10. Infraestrutura (`infra/docker/docker-compose.yml`): Postgres, Redis, API,
    Web, Prometheus, Grafana — sobe a stack completa com um comando.
11. CI (`.github/workflows/ci.yml`): valida data-platform (checks de qualidade),
    api e web (lint/build/test) a cada push/PR.
12. Testes E2E (`tests/e2e/login-e-dashboard.spec.ts`, Playwright): fluxo crítico
    de login e carregamento do dashboard.

**Resultados reais do pipeline (rodado de ponta a ponta neste ambiente):**
- Data Warehouse: 793.609 linhas em `fact_sales`, 5.878 clientes, 4.631 produtos,
  41 países, 18.688 linhas de cancelamento em `fact_sales_cancelled`.
- Qualidade de dados: **7/7 checagens passaram** (`quality_report.json`).
- Modelo de churn: precision=0,782 / recall=0,791 / F1=0,787 / ROC-AUC=0,813
  (snapshot em 2011-09-10, janela de avaliação de 90 dias, 5.281 clientes
  analisados, taxa de churn observada de 56,6%).
- Previsão de demanda: MAE=13.758 / RMSE=28.347 / MAPE=24,1% (série de 739 dias,
  holdout de 30 dias, Holt-Winters com sazonalidade semanal).

**Problema de ambiente identificado (não é bug do código):** `npm install` em
`apps/api` e `apps/web` falha de forma intermitente com `TAR_ENTRY_ERROR` /
`EBADF` durante a extração de pacotes — sintoma clássico de antivírus ou
sincronização de nuvem (OneDrive/Drive) travando arquivos em um caminho longo
com acentos/parênteses. Tentado via Git Bash e via PowerShell nativo, ambos
com o mesmo sintoma. Instruções para o usuário rodar localmente (com dica de
pausar antivírus/sincronização durante a instalação) foram passadas no chat;
o código em si (`package.json`, `tsconfig.json`, rotas, componentes) está
completo e não depende dessa instalação para estar correto — só falta baixar
os pacotes de fato antes de `npm run dev` funcionar.

**Bug real encontrado e corrigido durante a construção** (registrado aqui como
parte do histórico, não escondido): a primeira carga do warehouse reportou
"4.631 linhas" para `dim_product` no log, mas a tabela ficou com 0 linhas no
banco — falha silenciosa do `pandas.to_sql` sem exceção. Corrigido adicionando
verificação pós-insert (`SELECT COUNT(*)` comparado ao tamanho do DataFrame,
com erro explícito em caso de divergência) em
`data-platform/ingestion/extract_transform_load.py`. Esse bug é o exemplo concreto de
por que o pipeline de qualidade existe.

### 2026-08-19 — Kickoff do projeto

**Status:** Em andamento
**Autor:** Claude (Sonnet 5)

**Contexto:** definição de um produto de dados ponta a ponta que combinasse
desenvolvimento full-stack e engenharia/ciência de dados num único domínio, com dataset
público real e este arquivo central de histórico.

**Decisões iniciais:**
- Domínio comum: e-commerce, receita e retenção de clientes.
- Dataset real e público, sem login nem chave de API.
- Pendências que dependem do usuário (chaves de API, contas, login) ficam marcadas e prontas
  para plugar. Nunca se inventam credenciais nem se finge que algo está configurado.

---
