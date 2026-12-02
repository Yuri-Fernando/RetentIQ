# Retail FP&A & Commercial Intelligence (RetentIQ v2.3.0)

Módulo de planejamento financeiro comercial de varejo dentro do RetentIQ. As funcionalidades
de churn, retenção, revenue SaaS e experimentação continuam como estavam.

| Documento | Conteúdo |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | fluxo de dados, camadas, modelo, RBAC, segurança |
| [FINANCIAL_POLICY.md](FINANCIAL_POLICY.md) | dinheiro, sinais, DRE, PVM, budget, rateio, campanhas, fechamento, CVM |
| [DATA_CARD.md](DATA_CARD.md) | os 4 casos (UCI, Olist, laboratório, CVM), contagens reais, licenças |
| [MODEL_CARD.md](MODEL_CARD.md) | forecast: modelos, validação, resultados, limites |
| [API.md](API.md) | `/api/fpa/v1` |
| [RUNBOOK.md](RUNBOOK.md) | quickstart offline, dados reais, build, testes, problemas conhecidos |
| [BI_GUIDE.md](BI_GUIDE.md) | Excel, Power BI, pacote executivo: o que foi e o que não foi verificado |
| [TRACEABILITY.md](TRACEABILITY.md) | R01–R11 → código → teste → evidência |
| [LIMITATIONS.md](LIMITATIONS.md) | o que é sintético, parcial ou pendente |
| [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md) | como explicar sem exagerar |
| [IMPLEMENTATION_STATE.md](IMPLEMENTATION_STATE.md) | checkpoint por fase |
| [EVIDENCE_MANIFEST.json](EVIDENCE_MANIFEST.json) | comandos, resultados e SHA-256 das evidências |

## Em uma frase por caso

- **Laboratório (sintético, BRL):** DRE completa, budget travado + draft, rolling forecast,
  variance/PVM, rentabilidade, campanhas, fechamento com GL e cinco anomalias com gabarito.
- **Olist (real, BRL):** GMV, frete, pagamentos em grão próprio, conciliação pedidos × itens ×
  pagamentos, PVM YoY e forecast. Não tem receita líquida nem CMV (N/A).
- **UCI (real, GBP):** receita de transações conciliada com a baseline do legado, PVM YoY por
  stock code e forecast.
- **CVM (real, BRL):** DRE pública da Magazine Luiza e do Grupo Casas Bahia, trimestres
  derivados e validados, benchmark de razões e projeção autoral.

## Começar

```bash
python data-platform/fpa/cli.py build --case all --profile medium
python data-platform/fpa/cli.py export
cd apps/api && npm run dev    # e em outro terminal:  cd apps/web && npm run dev  → /fpa
```
