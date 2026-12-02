"""
Forecast de volume com validação temporal honesta (docs/fpa/MODEL_CARD.md).

- Modelos: naive, seasonal naive (12 meses) e ETS/Holt-Winters (statsmodels).
  ML (LightGBM) **não** é usado: com ~36 observações mensais por série não há
  base para justificar; a decisão está registrada no model card.
- Backtest rolling-origin: em cada origem t o modelo só vê y[:t] (sem vazamento),
  horizontes 1..H. Métricas: WAPE, MAE e bias (fórmulas da spec §5.3).
- Campeão = menor WAPE fora da amostra; empate favorece o modelo mais simples.
  Se o naive ganhar, usa-se o naive.
- Intervalos: quantis empíricos dos erros por horizonte estimados na 1ª metade das
  origens e cobertura medida na 2ª metade (calibração fora da amostra).
- Hierarquia: previsão por série folha (categoria × canal) e total por soma
  (bottom-up) — coerente por construção.
"""
from __future__ import annotations

import warnings
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

MODEL_ORDER = ["naive", "seasonal_naive", "ets"]  # do mais simples ao mais complexo


def f_naive(y: np.ndarray, h: int) -> np.ndarray:
    return np.repeat(float(y[-1]), h)


def f_seasonal_naive(y: np.ndarray, h: int, m: int = 12) -> np.ndarray:
    if len(y) < m:
        return f_naive(y, h)
    last = y[-m:]
    return np.array([float(last[i % m]) for i in range(h)])


def f_ets(y: np.ndarray, h: int, m: int = 12) -> np.ndarray:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    y = np.asarray(y, dtype=float)
    if len(y) < 2 * m or np.all(y == y[0]):
        return f_seasonal_naive(y, h, m)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal="add",
                                     seasonal_periods=m, initialization_method="estimated")
        fit = model.fit(optimized=True)
        fc = fit.forecast(h)
    return np.maximum(np.asarray(fc, dtype=float), 0.0)  # volume não negativo


MODELS: Dict[str, Callable[[np.ndarray, int], np.ndarray]] = {
    "naive": f_naive, "seasonal_naive": f_seasonal_naive, "ets": f_ets,
}


def wape(actual, pred) -> Optional[float]:
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    den = np.abs(a).sum()
    return None if den == 0 else float(np.abs(a - p).sum() / den)


def bias(actual, pred) -> Optional[float]:
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    den = np.abs(a).sum()
    return None if den == 0 else float((p - a).sum() / den)


def mae(actual, pred) -> Optional[float]:
    a = np.asarray(actual, float)
    return None if len(a) == 0 else float(np.abs(a - np.asarray(pred, float)).mean())


def backtest(y: pd.Series, horizon: int = 6, min_train: int = 24, models=MODEL_ORDER) -> pd.DataFrame:
    """Rolling-origin: uma linha por (modelo, origem, horizonte)."""
    vals = y.to_numpy(dtype=float)
    idx = list(y.index)
    rows = []
    for t in range(min_train, len(vals)):
        train = vals[:t]  # nada a partir de t entra no ajuste
        h = min(horizon, len(vals) - t)
        for name in models:
            fc = MODELS[name](train, h)
            for k in range(h):
                rows.append({"model": name, "origin": idx[t - 1], "target": idx[t + k], "h": k + 1,
                             "actual": vals[t + k], "pred": float(fc[k])})
    return pd.DataFrame(rows)


def score(bt: pd.DataFrame) -> pd.DataFrame:
    """Métricas por modelo e horizonte (h = 0 → todos os horizontes)."""
    out = []
    for model, g in bt.groupby("model"):
        out.append({"model": model, "h": 0, "wape": wape(g.actual, g.pred), "mae": mae(g.actual, g.pred),
                    "bias": bias(g.actual, g.pred), "n": len(g)})
        for h, gh in g.groupby("h"):
            out.append({"model": model, "h": int(h), "wape": wape(gh.actual, gh.pred), "mae": mae(gh.actual, gh.pred),
                        "bias": bias(gh.actual, gh.pred), "n": len(gh)})
    return pd.DataFrame(out)


def champion(scores: pd.DataFrame) -> str:
    s = scores[scores.h == 0].dropna(subset=["wape"]).copy()
    if s.empty:
        return "naive"
    s["order"] = s.model.map({m: i for i, m in enumerate(MODEL_ORDER)})
    s = s.sort_values(["wape", "order"])
    best = s.iloc[0]
    # tolerância: um modelo mais simples dentro de 0,5 p.p. de WAPE vence (parcimônia)
    simpler = s[(s.order < best.order) & (s.wape <= best.wape + 0.005)]
    return str(simpler.sort_values("order").iloc[0].model) if not simpler.empty else str(best.model)


def interval_calibration(bt: pd.DataFrame, model: str, lo_q: float = 0.1, hi_q: float = 0.9) -> Dict[str, object]:
    """Quantis de erro relativo por horizonte (1ª metade das origens) e cobertura na 2ª metade."""
    g = bt[bt.model == model].copy()
    if g.empty:
        return {"quantiles": {}, "coverage": None, "nominal": hi_q - lo_q}
    origins = sorted(g.origin.unique())
    cut = origins[len(origins) // 2]
    fit, test = g[g.origin < cut], g[g.origin >= cut]
    fit = fit[fit.pred > 0]
    q = {}
    for h, gh in fit.groupby("h"):
        ratio = gh.actual / gh.pred
        q[int(h)] = (float(ratio.quantile(lo_q)), float(ratio.quantile(hi_q)))
    covered = []
    for _, r in test.iterrows():
        if r.h in q and r.pred > 0:
            lo, hi = q[r.h]
            covered.append(lo * r.pred <= r.actual <= hi * r.pred)
    return {"quantiles": q, "coverage": float(np.mean(covered)) if covered else None,
            "nominal": round(hi_q - lo_q, 4), "n_test": len(covered)}


def forecast_series(y: pd.Series, horizon: int, model: str, quantiles: Optional[dict] = None) -> pd.DataFrame:
    vals = y.to_numpy(dtype=float)
    last = pd.Period(y.index[-1], freq="M")
    fc = MODELS[model](vals, horizon)
    rows = []
    for k in range(horizon):
        lo = hi = None
        if quantiles:
            qk = quantiles.get(k + 1) or quantiles.get(max(quantiles))
            lo, hi = fc[k] * qk[0], fc[k] * qk[1]
        rows.append({"period": str(last + k + 1), "pred": float(fc[k]), "lo": lo, "hi": hi, "h": k + 1})
    return pd.DataFrame(rows)


def hierarchical_forecast(panel: pd.DataFrame, series_cols: List[str], value: str, horizon: int,
                          cutoff: str, bt_horizon: int = 6, min_train: int = 24) -> Dict[str, object]:
    """Backtest + seleção + previsão por série folha; total por soma (bottom-up).

    `panel`: colunas period + series_cols + value. Só períodos <= cutoff entram.
    """
    hist = panel[panel.period <= cutoff]
    periods = sorted(hist.period.unique())
    leaf_results, all_bt, fcs = [], [], []
    for key, g in hist.groupby(series_cols):
        key = key if isinstance(key, tuple) else (key,)
        y = g.groupby("period")[value].sum().reindex(periods, fill_value=0)
        bt = backtest(y, bt_horizon, min_train)
        sc = score(bt)
        champ = champion(sc)
        cal = interval_calibration(bt, champ)
        fc = forecast_series(y, horizon, champ, cal["quantiles"])
        for c, v in zip(series_cols, key):
            fc[c] = v
            bt[c] = v
        fcs.append(fc)
        all_bt.append(bt)
        row = {c: v for c, v in zip(series_cols, key)}
        s0 = sc[sc.h == 0].set_index("model")
        row.update({"champion": champ, "coverage": cal["coverage"], "nominal": cal["nominal"]})
        for m in MODEL_ORDER:
            row[f"wape_{m}"] = None if m not in s0.index else s0.loc[m, "wape"]
        leaf_results.append(row)
    bt_all = pd.concat(all_bt, ignore_index=True)
    # backtest do total: soma das previsões folha por (modelo campeão de cada folha)
    champ_map = {tuple(r[c] for c in series_cols): r["champion"] for r in leaf_results}
    bt_all["is_champion"] = [champ_map[tuple(r[c] for c in series_cols)] == r["model"] for _, r in bt_all.iterrows()]
    tot = bt_all[bt_all.is_champion].groupby(["origin", "target", "h"])[["actual", "pred"]].sum().reset_index()
    total_scores = {"wape": wape(tot.actual, tot.pred), "bias": bias(tot.actual, tot.pred),
                    "by_h": {int(h): wape(g.actual, g.pred) for h, g in tot.groupby("h")}}
    naive_tot = bt_all[bt_all.model == "seasonal_naive"].groupby(["origin", "target", "h"])[["actual", "pred"]].sum()
    total_scores["wape_seasonal_naive_only"] = wape(naive_tot.actual, naive_tot.pred)
    return {"leaves": pd.DataFrame(leaf_results), "forecast": pd.concat(fcs, ignore_index=True),
            "backtest": bt_all, "total_scores": total_scores, "cutoff": cutoff}
