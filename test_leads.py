"""Does China's credit impulse lead copper, iron ore, AUD and KOSPI?

Reads credit_impulse_v0.csv (from build_impulse.py) and raw asset prices:
  FRED PCOPPUSDM  copper, USD/t, monthly average (IMF)
  FRED PIORECRUSDM iron ore, USD/t, monthly average (IMF)
  FRED DEXUSAL     USD per AUD, daily -> monthly average
  FRED DTWEXBGS    broad US dollar index, daily -> monthly average (control)
  Yahoo ^KS11      KOSPI, monthly close

Method:
  * Asset returns = 12-month log change, in %.
  * Cross-correlation: corr(impulse at t-k, asset y/y return at t), k = 0..18 months.
    A peak at k > 0 means the impulse leads.
  * Tradeable check: the impulse for month t is published mid t+1, so leads of 0-1
    months are not usable in real time.
  * Regression at each asset's best lag (k >= 2), with the dollar's y/y change as a
    control, Newey-West (HAC, 12 lags) standard errors because y/y returns overlap.
  * Split sample: before vs from 2021.

Run: python test_leads.py   -> lead_lag_results.csv, lead_lag_v0.png, overlay_v0.png
"""
import json, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd
import statsmodels.api as sm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
LAGS = range(0, 19)

def latest(p): return sorted(RAW.glob(p))[-1]

def fred(code, how="mean"):
    d = pd.read_csv(latest(f"fred_{code}_*"))
    d.columns = ["date", "v"]
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    d = d.dropna()
    d["m"] = pd.PeriodIndex(pd.to_datetime(d["date"]), freq="M")
    return d.groupby("m")["v"].mean()

def kospi():
    j = json.loads(latest("yahoo_KS11_monthly_*").read_text())["chart"]["result"][0]
    kst = dt.timezone(dt.timedelta(hours=9))
    idx = [pd.Period(dt.datetime.fromtimestamp(t, kst).date(), freq="M") for t in j["timestamp"]]
    s = pd.Series(j["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna()
    return s.groupby(level=0).last()

def load():
    ci = pd.read_csv(HERE / "credit_impulse_v0.csv", index_col=0)
    ci.index = pd.PeriodIndex(ci.index, freq="M")
    px = pd.DataFrame({"Copper": fred("PCOPPUSDM"), "Iron ore": fred("PIORECRUSDM"),
                       "AUD/USD": fred("DEXUSAL"), "KOSPI": kospi(), "USD broad": fred("DTWEXBGS")})
    px = px[px.index >= pd.Period("2014-01", "M")]
    yoy = 100 * np.log(px / px.shift(12))
    return ci, yoy

ASSETS = ["Copper", "Iron ore", "AUD/USD", "KOSPI"]

def xcorr(imp, ret):
    out = {}
    for k in LAGS:
        d = pd.concat([imp.shift(k), ret], axis=1).dropna()
        out[k] = (d.iloc[:, 0].corr(d.iloc[:, 1]), len(d))
    return out

def hac_reg(imp, ret, usd, k):
    d = pd.concat([imp.shift(k).rename("imp"), usd.rename("usd"), ret.rename("ret")], axis=1).dropna()
    X = sm.add_constant(d[["imp", "usd"]])
    m = sm.OLS(d["ret"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    return m.params["imp"], m.tvalues["imp"], m.rsquared, len(d)

def main():
    ci, yoy = load()
    rows = []
    best = {}
    for name, col in (("ex-govt", "impulse_ex_govt_pct_gdp"), ("headline", "impulse_headline_pct_gdp")):
        imp = ci[col].dropna()
        for a in ASSETS:
            xc = xcorr(imp, yoy[a])
            for k, (r, n) in xc.items():
                rows.append(dict(impulse=name, asset=a, lag=k, corr=r, n=n))
            kb = max((k for k in LAGS if k >= 2), key=lambda k: xc[k][0])
            b, t, r2, n = hac_reg(imp, yoy[a], yoy["USD broad"], kb)
            # split sample (ex-govt only: headline starts 2020-12)
            split = {}
            if name == "ex-govt":
                for lab, lo, hi in (("pre2021", "2016-01", "2020-12"), ("from2021", "2021-01", "2026-12")):
                    r_ = yoy[a][(yoy.index >= pd.Period(lo, "M")) & (yoy.index <= pd.Period(hi, "M"))]
                    d = pd.concat([imp.shift(kb), r_], axis=1).dropna()
                    split[lab] = d.iloc[:, 0].corr(d.iloc[:, 1])
            best[(name, a)] = dict(impulse=name, asset=a, best_lag=kb, corr=xc[kb][0], n=xc[kb][1],
                                   beta_pp_per_1pct=b, hac_t=t, r2_with_usd=r2,
                                   corr_pre2021=split.get("pre2021"), corr_from2021=split.get("from2021"))
    pd.DataFrame(rows).to_csv(HERE / "lead_lag_all.csv", index=False, float_format="%.3f")
    res = pd.DataFrame(best.values())
    res.to_csv(HERE / "lead_lag_results.csv", index=False, float_format="%.3f")
    print(res.round(2).to_string(index=False))
    charts(pd.DataFrame(rows), res, ci, yoy)

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"

def style(ax):
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)

def charts(all_, res, ci, yoy):
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), dpi=200, sharey=True)
    for ax, a in zip(axes.flat, ASSETS):
        for name, c in (("ex-govt", ORANGE), ("headline", BLUE)):
            d = all_[(all_.asset == a) & (all_.impulse == name)]
            ax.plot(d.lag, d["corr"], color=c, lw=2, marker="o", ms=3,
                    label="Ex-government bonds (2016-26)" if name == "ex-govt" else "Headline (2020-26, short sample)")
        ax.axhline(0, color=INK2, lw=1)
        ax.axvspan(-0.5, 1.5, color="#f2f2f2", lw=0)
        ax.set_title(a, loc="left", fontsize=11, color=INK)
        ax.set_xticks(range(0, 19, 3)); style(ax)
    axes[0, 0].text(0, -0.85, "not tradeable\n(publication lag)", fontsize=7, color=INK2)
    for ax in axes[1]: ax.set_xlabel("Impulse leads asset by (months)", color=INK2, fontsize=9)
    for ax in axes[:, 0]: ax.set_ylabel("Correlation with asset y/y %", color=INK2, fontsize=9)
    axes[0, 0].set_ylim(-1, 1)
    axes[0, 1].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("How far does China's credit impulse lead each asset?", x=0.01, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.005, "Correlation of the impulse k months earlier with the asset's 12-month log return. "
             "Overlapping returns: treat correlations as descriptive, not significance tests.", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.97)); fig.savefig(HERE / "lead_lag_v0.png"); plt.close(fig)

    # overlay: standardised impulse shifted by best lag vs asset return
    imp = ci["impulse_ex_govt_pct_gdp"].dropna()
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), dpi=200, sharey=True)
    for ax, a in zip(axes.flat, ASSETS):
        k = int(res[(res.impulse == "ex-govt") & (res.asset == a)].best_lag.iloc[0])
        s = imp.shift(k); s.index = s.index + 0  # shifted series aligned to asset month
        r = yoy[a][yoy.index >= imp.index[0]]
        z = lambda x: (x - x.mean()) / x.std()
        ax.plot(r.index.to_timestamp(), z(r), color=INK2, lw=1.6, label=f"{a} y/y return")
        si = s.dropna(); ax.plot(si.index.to_timestamp(), z(si), color=ORANGE, lw=2, label=f"Impulse, {k} months earlier")
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_title(f"{a}: impulse moved forward {k} months", loc="left", fontsize=10, color=INK)
        ax.legend(frameon=False, fontsize=7, loc="upper left"); style(ax)
    for ax in axes[:, 0]: ax.set_ylabel("Standard deviations from mean", color=INK2, fontsize=9)
    fig.suptitle("Ex-government-bond impulse vs asset returns, both standardised", x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(HERE / "overlay_v0.png"); plt.close(fig)

if __name__ == "__main__":
    main()
