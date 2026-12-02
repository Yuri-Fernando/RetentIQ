# Limitações e pendências — Retail FP&A

Leia antes de citar qualquer número deste módulo.

## Natureza do projeto

- **Projeto de portfólio, local.** Não há produção, deploy, clientes nem integração com ERP.
- Não há vínculo, parceria nem uso de sistema ou dado interno de nenhuma empresa. Os dados da
  Magazine Luiza e do Grupo Casas Bahia usados aqui são demonstrações **públicas** da CVM.
- O business partnering é **simulação de workflow** com personas fictícias. Não comprova
  experiência real em budget, fechamento ou reuniões com áreas de negócio.

## Dados

| Item | Situação |
|---|---|
| Laboratório (Caso C) | 100% sintético. Margens, budget, GL e rentabilidade do laboratório **não são reais** |
| Tributos e IR/CSLL | Alíquotas fixas didáticas, sem apuração fiscal |
| Olist | GMV ≠ receita da Olist; `price` ≠ custo; sem CMV, canal, loja ou budget; dados de 2016–2018 |
| UCI | Receita de transações em GBP, sem custo; linhas de nota ≠ pedidos; warehouse local anterior à v2.2.0 (sem `etl_load_audit`) |
| CVM | Conferência amostral contra a Central de Resultados do RI **não executada** (pendência manual); EBITDA é calculado (EBIT + D&A da DFC), não o ajustado divulgado; Casas Bahia em recuperação judicial |
| M5 (Walmart) | **Não implementado.** Exige aceite das regras da competição no Kaggle e o núcleo não depende dele |
| Macro (IBGE PMC / BCB SGS) | **Não implementado.** SIDRA respondeu 403 na raiz; não foi feita descoberta das tabelas e séries |
| Perfil `large` (~0,9 mi linhas) | Implementado no gerador, mas **não executado nem medido** nesta entrega |

## Modelos e cálculos

- As bandas de forecast estão **mal calibradas** em várias séries (cobertura fora da amostra
  abaixo de 80%; ver MODEL_CARD).
- O "uplift" das campanhas é premissa. A associação observada não é efeito causal, e o A/B é
  sintético.
- O PVM no nível de produto do Olist tem universo comparável pequeno (alto giro de sortimento).

## Entregáveis com validação parcial

| Entregável | Verificado | Não verificado |
|---|---|---|
| Workbook Excel | abre, 16 abas, SUMIFS emulados em pandas = motor | recálculo nativo (sem Excel/LibreOffice na máquina) |
| Tabelas dinâmicas | — | não geradas (guia em BI_GUIDE) |
| Power BI | CSV/Parquet, DAX e Power Query gerados | PBIX/PBIP não gerado (sem Power BI Desktop) |
| PDF | — | não gerado; o HTML pode ser impresso como PDF |
| Dashboard | `next build` OK; E2E Playwright 4/4 (12 páginas, budget e fechamento por 4 personas, casos reais); 20 screenshots reais | **defeito visual conhecido:** o gráfico "PVM mensal vs budget" (página 5) desenha as barras espremidas à esquerda. Os números da tabela e das pontes estão corretos, mas a correção exige outro build (~36 min no Drive) |

## Ambiente

- Projeto numa pasta do **Google Drive**: builds lentos (sem cache do webpack), coleta de páginas
  do Next com timeout aumentado e um incidente em que o Drive devolveu arquivos vazios.
- **API em Node 24 + better-sqlite3 11.10:** um crash nativo durante o benchmark foi mitigado com
  cache de statements. Recomenda-se rodar em Node 20/22 LTS.
- A latência foi medida com cliente e servidor na mesma máquina, em requisições sequenciais. Não é
  SLO de produção.

## Próximos passos sugeridos

1. Recalcular o workbook no Excel e conferir a aba Checks.
2. Conferência amostral CVM × RI (receita líquida e lucro líquido de 2–3 trimestres).
3. Adaptador M5 com conversão wide → long em DuckDB/Parquet e backtest de 28 dias.
4. Séries macro (SGS: IPCA/Selic; SIDRA: PMC) como contexto ou regressoras com data de
   disponibilidade.
5. Calibração dos intervalos (conformal por horizonte) e benchmark do perfil `large`.
