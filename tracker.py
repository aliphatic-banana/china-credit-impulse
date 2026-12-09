"""Live tracker: refresh data, rebuild the impulse, log the signal, write the web page.

Run monthly (GitHub Action does this automatically, see .github/workflows/update.yml):

    python tracker.py            # refresh prices, rebuild, log, write docs/
    python tracker.py --offline  # skip downloads, rebuild from raw/ only

The only manual input is the PBoC's monthly TSF release (year-to-date figures),
added with add_release.py. Everything else is downloaded.

Signal (from the backtest in FINDINGS_v1.md): the ex-government-bond ("private")
impulse as published, compared with 3 months earlier.
  RISING  -> historically higher next-12-month returns for copper, iron ore, AUD, KOSPI
  FALLING -> historically lower
"""
import json, sys, datetime as dt, html
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
RAW, DOCS = HERE / "raw", HERE / "docs"
LOG = HERE / "signal_log.csv"
FRED = ["PCOPPUSDM", "PIORECRUSDM", "DEXUSAL", "DTWEXBGS", "CHNGDPNQDSMEI"]
YAHOO = ["KS11", "SOX", "GSPC"]
ASSETS = {"copper": "Copper (USD/t)", "iron_ore": "Iron ore (USD/t)", "audusd": "AUD/USD", "kospi": "KOSPI"}
INK, INK2, GRID, BLUE, ORANGE = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230"

# ---------- 1. downloads ----------
def refresh_prices():
    import requests
    warnings = []
    for code in FRED:
        try:
            r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}", timeout=60)
            r.raise_for_status()
            assert r.text.startswith("observation_date"), "unexpected FRED response"
            (RAW / f"fred_{code}.csv").write_text(r.text)
        except Exception as e:
            warnings.append(f"FRED {code}: {e}")
    end = int(dt.datetime.now(dt.timezone.utc).timestamp())
    for code in YAHOO:
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/%5E{code}",
                             params={"period1": 946684800, "period2": end, "interval": "1mo"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
            r.raise_for_status()
            assert r.json()["chart"]["result"][0]["timestamp"], "empty Yahoo response"
            (RAW / f"yahoo_{code}_monthly.json").write_text(r.text)
        except Exception as e:
            warnings.append(f"Yahoo {code}: {e}")
    return warnings

# ---------- 2. prices (latest observation, not monthly average) ----------
def daily_or_monthly_fred(code):
    d = pd.read_csv(RAW / f"fred_{code}.csv")
    d.columns = ["date", "v"]
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    d = d.dropna()
    d["date"] = pd.to_datetime(d["date"])
    return d.set_index("date")["v"]

def yahoo_series(code):
    j = json.loads((RAW / f"yahoo_{code}_monthly.json").read_text())["chart"]["result"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s")
    return pd.Series(j["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna()

def price_series():
    return {"copper": daily_or_monthly_fred("PCOPPUSDM"), "iron_ore": daily_or_monthly_fred("PIORECRUSDM"),
            "audusd": daily_or_monthly_fred("DEXUSAL"), "kospi": yahoo_series("KS11")}

def latest_prices():
    s = price_series()
    out = {}
    for k, v in s.items():
        last_date, last = v.index[-1], v.iloc[-1]
        prior = v[v.index <= last_date - pd.DateOffset(years=1)]
        out[k] = dict(price=float(last), date=last_date.strftime("%Y-%m-%d"),
                      ret_12m=float(100 * np.log(last / prior.iloc[-1])) if len(prior) else None)
    return out

# ---------- 3. signal ----------
def current_signal(ci):
    p = ci["impulse_ex_govt_pct_gdp"].dropna()
    h = ci["impulse_headline_pct_gdp"].dropna()
    m = p.index[-1]
    chg = p.iloc[-1] - p.iloc[-4]
    return dict(data_month=m, private=float(p.iloc[-1]), private_3m=float(chg),
                signal="RISING" if chg > 0 else "FALLING",
                headline=float(h.iloc[-1]), headline_3m=float(h.iloc[-1] - h.iloc[-4]))

def history_by_signal(ci):
    """Average next-12-month return after a rising vs falling signal, full backtest sample."""
    from test_leads import fred, kospi
    p = ci["impulse_ex_govt_pct_gdp"].dropna()
    p.index = pd.PeriodIndex(p.index, freq="M")
    known = p.copy(); known.index = known.index + 1          # usable the month after
    chg = known.diff(3)
    px = {"copper": fred("PCOPPUSDM"), "iron_ore": fred("PIORECRUSDM"), "audusd": fred("DEXUSAL"), "kospi": kospi()}
    out = {}
    for k, s in px.items():
        f = 100 * np.log(s.shift(-12) / s)
        d = pd.concat([chg.rename("c"), f.rename("f")], axis=1).dropna()
        out[k] = dict(rising=float(d[d.c > 0].f.mean()), falling=float(d[d.c <= 0].f.mean()),
                      n=int(len(d)), hit=float(((d.c > 0) == (d.f > 0)).mean()),
                      start=str(d.index[0]), end=str(d.index[-1]))
    return out

# ---------- 4. append-only log ----------
LOG_COLS = ["logged_on", "data_month", "signal", "private_impulse", "private_3m_change",
            "headline_impulse", "copper", "iron_ore", "audusd", "kospi", "note"]

def update_log(sig, prices, today):
    log = pd.read_csv(LOG, dtype=str) if LOG.exists() else pd.DataFrame(columns=LOG_COLS)
    if str(sig["data_month"]) in set(log["data_month"]):
        return log, False
    row = dict(logged_on=today, data_month=str(sig["data_month"]), signal=sig["signal"],
               private_impulse=f'{sig["private"]:.2f}', private_3m_change=f'{sig["private_3m"]:+.2f}',
               headline_impulse=f'{sig["headline"]:.2f}', note="",
               **{k: f'{prices[k]["price"]:.4f}'.rstrip('0').rstrip('.') for k in ASSETS})
    log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)
    log.to_csv(LOG, index=False)
    return log, True

def mark_log(log, prices):
    rows = []
    for _, r in log.iterrows():
        perf = {}
        for k in ASSETS:
            try:
                perf[k] = 100 * np.log(prices[k]["price"] / float(r[k]))
            except (ValueError, TypeError, ZeroDivisionError):
                perf[k] = None
        rows.append((r, perf))
    return rows

# ---------- 5. charts ----------
def style(ax):
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)

def recent_chart(ci, path):
    d = ci.copy(); d.index = pd.PeriodIndex(d.index, freq="M")
    d = d[d.index >= d.index.max() - 35]
    p = d["impulse_ex_govt_pct_gdp"]; chg = p.diff(3)
    x = d.index.to_timestamp()
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=160)
    for i in range(len(d)):
        if pd.notna(chg.iloc[i]):
            ax.axvspan(x[i] - pd.Timedelta(days=15), x[i] + pd.Timedelta(days=15),
                       color="#e3f0fc" if chg.iloc[i] > 0 else "#f2f2f2", lw=0)
    ax.axhline(0, color=INK2, lw=1)
    ax.plot(x, p, color=ORANGE, lw=2.2, label="Private credit (ex-government bonds)")
    ax.plot(x, d["impulse_headline_pct_gdp"], color=BLUE, lw=2.2, label="Headline (total TSF)")
    for col in ("impulse_ex_govt_pct_gdp", "impulse_headline_pct_gdp"):
        ax.annotate(f"{d[col].iloc[-1]:+.1f}", (x[-1], d[col].iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK)
    style(ax)
    ax.set_ylabel("% of 12-month GDP", color=INK2, fontsize=9)
    ax.set_title("Last 3 years. Blue shading = private impulse rising (3-month change > 0)", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)

# ---------- 6. page ----------
def fmt(v, nd=1, sign=True):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return f"{v:+.{nd}f}" if sign else f"{v:,.{nd}f}"

def write_page(sig, prices, hist, marked, warnings, today, an):
    DOCS.mkdir(exist_ok=True)
    m = sig["data_month"]
    pub = (m + 1).strftime("%b %Y")
    rising = sig["signal"] == "RISING"
    L, D, S = an["link"], an["direction"], an["live"]
    def pill(st):
        cls = {"Holding": "up", "Weak": "mid", "Broken": "down"}[st]
        return f"<span class='pill {cls}'>{st}</span>"
    rows_assets = "".join(
        f"<tr><td>{ASSETS[k]}</td><td class=n>{prices[k]['price']:,.{4 if k == 'audusd' else 0}f}</td>"
        f"<td class=n>{fmt(prices[k]['ret_12m'])}%</td>"
        f"<td class=n>{fmt(D[k]['pre']['rising'])}% / {fmt(D[k]['pre']['falling'])}%</td>"
        f"<td class=n>{fmt(D[k]['post']['rising'])}% / {fmt(D[k]['post']['falling'])}%</td>"
        f"<td>{pill(L[k]['status'])}</td></tr>"
        for k in ASSETS)
    rows_link = "".join(
        f"<tr><td>{ASSETS[k].split(' (')[0]}</td><td class=n>{L[k]['corr_pre']:+.2f}</td><td class=n>{L[k]['corr_post']:+.2f}</td>"
        f"<td class=n>{L[k]['roll_now']:+.2f}</td><td>{pill(L[k]['status'])}</td></tr>" for k in ASSETS)
    def live_cell(k):
        s = S[k]
        if s["scored"] == 0:
            return f"none scored yet (first on {s['next_due']})" if s["next_due"] else "none yet"
        return f"{s['right']} of {s['scored']} right"
    rows_score = "".join(
        f"<tr><td>{ASSETS[k].split(' (')[0]}</td><td class=n>{100 * D[k]['pre']['hit']:.0f}%</td>"
        f"<td class=n>{100 * D[k]['post']['hit']:.0f}%</td><td class=n>{D[k]['post']['spread']:+.1f} pp</td>"
        f"<td>{live_cell(k)}</td></tr>" for k in ASSETS)
    d0 = next(iter(D.values()))
    rows_log = "".join(
        f"<tr><td>{html.escape(r['logged_on'])}</td><td>{html.escape(r['data_month'])}</td>"
        f"<td><span class='pill {'up' if r['signal'] == 'RISING' else 'down'}'>{html.escape(r['signal'])}</span></td>"
        f"<td class=n>{float(r['private_impulse']):+.2f}</td><td class=n>{html.escape(r['private_3m_change'])}</td>"
        + "".join(f"<td class=n>{fmt(perf[k])}%</td>" for k in ASSETS) + "</tr>"
        for r, perf in reversed(marked))
    warn = ("<p class=warn>Some downloads failed on the last run; older data kept: "
            + html.escape("; ".join(warnings)) + "</p>") if warnings else ""
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>China Credit Impulse Tracker</title>
<style>
:root{{--bg:#fff;--fg:#191919;--mut:#666;--line:#e6e6e6;--card:#fafafa;--up:#1a6fd1;--upbg:#e3f0fc;--dn:#555;--dnbg:#eee;--mid:#8a5a00;--midbg:#fbf0dc}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151515;--fg:#eee;--mut:#9c9c9c;--line:#333;--card:#1d1d1d;--up:#6fb0ff;--upbg:#13304f;--dn:#ccc;--dnbg:#2a2a2a;--mid:#f0c060;--midbg:#3a2f18}}
img.chart{{background:#fff;border-radius:6px}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}}
main{{max-width:980px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:28px;margin:0 0 4px}} h2{{font-size:19px;margin:36px 0 8px}}
.sub{{color:var(--mut);margin:0 0 20px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}}
.tile .k{{color:var(--mut);font-size:13px}} .tile .v{{font-size:28px;font-weight:600}} .tile .s{{color:var(--mut);font-size:13px}}
.pill{{display:inline-block;padding:2px 10px;border-radius:999px;font-weight:600;font-size:13px}}
.up{{color:var(--up);background:var(--upbg)}} .down{{color:var(--dn);background:var(--dnbg)}} .mid{{color:var(--mid);background:var(--midbg)}}
.big.pill{{font-size:22px;padding:4px 14px}}
table{{border-collapse:collapse;width:100%;font-size:14px}} th,td{{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left}}
th{{color:var(--mut);font-weight:500}} td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}
.scroll{{overflow-x:auto}} img.chart{{width:100%;height:auto;margin-top:8px}}
.note{{color:var(--mut);font-size:13px}} .warn{{color:#b45309;font-size:13px}}
a{{color:var(--up)}}
</style></head><body><main>
<p class=note><a href="index.html">&larr; China credit regime tracker</a></p>
<h1>China credit impulse tracker</h1>
<p class=sub>Does China's credit cycle still move copper, iron ore, AUD and KOSPI? This page rebuilds China's credit impulse from PBoC total social financing, turns it into a signal, and checks that signal against the four assets every month. Data to {m.strftime('%b %Y')} (PBoC release, {pub}). Page updated {today}.</p>
{warn}
<div class=tiles>
 <div class=tile><div class=k>Signal (private impulse, 3-month direction)</div>
  <div class=v><span class="pill big {'up' if rising else 'down'}">{sig['signal']}</span></div>
  <div class=s>3-month change {sig['private_3m']:+.2f} pp</div></div>
 <div class=tile><div class=k>Private credit impulse</div><div class=v>{sig['private']:+.1f}%</div><div class=s>of GDP, ex-government bonds</div></div>
 <div class=tile><div class=k>Headline impulse</div><div class=v>{sig['headline']:+.1f}%</div><div class=s>of GDP, total TSF; 3-month change {sig['headline_3m']:+.2f} pp</div></div>
</div>
<p>{'Private credit is accelerating. In the backtest, all four assets returned more over the next 12 months after a rising signal than after a falling one.' if rising else 'Private credit is decelerating. In the backtest, all four assets returned less over the next 12 months after a falling signal than after a rising one.'}
The level of the impulse stopped leading copper, AUD and KOSPI after 2023; the direction kept working. This is a statistical tilt, not a forecast.</p>

<h2>What the signal means for each asset</h2>
<div class=scroll><table><tr><th>Asset</th><th class=n>Latest</th><th class=n>12m return</th>
<th class=n>Next 12m after rising / falling, 2014-22</th><th class=n>Same, since 2023</th><th>Level link now</th></tr>{rows_assets}</table></div>
<p class=note>Returns are 12-month log returns, averaged over every month the signal was rising or falling (signals {d0['pre']['start']} to {d0['post']['end']}). "Level link now" is the rolling 36-month correlation at a 9-month lead: Holding = 0.3 or more, Weak = 0 to 0.3, Broken = below 0. Copper and iron ore are IMF monthly averages (about one month behind); AUD is daily; KOSPI is the latest monthly close.</p>

<h2>Does the impulse still lead the assets?</h2>
<p>Each panel pushes the private impulse forward 9 months, so if it leads, the orange line should run ahead of the blue one. The dashed part is the impulse already published, showing where it points for the next 9 months.</p>
<img class=chart src="assets_overlay.png" alt="Private credit impulse, 9 months earlier, against the 12-month return of copper, iron ore, AUD and KOSPI">
<img class=chart src="rolling_corr.png" alt="Rolling 36-month correlation between the impulse and each asset">
<div class=scroll><table><tr><th>Asset</th><th class=n>Correlation 2014-22</th><th class=n>Since 2023</th><th class=n>Rolling 36m now</th><th>Status</th></tr>{rows_link}</table></div>
<p class=note>Correlation between the private impulse and the asset's 12-month return 9 months later. The 9-month lead was fixed in advance from the literature, not fitted.</p>

<h2>Scorecard</h2>
<div class=scroll><table><tr><th>Asset</th><th class=n>Hit rate 2014-22</th><th class=n>Hit rate since 2023</th><th class=n>Rising minus falling, since 2023</th><th>Live calls</th></tr>{rows_score}</table></div>
<p class=note>Hit rate = share of months where the asset's next-12-month return had the same sign as the signal (rising = up, falling = down). The backtest columns use the data the signal was found on, so they are not out-of-sample. Live calls are the ones in the signal log below, each scored once 12 months have passed. That is the real test.</p>

<h2>The impulse</h2>
<img class=chart src="recent.png" alt="Private and headline credit impulse, last 3 years, with rising months shaded">
<img class=chart src="impulse_full.png" alt="Private and headline credit impulse since 2013">

<h2>Signal log</h2>
<div class=scroll><table><tr><th>Logged</th><th>Data month</th><th>Signal</th><th class=n>Private impulse</th><th class=n>3m chg</th>
{''.join(f'<th class=n>{ASSETS[k].split(" (")[0]} since</th>' for k in ASSETS)}</tr>{rows_log}</table></div>
<p class=note>Each row is written once, when that month's data first arrives, and never edited. "Since" = log return from the price on the logged date to now.</p>

<h2>Method</h2>
<p class=note>Impulse = (TSF flow over the last 12 months minus the 12 months before) / nominal GDP over the last 12 months. Private = RMB loans, FX loans, entrusted and trust loans, undiscounted bankers' acceptances, corporate bonds and equity (excludes government bonds). Sources: PBoC (via its tables, the MOFCOM data centre copy and monthly releases), NBS, FRED, Yahoo Finance.
Code and full backtest: see the repository README and FINDINGS_v1.md.</p>
</main></body></html>"""
    (DOCS / "impulse.html").write_text(page)  # index.html is the regime page (regime/build_page.py)
    (DOCS / "data.json").write_text(json.dumps(dict(signal={**sig, "data_month": str(m)}, prices=prices,
                                                     history=hist, analysis=an, updated=today), indent=1))

def main():
    today = dt.date.today().isoformat()
    warnings = [] if "--offline" in sys.argv else refresh_prices()
    import build_impulse
    build_impulse.main()
    ci = pd.read_csv(HERE / "credit_impulse_v0.csv", index_col=0)
    sig = current_signal(ci)
    sig["data_month"] = pd.Period(sig["data_month"], freq="M")
    prices = latest_prices()
    hist = history_by_signal(ci)
    log, added = update_log(sig, prices, today)
    DOCS.mkdir(exist_ok=True)
    recent_chart(ci, DOCS / "recent.png")
    (DOCS / "impulse_full.png").write_bytes((HERE / "credit_impulse_v0.png").read_bytes())
    import asset_analysis
    an = asset_analysis.run(DOCS, log, price_series(), today)
    write_page(sig, prices, hist, mark_log(log, prices), warnings, today, an)
    print(f"data {sig['data_month']} | signal {sig['signal']} | private {sig['private']:+.2f} "
          f"(3m {sig['private_3m']:+.2f}) | headline {sig['headline']:+.2f} | log row added: {added}")
    for w in warnings:
        print("WARNING", w)

if __name__ == "__main__":
    main()
