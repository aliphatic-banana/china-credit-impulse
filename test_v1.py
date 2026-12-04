"""Credit impulse tests, v1: fixed lag, rolling correlation, forward returns, controls.

Builds on test_leads.py (reuses its loaders). Outputs:
  rolling_corr_v1.png      rolling 36-month correlation at a fixed 9-month lead
  forward_v1.png           impulse today vs next-12-month return
  results_v1.csv           every number quoted in FINDINGS_v1.md
"""
import json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd
import statsmodels.api as sm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from test_leads import load, ASSETS, RAW, latest, style, INK, INK2, GRID

HERE = Path(__file__).resolve().parent
LAG = 9          # fixed in advance (literature: 6-12 months), not chosen from the data
WIN = 36         # rolling window, months
COLORS = {"Copper": "#257de0", "Iron ore": "#f47230", "AUD/USD": "#00b894", "KOSPI": "#6a4ce2"}

def yahoo(code):
    j = json.loads(latest(f"yahoo_{code}_monthly_*").read_text())["chart"]["result"][0]
    tz = dt.timezone(dt.timedelta(hours=9 if code == "KS11" else -5))
    idx = [pd.Period(dt.datetime.fromtimestamp(t, tz).date(), freq="M") for t in j["timestamp"]]
    return pd.Series(j["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna().groupby(level=0).last()

def hac(y, X, lags=12):
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    m = sm.OLS(d["y"], sm.add_constant(d.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return m, len(d)

def main():
    ci, yoy = load()
    for c in ("SOX", "GSPC"):
        s = yahoo(c); yoy[c] = 100 * np.log(s / s.shift(12))
    imp = ci["impulse_ex_govt_pct_gdp"].dropna()
    head = ci["impulse_headline_pct_gdp"].dropna()
    rows = []

    # 1. fixed lag, full sample and rolling
    roll = {}
    for a in ASSETS:
        d = pd.concat([imp.shift(LAG).rename("imp"), yoy[a].rename("ret")], axis=1).dropna()
        rows.append(dict(test="fixed_lag_corr", asset=a, value=d.imp.corr(d.ret), n=len(d)))
        roll[a] = d.imp.rolling(WIN).corr(d.ret)
        for lab, lo, hi in (("2014-22", "2014-01", "2022-12"), ("2023-26", "2023-01", "2026-12")):
            dd = d[(d.index >= pd.Period(lo, "M")) & (d.index <= pd.Period(hi, "M"))]
            rows.append(dict(test=f"fixed_lag_corr_{lab}", asset=a, value=dd.imp.corr(dd.ret), n=len(dd)))

    # 2. controls: does the impulse add anything beyond the dollar, US stocks, chips?
    ctrl = {"Copper": ["USD broad", "GSPC"], "Iron ore": ["USD broad", "GSPC"],
            "AUD/USD": ["USD broad", "GSPC"], "KOSPI": ["USD broad", "SOX"]}
    for a in ASSETS:
        X = pd.concat([imp.shift(LAG).rename("imp")] + [yoy[c] for c in ctrl[a]], axis=1)
        X = X.loc[X.dropna().index.intersection(yoy[a].dropna().index)]  # same rows for both models
        m, n = hac(yoy[a], X)
        m0, _ = hac(yoy[a], X.drop(columns="imp"))
        rows.append(dict(test="ctrl_beta_imp", asset=a, value=m.params["imp"], n=n))
        rows.append(dict(test="ctrl_t_imp", asset=a, value=m.tvalues["imp"], n=n))
        rows.append(dict(test="ctrl_r2_added_by_imp", asset=a, value=m.rsquared - m0.rsquared, n=n))

    # 3. forward test: impulse known at end of month t+1 -> return from t+1 to t+13
    fwd = {}
    from test_leads import fred, kospi
    px = {"Copper": fred("PCOPPUSDM"), "Iron ore": fred("PIORECRUSDM"), "AUD/USD": fred("DEXUSAL"), "KOSPI": kospi()}
    known = imp.copy(); known.index = known.index + 1          # publication lag: usable one month later
    dknown = known.diff(3)                                      # direction: change over 3 months
    for a in ASSETS:
        p = px[a]
        f12 = 100 * np.log(p.shift(-12) / p)                    # next-12-month log return from month t
        d = pd.concat([known.rename("lvl"), dknown.rename("chg"), f12.rename("f")], axis=1).dropna()
        fwd[a] = d
        m, n = hac(d["f"], d[["lvl"]])
        rows.append(dict(test="fwd_beta_level", asset=a, value=m.params["lvl"], n=n))
        rows.append(dict(test="fwd_t_level", asset=a, value=m.tvalues["lvl"], n=n))
        m2, _ = hac(d["f"], d[["chg"]])
        rows.append(dict(test="fwd_t_change3m", asset=a, value=m2.tvalues["chg"], n=n))
        on = d[d.chg > 0].f; off = d[d.chg <= 0].f
        rows.append(dict(test="fwd_avg_ret_when_rising", asset=a, value=on.mean(), n=len(on)))
        rows.append(dict(test="fwd_avg_ret_when_falling", asset=a, value=off.mean(), n=len(off)))
        rows.append(dict(test="fwd_hit_rate_rising_means_up", asset=a,
                         value=((d.chg > 0) == (d.f > 0)).mean(), n=len(d)))
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "results_v1.csv", index=False, float_format="%.3f")
    print(res.pivot_table(index="test", columns="asset", values="value").round(2).to_string())

    # charts
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    ax.axhline(0, color=INK2, lw=1)
    ends = sorted(((roll[a].dropna().iloc[-1], a) for a in ASSETS))
    placed = []
    for y, a in ends:                      # nudge end labels apart (min gap 0.07)
        if placed and y - placed[-1][0] < 0.07: y = placed[-1][0] + 0.07
        placed.append((y, a))
    for a in ASSETS:
        r = roll[a].dropna()
        ax.plot(r.index.to_timestamp(), r, color=COLORS[a], lw=2, label=a)
        ly = dict((b, y) for y, b in placed)[a]
        ax.annotate(a, (r.index[-1].to_timestamp(), ly), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK)
    ax.set_ylim(-1, 1); style(ax)
    ax.set_ylabel(f"Rolling {WIN}-month correlation", color=INK2, fontsize=9)
    ax.set_title(f"The link is fading: correlation of the impulse (9 months earlier) with asset returns",
                 loc="left", fontsize=12, color=INK)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="lower left")
    fig.text(0.01, 0.01, "Ex-government-bond impulse; asset 12-month log returns. Each point uses the previous 36 months.",
             fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(HERE / "rolling_corr_v1.png"); plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), dpi=200)
    for ax, a in zip(axes.flat, ASSETS):
        d = fwd[a]
        early = d.index < pd.Period("2023-01", "M")
        ax.scatter(d.lvl[early], d.f[early], s=12, color=COLORS[a], alpha=0.85, label="2014-2022", lw=0)
        ax.scatter(d.lvl[~early], d.f[~early], s=12, facecolors="none", edgecolors=INK2, lw=0.8, label="2023-2025")
        ax.axhline(0, color=INK2, lw=0.8); ax.axvline(0, color=INK2, lw=0.8)
        ax.set_title(a, loc="left", fontsize=11, color=INK); style(ax)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
    for ax in axes[1]: ax.set_xlabel("Impulse when published (% of GDP)", color=INK2, fontsize=9)
    for ax in axes[:, 0]: ax.set_ylabel("Next 12-month return (%)", color=INK2, fontsize=9)
    fig.suptitle("Does today's impulse predict the next 12 months? (each dot = one month)", x=0.01, ha="left",
                 fontsize=13, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(HERE / "forward_v1.png"); plt.close(fig)

def direction_chart():
    """Average next-12-month return when the impulse is rising vs falling, by period."""
    from test_leads import fred, kospi
    ci, _ = load()
    imp = ci["impulse_ex_govt_pct_gdp"].dropna()
    known = imp.copy(); known.index = known.index + 1; chg = known.diff(3)
    px = {"Copper": fred("PCOPPUSDM"), "Iron ore": fred("PIORECRUSDM"), "AUD/USD": fred("DEXUSAL"), "KOSPI": kospi()}
    rows = []
    for a, p in px.items():
        f = 100 * np.log(p.shift(-12) / p)
        d = pd.concat([chg.rename("c"), f.rename("f")], axis=1).dropna()
        for lab, lo, hi in (("2014-2022", "2014-01", "2022-12"), ("2023-2025", "2023-01", "2026-12")):
            x = d[(d.index >= pd.Period(lo, "M")) & (d.index <= pd.Period(hi, "M"))]
            rows.append(dict(asset=a, period=lab, rising=x[x.c > 0].f.mean(), falling=x[x.c <= 0].f.mean(),
                             n_rising=int((x.c > 0).sum()), n_falling=int((x.c <= 0).sum())))
    t = pd.DataFrame(rows); t.to_csv(HERE / "direction_signal_v1.csv", index=False, float_format="%.2f")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), dpi=200, sharey=True)
    w = 0.38
    for ax, lab in zip(axes, ("2014-2022", "2023-2025")):
        s = t[t.period == lab].reset_index(drop=True)
        x = np.arange(len(s))
        ax.bar(x - w/2 - 0.01, s.rising, w, color="#257de0", label="Impulse rising (3-month change > 0)")
        ax.bar(x + w/2 + 0.01, s.falling, w, color="#b3b3b3", label="Impulse falling")
        for i, r in s.iterrows():
            for dx, v in ((-w/2, r.rising), (w/2, r.falling)):
                ax.annotate(f"{v:+.0f}", (i + dx, v), xytext=(0, 3 if v >= 0 else -10), textcoords="offset points",
                            ha="center", fontsize=8, color=INK)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xticks(x, s.asset); ax.set_title(lab, loc="left", fontsize=11, color=INK); style(ax)
    axes[0].set_ylabel("Average next 12-month return (%)", color=INK2, fontsize=9)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("Direction works where the level failed: returns after a rising vs falling impulse",
                 x=0.01, ha="left", fontsize=12, color=INK)
    fig.text(0.01, 0.01, "Ex-government-bond impulse, as published (one-month lag). Overlapping 12-month windows: "
             "about 5 independent observations per period.", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.96)); fig.savefig(HERE / "direction_v1.png"); plt.close(fig)

if __name__ == "__main__":
    main()
    direction_chart()
