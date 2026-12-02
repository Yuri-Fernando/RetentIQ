# Política financeira — Retail FP&A (`fpa-policy-1.0`)

Toda regra abaixo está implementada no motor Python (`data-platform/fpa/`) e coberta por
teste. A versão da política vai em todo snapshot (`fpa_run.policy_version`). Se uma regra
mudar, a versão muda.

## 1. Dinheiro, arredondamento e nulos

| Regra | Implementação | Teste |
|---|---|---|
| Valores persistidos em **centavos inteiros** | `money.to_cents`, colunas `*_cents INTEGER` | `test_core_finance::test_to_cents_*` |
| Arredondamento **ROUND_HALF_UP** (simétrico, afasta do zero) | `money.to_cents`, `planning._c`, `synthetic_retail._cents` | idem |
| Cálculos exatos em `Decimal`/`Fraction` (PVM, VPL) | `variance.pvm`, `viability.npv` | `test_variance_pvm` |
| Denominador zero ou ausente → **N/A (None)**, nunca 0 | `money.safe_ratio`, `pct_change` | `test_zero_denominator_is_none_not_zero` |
| Nulo nunca vira zero; soma só de nulos é nula | `money.sum_cents` | `test_sum_cents_missing_is_not_zero` |
| Percentuais **ponderados** (razão das somas, não média de razões) | `pnl.statement`, `profitability.by_dimension` | `test_lab_statement_subtotals_and_weighted_pct` |
| Moeda explícita por caso; **sem conversão de câmbio** | `provenance.CASES`, `dim_case.currency` | `test_case_segregation_in_fact_tables` |

## 2. DRE gerencial e convenção de sinais

Os valores são guardados **com sinal**: receitas positivas; deduções, custos e despesas
negativos. Consequências:

- subtotal = soma algébrica dos componentes;
- **favorabilidade uniforme**: Δ = actual − base > 0 é favorável em qualquer linha (um custo
  menor que o orçado gera Δ positivo);
- Δ% = Δ / |base|, que fica N/A com base zero. Margens variam em pontos percentuais.

Hierarquia do laboratório (`pnl.LAB_TEMPLATE`):

```
Receita bruta (RB)
(−) Deduções (DED): descontos comerciais · devoluções · tributos sobre vendas (simplificado)
= Receita líquida (RL)
(−) CMV: custo vigente no mês × unidades líquidas de devolução
= Lucro bruto (LB)
(−) Despesas variáveis (DV): frete · meios de pagamento · comissões (vendedores e marketplace)
= Margem de contribuição (MC)
(−) Despesas fixas operacionais (DF): ocupação · pessoal de lojas · CD · TI · pessoal adm · serviços · marketing · mídia de campanhas
= EBITDA gerencial
(−) D&A (CAPEX linear)
= EBIT
(±) Resultado financeiro (simplificado: −dívida líquida sintética × 1,05% a.m.)
= LAIR
(−) IR/CSLL (34% do LAIR mensal positivo; simplificação didática, sem compensação de prejuízo)
= Resultado líquido
```

- **Tributos sobre vendas e IR/CSLL são simplificações rotuladas.** Não há apuração fiscal real.
- **Sem D&A verificável, não há EBITDA.** No caso CVM, o "EBITDA calculado" é EBIT (conta 3.05)
  mais as linhas de depreciação/amortização da DFC (6.01.01.xx), com as contas usadas
  registradas. Não é o EBITDA ajustado divulgado pela companhia.
- **UCI e Olist têm templates próprios** (`UCI_TEMPLATE`, `OLIST_TEMPLATE`). Linhas sem insumo
  observado (CMV, despesas, receita líquida da Olist) ficam N/A com o motivo. Não se cria
  hierarquia fictícia.
- **Caixa ≠ lucro:** o GL sintético separa recebíveis e passivos; a DRE é por competência
  (mês da venda).

## 3. Reconhecimento por caso

| Caso | Receita reconhecida | Observações |
|---|---|---|
| A — UCI (GBP) | Quantidade × preço das notas não canceladas; cancelamentos ('C…') como dedução | Linha de nota ≠ pedido; não é receita contábil após tributos |
| B — Olist (BRL) | Não há receita da Olist; mostra-se **GMV** (soma de `price`) e frete informado de itens **entregues**, por mês de compra | `price` não é custo; pagamentos têm grão próprio (pedido) |
| C — Laboratório (BRL) | Bruta = qtd × preço de lista; descontos, devoluções e tributos sobre vendas deduzidos por linha | Sintético; identidades exatas por linha |
| D — CVM (BRL) | Valores publicados (DFP/ITR consolidados) | Escala `MIL`/`UNIDADE` aplicada; última versão ou visão as-of |

## 4. PVM (preço, volume, mix)

Convenção **sequencial**, sobre itens comparáveis (com quantidade > 0 nas duas bases):

```
Q0 = Σq0, Q1 = Σq1, mix0_i = q0_i/Q0, mix1_i = q1_i/Q1, p = valor/quantidade
Volume = (Q1 − Q0) × Σ mix0_i·p0_i
Mix    = Q1 × Σ (mix1_i − mix0_i)·p0_i
Preço  = Q1 × Σ mix1_i·(p1_i − p0_i)
```

- Identidade exata em `Fraction`, verificada por `assert` no código.
- Linhas próprias para: **itens novos** (q0 = 0), **descontinuados** (q1 = 0), **valor sem
  quantidade** (quantidade 0 com valor ≠ 0) e **arredondamento** (diferença entre o Δ em centavos
  e a soma dos efeitos arredondados). Nada fica escondido.
- Quantidade negativa (devolução líquida) é excluída e listada, nunca zerada.
- Golden cases da especificação:
  - base A 60×10 + B 40×20 = 1.400; atual A 50×11 + B 70×19 = 1.880 → volume +280, mix +220,
    preço −20 (Δ 480);
  - variação A 40×11 + B 80×19 → +280/+320/−40 (Δ 560).
- **Bridge de lucro bruto:** o custo C = Σq·c é decomposto com a mesma fórmula; ΔLB = (Vol_R − Vol_C)
  + (Mix_R − Mix_C) + Preço_R − CustoUnit_C + novos + descontinuados + sem quantidade + arredondamento.
- **Grão declarado de cada bridge:** categoria × canal (actual vs budget, o grão do plano) e SKU
  (YoY). Bridges de grãos diferentes nunca são somados.

## 5. Budget e forecast

- **Grão do plano:** mês × categoria × canal (vendas, CMV, variáveis); mês × folha da DRE (fixos, D&A).
- **Árvore de drivers:** ver `planning.py`; o mesmo motor (`driver_leaves`) calcula o budget, o
  rolling forecast e o what-if.
- **Bottom-up:** volume do mesmo mês do último ano × (1 + crescimento); preço e custo médios
  dos 12 meses anteriores × reajuste; taxas dos 12 meses anteriores; fixos × inflação.
- **Top-down:** RL dos últimos 12 meses × (1 + meta), distribuída por pesos de sazonalidade que
  somam exatamente 1. Reconciliação reportada (gap) ou aplicada (`scale_units`).
- **Workflow:** draft → submitted → approved → locked; rejected volta para nova versão. O
  aprovado/travado é imutável por trigger no SQLite (motor e API). Há segregação de funções: o
  autor não aprova.
- **Forecast ≠ budget:** o outlook do ano = actual até o corte + forecast dos meses seguintes. O
  budget aprovado nunca é sobrescrito.

## 6. Rentabilidade e rateio

- Contribuição = RL − CMV − despesas variáveis atribuíveis (por linha de venda).
- Custos fixos de loja são atribuídos diretamente à loja. O **overhead central não é rateado** na
  visão padrão.
- A visão "após rateio" é separada: o driver é a participação na RL, com rateio pelo maior resto
  (a soma alocada é igual ao total, coberto por teste property-based).

## 7. Campanhas e viabilidade

- ROI incremental = (contribuição incremental antes do investimento − investimento) / investimento,
  só com investimento > 0.
- ROAS = receita / mídia. É métrica de receita, não de lucro.
- Break-even = (investimento + perda de margem nas vendas que já ocorreriam) / contribuição
  unitária da campanha. Contribuição ≤ 0 → inviável (sem número).
- VPL = Σ FCF_t/(1+r)^t com t0 = investimento. A TIR é calculada por bisseção, só com troca de
  sinal. O payback é simples e descontado.
- **Uplift é premissa.** Associação observacional (campanha × meses vizinhos) é rotulada como
  tal. Efeito causal só com A/B randomizado (`experimentation/`, exemplo sintético rotulado).

## 8. Fechamento

- Checagens do laboratório (C01–C10):
  - GL balanceado;
  - receita bruta, deduções, CMV e OPEX do subledger × GL;
  - identidade por linha;
  - roll-forward de estoque e saldo não negativo;
  - unidades vendidas × movimentação de estoque;
  - quebra × materialidade.
- **Falha crítica bloqueia o fechamento.** Ajustes são lançamentos balanceados por cima do GL
  (nunca editam o original), com autor, motivo e aprovação de outra pessoa. Reabertura exige
  papel de controller e motivo, e fica registrada na trilha append-only.
- Olist: só a conciliação suportada (chaves, órfãos, pagamento × itens+frete). UCI: conciliação
  com a baseline documentada. CVM: soma dos trimestres = DFP anual.

## 9. CVM — trimestres, versões e escala

- Companhia resolvida pelo cadastro CVM (termo → exatamente 1 companhia ativa; senão erro).
- Apenas demonstrações **consolidadas** e `ORDEM_EXERC = ÚLTIMO`.
- Trimestre: linha 3M do ITR. Quando só há acumulado, a diferença é tomada entre acumulados do
  mesmo exercício. **Q4 = DFP anual − 9M do ITR**, só para contas de fluxo (DRE/DFC), nunca para
  balanço.
- Versões (`VERSAO`) guardadas com `DT_RECEB`; a visão padrão usa a última e a as-of usa a
  versão entregue até a data.
