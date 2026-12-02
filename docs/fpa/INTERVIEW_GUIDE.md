# Guia de entrevista — como explicar (e não exagerar) o módulo de FP&A

## Narrativa honesta para currículo

> Evoluí o RetentIQ, projeto de portfólio, com um módulo autoral de FP&A comercial de varejo
> com motor financeiro único em Python, cobrindo:
> - DRE gerencial, budget driver-based com workflow de aprovação e forecast com backtest
>   rolling-origin;
> - variance e preço-volume-mix exato, rentabilidade e viabilidade de campanhas;
> - conciliação/fechamento com trilha de auditoria;
> - API com controle de acesso por papel, dashboard Next.js e exportações para Excel/Power BI.
>
> Demonstrado em dados públicos reais (Olist, UCI e demonstrações da CVM) e num caso sintético
> explicitamente rotulado.

**Não dizer:** que trabalhou com FP&A em alguma das empresas citadas, que o orçamento é de um cliente, que o sistema
está em produção ou que já conduziu fechamentos ou reuniões de business partnering reais.

## Perguntas prováveis e respostas curtas

**Por que o PVM fecha exatamente?**
Uso a convenção sequencial (volume → mix → preço) calculada em `Fraction`. A soma é uma
identidade algébrica, verificada por `assert`. Arredondo cada efeito para centavo e a diferença
vira a linha "arredondamento". Itens novos, descontinuados e com valor sem quantidade ficam em
linhas próprias. Nos golden cases da especificação: base 1.400; atual 1.880 = volume +280,
mix +220, preço −20.

**Como você trata custo nos bridges?**
O custo total também é Σq·c. Decomponho com a mesma fórmula e o efeito "preço" do custo é o
efeito de custo unitário. Lucro bruto = receita − custo, então o bridge de lucro bruto fecha por
construção. No laboratório o choque de custo injetado aparece como −R$ 0,81 mi no YTD vs budget.

**Budget ≠ forecast?**
O budget aprovado fica travado (trigger no banco e na API, com segregação de funções). O
outlook do ano é actual até o corte + forecast. O mesmo motor de drivers calcula budget,
forecast e what-if.

**Seu forecast é bom?**
No laboratório o WAPE total ficou em 3,4% contra 10,6% do seasonal naive, mas é dado sintético.
No dado real (UCI) o seasonal naive empatou com o ETS (9,0%), e no Olist o naive venceu (série
curta em rampa). As bandas estão mal calibradas e eu mostro isso: cobertura fora da amostra
abaixo de 80%. Escolhi não usar ML porque são ~36 pontos por série.

**Como garantiu que dados reais e sintéticos não se misturam?**
`case_id` em toda tabela e snapshot, um guarda que proíbe operar casos diferentes, moeda por
caso sem câmbio, selo de origem na interface e proveniência por métrica (real, derivado,
sintético, misto, indisponível). O Olist em modo real nunca cai para fixture sem pedido explícito.

**O que você fez com a CVM?**
Resolvi a companhia pelo cadastro oficial (CD_CVM e CNPJ), apliquei a escala `MIL`, usei só
consolidado e guardei as versões (há reapresentações). Derivei os trimestres (Q4 = DFP − 9M,
só para fluxo) e validei Q1+…+Q4 = DFP em todas as contas. O EBITDA é calculado (EBIT + D&A da
DFC) e eu deixo claro que não é o ajustado divulgado.

**Qual foi um bug real que você encontrou?**
- Um teste property-based mostrou que o PVM perdia valor quando havia valor com quantidade zero.
  Virou uma linha explícita.
- Na API, o Node 24 com better-sqlite3 caía num assert nativo sob carga. Isolei e resolvi com
  cache de statements.
- O benchmark de latência estava medindo respostas 429 do rate limit. Corrigi o script para
  falhar em qualquer resposta diferente de 200.

**Fechamento?**
Dez checagens no laboratório: GL balanceado; subledger × GL de receita, deduções, CMV e OPEX;
identidade por linha; roll-forward de estoque; unidades × estoque; materialidade de quebra. Em
ago/2026 há um lançamento de receita duplicado injetado. O fechamento bloqueia, o analista
propõe o estorno, o controller aprova, a revalidação reconcilia e só então o período fecha.
A reabertura exige motivo e fica na trilha append-only.

## Demonstração em 5 minutos

1. Overview: KPIs YTD × budget, outlook e alertas, com o selo SINTÉTICO visível.
2. Variance: a ponte de lucro bruto mostra o efeito de custo unitário.
3. Budget: what-if de +5% de preço, salvar draft, submeter como gestor, aprovar como controller
   e travar.
4. Fechamento: 2026-08 bloqueado, propor o ajuste, aprovar, validar e fechar.
5. Benchmark CVM: margens Magalu × Casas Bahia e a ressalva do EBITDA calculado.
