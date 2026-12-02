# Model card — forecast do Retail FP&A

## Propósito

Prever **volume** (unidades por categoria × canal) para o rolling forecast do laboratório e a
receita/GMV mensal dos casos observados. A receita, o CMV e a margem do forecast financeiro do
laboratório **são derivados de drivers** (`planning.rolling_forecast_drivers`), não previstos
diretamente.

## Modelos

| Modelo | Implementação | Quando |
|---|---|---|
| naive | último valor | baseline obrigatório |
| seasonal naive | mesmo mês do ano anterior | exige ≥ 12 observações; senão vira naive |
| ETS / Holt-Winters | `statsmodels` ExponentialSmoothing (tendência aditiva amortecida, sazonalidade aditiva m=12) | exige ≥ 24 observações; senão vira seasonal naive |

**ML (LightGBM/XGBoost) não é usado.** São ~36 observações mensais por série: não há
volume para treinar e validar um modelo de árvore sem sobreajuste, e a especificação manda
não forçar ML. A decisão é reavaliável com dado diário (ex.: M5).

## Validação (sem vazamento)

- **Rolling origin:** em cada origem t o modelo é ajustado só em y[:t] e prevê h = 1..H.
  - Laboratório: treino mínimo de 24 meses, H = 6.
  - UCI e Olist: treino mínimo de 12 meses, H = 3.
- **Teste de vazamento** (`test_backtest_has_no_leakage`): alterar radicalmente o futuro não muda
  nenhuma previsão feita antes dele.
- **Métricas:**
  - WAPE = Σ|real − prev| / Σ|real|;
  - bias = Σ(prev − real) / Σ|real|;
  - MAE;
  - todas ficam N/A com denominador zero. MAPE não é usado (há zeros).
- **Campeão** = menor WAPE fora da amostra. Um modelo mais simples dentro de 0,5 p.p. vence
  (parcimônia). Se o naive ganha, usa-se o naive.
- **Intervalos:** quantis empíricos 10%–90% da razão real/previsto por horizonte, estimados na
  1ª metade das origens. A **cobertura é medida na 2ª metade** (fora da amostra).
- **Hierarquia:** previsão por série folha; o total é a soma (bottom-up), coerente por construção.

## Resultados reais (run de 2026-11-30)

| Caso | Série | Campeão | WAPE campeão | Referência | Viés | Cobertura da banda (nominal 80%) |
|---|---|---|---|---|---|---|
| Laboratório (medium) | unidades, 24 séries cat × canal, total bottom-up | ETS em 16 séries, seasonal naive em 8 | **3,4%** (total) | seasonal naive puro: 10,6% | −2,8% | varia por série: 38%–71% nas séries mostradas (**abaixo do nominal**) |
| UCI | receita líquida mensal (GBP) | seasonal naive (empate com ETS) | 9,0% | naive 30,8% | — | 86,7% (n=15) |
| Olist | GMV mensal de entregues | naive | 8,6% | seasonal naive 52,0% (série em rampa de crescimento) | — | 33,3% (n=9) |

**Leitura honesta:**

- As bandas ficaram **estreitas demais** em várias séries do laboratório e no Olist. A cobertura
  real ficou bem abaixo de 80%: os intervalos não são confiáveis como intervalos de 80% e são
  mostrados com essa ressalva na interface.
- No Olist o naive vence porque a série tem só ~20 meses completos em crescimento; o ETS não
  roda (menos de 24 observações).
- Os números do laboratório são de **dado sintético**. Não validam desempenho em dado real.

## Uso permitido e limites

- Uso em planejamento demonstrativo e para comparar com baseline. Não é previsão de demanda de
  nenhuma empresa real.
- Vendas observadas ≠ demanda latente: rupturas (ex.: AN-02) reduzem o observado.
- Os dados de 2016–2018 (Olist) e 2009–2011 (UCI) não descrevem a atividade atual dessas empresas.
