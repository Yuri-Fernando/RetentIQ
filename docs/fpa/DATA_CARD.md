# Data card — casos de dados do Retail FP&A

Os casos são **segregados**: cada linha de fato e cada snapshot carrega `case_id`, nenhum total
cruza casos e não há conversão de moeda. Os dados brutos ficam em
`data-platform/datasets/raw/fpa/` (fora do Git); o repositório versiona só scripts,
manifestos e resultados agregados.

| Caso | Origem | Moeda | Período | Fonte / licença | Estado |
|---|---|---|---|---|---|
| A `uci_gbp` | real observado | GBP | 2009-12 → 2011-12 | UCI Online Retail II, CC BY 4.0 (lido do `retentiq.db` legado) | ingerido e conciliado |
| B `olist_brl` | real observado | BRL | compras 2016-09 → 2018-10 | Kaggle `olistbr/brazilian-ecommerce`, CC BY-NC-SA 4.0 | baixado (CLI oficial) e ingerido |
| C `lab_omni_brl` | **sintético** | BRL | 2023-11 → 2026-10 (actual) + budget 2026/2027 + forecast até 2028-04 | gerador do projeto (`synthetic-retail-1.0.0`, seed 42) | gerado |
| D `cvm_public_brl` | real público | BRL | DFP 2021–2025, ITR 2022–2026 | Portal de Dados Abertos CVM (ODbL) | baixado e ingerido |
| E M5 (opcional) | — | USD | — | Kaggle competition (exige aceite de regras) | **não implementado** (ver LIMITATIONS) |
| Macro (opcional) | — | — | — | IBGE SIDRA / BCB SGS | **não implementado**; SIDRA respondeu 403 na raiz |

## Caso A — UCI Online Retail II

- **Entrada:** `fact_sales` (793.609 linhas) e `fact_sales_cancelled` (18.688) do warehouse legado,
  em modo somente leitura. A política de limpeza do ETL legado não foi alterada.
- **Conciliação real (2026-11-30):** receita bruta GBP 17.685.460,62 contra a baseline de
  17.685.460,64 do README. A diferença de −2 centavos vem do arredondamento linha a linha dos
  valores `REAL` do legado, e a tolerância declarada é de 100 centavos.
- **N/A:** CMV, tributos, lojas, canais, campanhas, budget.
- **Meses incompletos:** dez/2011 (dados até 09/12) fica fora do forecast. Dez/2009 começa em
  01/12 e é tratado como completo.

## Caso B — Olist

- **Arquivos validados por schema:** orders, order_items, order_payments, customers, products,
  sellers, category_translation. Reviews e geolocation não são usados.
- **Contagens reais:** 99.441 pedidos, 112.650 itens, 103.886 linhas de pagamento, nenhuma perda
  no ETL (entrada = saída).
- **Grãos:**
  - item = `order_id + order_item_id`, com cada linha contando como 1 unidade (inferência
    documentada);
  - pagamento agregado por `order_id` antes de qualquer cruzamento;
  - rateio item a item só pela política explícita (pro rata de price+freight, maior resto, soma
    exata conferida no gate O07).
- **Status:** entregue 96.478 · em trânsito 1.729 · cancelado 625 · indisponível 609. Cancelado
  não implica estorno comprovado.
- **Pagamento × (itens + frete):** 99,69% dos pedidos batem até R$ 0,01. As diferenças vêm de
  juros de parcelamento e vouchers, e não se força igualdade.
- **Meses incompletos:** são os que têm menos de 80% dos dias com alguma compra (início de 2016,
  dez/2016, set–out/2018). Não há nenhuma compra em nov/2016. O forecast usa a maior sequência
  contígua de meses completos.
- **N/A:** receita líquida da Olist, CMV, canal, loja (seller ≠ loja), budget.

## Caso C — Laboratório omnichannel (sintético)

- **Empresa fictícia "Varejo Lab".** Nenhum número representa empresa real.
- **Dimensões:**
  - 8 categorias, cada uma com preço base, razão de custo, alíquota simplificada, devolução e
    sazonalidade próprias;
  - SKUs com lançamentos e descontinuações;
  - lojas físicas mais um CD de e-commerce;
  - 3 canais: loja física, e-commerce 1P e marketplace externo (com comissão);
  - 5 centros de custo, campanhas (Dia das Mães, Black Friday, Natal), CAPEX/D&A, estoque com
    roll-forward e GL em partidas dobradas.
- **Perfis:**

  | Perfil | SKUs | Lojas físicas | Linhas de vendas | Uso |
  |---|---|---|---|---|
  | small | 24 | 3 | ~3,3 mil | CI e testes |
  | medium | 200 | 6 | 44.480 | demo e banco padrão |
  | large | 600 | 40 | até ~0,9 mi | benchmark local (não executado nesta entrega) |

- **Anomalias injetadas** (o gabarito está no snapshot `quality` e na página 11):
  - **AN-01:** choque de custo de +12% em Smartphones desde 2026-03;
  - **AN-02:** ruptura de TV e Vídeo numa loja em 2026-06;
  - **AN-03:** desconto de 25% mal precificado em Eletroportáteis em 2026-09;
  - **AN-04:** estouro de OPEX de marketing em 2026-09;
  - **AN-05:** lançamento de receita duplicado no GL de 2026-08.
- **Identidades exatas por linha:** líquida = bruta − deduções; CMV = (qtd − devolução) × custo
  vigente. O GL é balanceado por lançamento.

## Caso D — CVM

- **Companhias resolvidas pelo cadastro CVM em 2026-11-30:**
  - Magazine Luiza S.A.: CD_CVM 22470, CNPJ 47.960.950/0001-21;
  - Grupo Casas Bahia S.A.: CD_CVM 6505, que consta como **em recuperação judicial**.
- **Arquivos:** 5 DFP + 5 ITR + cadastro, com SHA-256 em
  `datasets/raw/fpa/cvm/manifest.json`. São 11.122 linhas consolidadas das duas companhias, todas
  na escala `MIL` e em BRL.
- **Validação real:** Q1+Q2+Q3+Q4 = DFP anual em todas as contas da DRE × exercícios verificados
  (gate D04). As reapresentações ficam preservadas por `VERSAO`, por exemplo o ITR 3T23 da Magalu
  na versão 3.
- **Projeção:** estimativa autoral de cenários dos próximos 4 trimestres (crescimento histórico
  ±3 p.p., margem bruta ±1 p.p.). Não é guidance nem orçamento.

## Metadados por métrica

Cada métrica tem origem `real_observed | derived_real | synthetic | derived_mixed | unavailable`
em `dim_metric_provenance`, visível na página 11. Uma métrica com insumo sintético nunca
herda o rótulo real.
