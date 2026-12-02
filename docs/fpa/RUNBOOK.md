# Runbook — Retail FP&A

Comandos a partir da raiz do repositório. Python 3.10 com `data-platform/requirements.txt`.
Opcional: `data-platform/requirements-optional.txt` instala `python-pptx` (PPTX executivo) e
`kaggle` (download do Olist).
Node ≥ 18 com `node_modules` em `apps/api` e `apps/web`.

## 1. Quickstart offline (sem rede, só sintético + fixture)

```bash
python data-platform/fpa/cli.py build --case lab --profile small --db data-platform/warehouse/fpa_demo.db
python data-platform/fpa/cli.py build --case olist --fixture --db data-platform/warehouse/fpa_demo.db   # rotulado FIXTURE
python data-platform/fpa/cli.py export --db data-platform/warehouse/fpa_demo.db
```

## 2. Dados reais (rede; downloads ficam fora do Git)

```bash
# CVM: DFP 2021–2025, ITR 2022–2026 e cadastro (idempotente: só rebaixa se o SHA mudar)
python data-platform/fpa/cli.py fetch --source cvm
# Olist: CLI oficial do Kaggle (`pip install kaggle`) e credencial da SUA conta
#   (KAGGLE_API_TOKEN, ~/.kaggle/access_token ou ~/.kaggle/kaggle.json), com termos aceitos no site.
python data-platform/fpa/cli.py fetch --source olist
#   Sem credencial: baixe o ZIP manualmente e importe com fpa.sources.olist.import_manual(...)
# UCI: usa o warehouse legado (rode antes o ETL do RetentIQ se ainda não existir)
python data-platform/ingestion/extract_transform_load.py
```

## 3. Build completo e exportação

```bash
python data-platform/fpa/cli.py build --case all --profile medium   # ~4–5 min na máquina de referência
python data-platform/fpa/cli.py export
```

- `build --case olist` **sem** o ZIP real falha com mensagem. Nunca cai para fixture sozinho.
- Um gate crítico que falha marca o run como `failed_quality`, e a API continua servindo o
  último run publicado.
- Versões de budget travadas não são sobrescritas: reconstruir com outro perfil ou seed no mesmo
  banco é recusado. Use outro `--db`.

## 4. API e web

```bash
# apps/api/.env (copiar de .env.example): JWT_SECRET, DEMO_ADMIN_*, FPA_DEMO_PASSWORD, FPA_PYTHON_BIN
cd apps/api && npm run dev          # http://localhost:4000
cd apps/web && npm run dev          # http://localhost:3000 → login → /fpa
```

Personas fictícias: `analista@`, `gestor@`, `controller@`, `viewer@retentiq.dev`, todas com a
senha `FPA_DEMO_PASSWORD`. O admin demo existente tem todas as permissões.

## 5. Testes

```bash
python -m pytest data-platform/tests/fpa -q          # motor FP&A (testes de dado real fazem SKIP sem os arquivos)
python -m pytest experimentation/tests data-platform/tests -q   # regressão completa (inclui o legado)
cd apps/api && npm run lint && npm run build && npm test
cd apps/web && npm run lint && npm run build
# E2E (web via `next start -p 3100` + API na porta compilada em NEXT_PUBLIC_API_URL, com RATE_LIMIT_PER_MIN alto e um FPA_STATE_DB_PATH NOVO):
cd apps/web && NODE_PATH=$PWD/node_modules FPA_WEB_URL=http://localhost:3100 E2E_FPA_PASSWORD=... \
  [PW_CHROMIUM_PATH=<chrome-headless-shell.exe já instalado>] node_modules/.bin/playwright test -c playwright.fpa.config.ts
# smoke ponta a ponta com a API rodando:
BASE_URL=http://localhost:4000 FPA_DEMO_PASSWORD=... node apps/api/scripts/fpa-smoke.mjs docs/fpa/evidence/api_smoke.json
```

## 6. Problemas conhecidos

| Sintoma | Causa | Ação |
|---|---|---|
| API cai com `Assertion failed: (env) != nullptr` | better-sqlite3 11.10 + Node 24 finalizando statements no GC | já mitigado com cache de statements (`src/lib/stmtCache.ts`); se voltar a acontecer, rode a API em Node 20/22 LTS |
| `npm install`/`npx` falham | projeto em pasta do Google Drive e cache do npm num disco ausente | instalar fora e copiar (ver `docs/HISTORICO.md`); usar `node_modules/.bin/<ferramenta>` direto |
| Arquivos do `G:` lidos com 0 bytes | disco do cache do Google Drive desconectado | reconectar o disco do cache e reiniciar o Drive; não gravar nada enquanto isso |
| Benchmark de latência com respostas 429 | rate limit global de 120 req/min | `fpa-latency.mjs` já espera a janela e falha se qualquer resposta não for 200 |
| Job do what-if falha com "falha no motor" | Python ou `FPA_PYTHON_BIN` errado | conferir `FPA_PYTHON_BIN` e rodar o CLI manualmente com o mesmo payload por stdin |
