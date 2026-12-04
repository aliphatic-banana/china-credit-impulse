"""China credit impulse, v0 (first working base).

Builds a 12-month credit impulse from monthly total social financing (TSF) flows:

    CI_t = (sum of last 12m flow  -  sum of the 12m before that) / sum of last 12m nominal GDP

Two versions:
  * headline   = total TSF (includes government bonds; valid from Dec 2020, see notes)
  * ex-govt    = sum of the TSF lines that are private credit: RMB loans, FX loans,
                 entrusted loans, trust loans, undiscounted bankers' acceptances,
                 corporate bonds, non-financial equity. Excludes government bonds
                 (and the small ABS / write-off items). Consistent from 2015.

Data (raw copies saved in ./raw, dated):
  * TSF monthly flows, Jan 2015 - Apr 2026: MOFCOM data centre table of PBoC TSF
    (data.mofcom.gov.cn, via akshare.macro_china_social_financing). RMB 100m.
  * Quarterly nominal GDP: FRED CHNGDPNQDSMEI (OECD, NBS source) to 2022Q4;
    NBS releases for 2023-2026 (hard-coded below with URLs).

Run:  python build_impulse.py            (uses raw files)
      python build_impulse.py --refresh  (re-downloads TSF and FRED first)
"""
import json, sys, datetime as dt
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"

# ---------- 1. TSF ----------
def refresh():
    import akshare as ak, requests
    today = dt.date.today().isoformat()
    df = ak.macro_china_social_financing()
    df.to_csv(RAW / f"mofcom_tsf_{today}.csv", index=False)
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=CHNGDPNQDSMEI", timeout=60)
    (RAW / f"fred_CHNGDPNQDSMEI_{today}.csv").write_text(r.text)

def latest(pattern):
    files = sorted(RAW.glob(pattern))
    if not files:
        sys.exit(f"no raw file matching {pattern}; run with --refresh")
    return files[-1]

def load_tsf():
    f = latest("mofcom_tsf_*")
    if f.suffix == ".json":
        df = pd.DataFrame(json.loads(f.read_text()))
        df = df.rename(columns={"date": "month", "tiosfs": "total", "rmblaon": "rmb_loans",
                                "forcloan": "fx_loans", "entrustloan": "entrusted", "trustloan": "trust",
                                "ndbab": "bankers_accept", "bibae": "corp_bonds", "sfinfe": "equity"})
    else:  # akshare csv
        df = pd.read_csv(f)
        df.columns = ["month", "total", "rmb_loans", "fx_loans", "entrusted", "trust",
                      "bankers_accept", "corp_bonds", "equity"]
    df["month"] = pd.PeriodIndex(df["month"].astype(str), freq="M")
    df = df.set_index("month").sort_index().apply(pd.to_numeric, errors="coerce")
    df = extend_with_releases(df)
    df = prepend_history(df)
    private =["rmb_loans", "fx_loans", "entrusted", "trust", "bankers_accept", "corp_bonds", "equity"]
    df["ex_govt"] = df[private].sum(axis=1, min_count=len(private))
    df["govt_and_other"] = df["total"] - df["ex_govt"]   # government bonds + ABS + write-offs
    return df

def prepend_history(df):
    """Add pre-2015 months from PBoC tables saved as raw/pboc_tsf_<years>_monthly.csv.

    Same columns as the MOFCOM data (RMB 100m). Old TSF definition: no government
    bonds, so total ~= private credit; the ex-govt line is built from the same
    components either way. MOFCOM values win where months overlap.
    """
    for f in sorted(RAW.glob("pboc_tsf_*_monthly.csv")):
        h = pd.read_csv(f)
        h["month"] = pd.PeriodIndex(h["month"], freq="M")
        h = h.set_index("month")
        h = h[~h.index.isin(df.index)]
        df = pd.concat([h, df])
    df = df.sort_index()
    # make the gaps explicit so rolling sums never span a missing month
    full = pd.period_range(df.index.min(), df.index.max(), freq="M")
    return df.reindex(full)

def extend_with_releases(df):
    """Append months after the MOFCOM copy ends, from PBoC monthly releases.

    raw/pboc_releases_<year>_cumulative.csv holds the year-to-date figures quoted in the
    PBoC's monthly TSF release (republished by eastmoney / thepaper / nbd; URLs in
    README). Monthly flow = difference of cumulative figures. The releases round the
    big items to RMB 0.01tn (100 yi), so these months carry about +/-100 yi of error.
    """
    for f in sorted(RAW.glob("pboc_releases_*_cumulative.csv")):
        c = pd.read_csv(f)
        c["month"] = pd.PeriodIndex(c["month"], freq="M")
        c = c.set_index("month").drop(columns=["govt_bonds"], errors="ignore")
        year = c.index[0].year
        new = c.index[c.index > df.index.max()]
        if len(new) == 0:
            continue
        base = df[(df.index.year == year)][c.columns].sum()      # exact YTD from MOFCOM
        flows = c.loc[new].diff()
        flows.iloc[0] = c.loc[new[0]] - base
        df = pd.concat([df, flows])
    return df.sort_index()

# ---------- 2. GDP (RMB 100m, single quarter) ----------
# NBS figures used for 2023 onwards. Quarters NBS did not print are split from
# the annual total using the previous year's quarterly shares (marked 'est').
NBS = {
    "2023": 1294272,  # revised annual, https://www.stats.gov.cn/english/PressRelease/202412/t20241231_1958128.html
    "2024": 1348066,  # final annual,   https://www.stats.gov.cn/english/PressRelease/202512/t20251230_1962210.html
    "2024Q4": 373726, # https://www.stats.gov.cn/english/PressRelease/202502/t20250207_1958578.html
    "2025": 1401879,  # https://www.stats.gov.cn/english/PressRelease/202601/t20260121_1962363.html
    "2025Q4": 387911, # same release
    "2026Q1": 334193, # https://www.stats.gov.cn/english/PressRelease/202604/t20260420_1963362.html
    "2026Q2": 361511, # https://www.stats.gov.cn/english/PressRelease/202607/t20260717_1964160.html
    "2026Q3": 375367, # https://www.stats.gov.cn/english/PressRelease/202610/t20261021_1965671.html
}

def load_gdp():
    f = latest("fred_CHNGDPNQDSMEI_*")
    g = pd.read_csv(f)
    g.columns = ["date", "gdp"]
    g["q"] = pd.PeriodIndex(pd.to_datetime(g["date"]), freq="Q")
    q = (g.set_index("q")["gdp"] / 1e8)          # yuan -> RMB 100m
    q = q[q.index <= pd.Period("2022Q4")]
    def split(year, total, known_q4=None, ref_year=None):
        ref = pd.Series(q)[[pd.Period(f"{ref_year}Q{i}") for i in range(1, 5)]]
        if known_q4 is None:
            shares = ref / ref.sum()
            return {pd.Period(f"{year}Q{i}"): total * shares.iloc[i-1] for i in range(1, 5)}
        rest = total - known_q4
        s = ref.iloc[:3] / ref.iloc[:3].sum()
        out = {pd.Period(f"{year}Q{i}"): rest * s.iloc[i-1] for i in range(1, 4)}
        out[pd.Period(f"{year}Q4")] = known_q4
        return out
    q = q.to_dict()
    q.update(split(2023, NBS["2023"], ref_year=2022))
    q.update(split(2024, NBS["2024"], NBS["2024Q4"], ref_year=2023))
    q.update(split(2025, NBS["2025"], NBS["2025Q4"], ref_year=2024))
    for k in ("2026Q1", "2026Q2", "2026Q3"):
        q[pd.Period(k)] = NBS[k]
    # 2026Q4 not yet published: estimate = 2025Q4 x (2026Q3 / 2025Q3). Only affects Oct-Dec 2026.
    q[pd.Period("2026Q4")] = q[pd.Period("2025Q4")] * q[pd.Period("2026Q3")] / q[pd.Period("2025Q3")]
    q = pd.Series(q).sort_index()
    # monthly = quarter / 3
    m = {}
    for per, v in q.items():
        for mo in pd.period_range(per.start_time, per.end_time, freq="M"):
            m[mo] = v / 3
    return pd.Series(m).sort_index()

# ---------- 3. Impulse ----------
def impulse(flow, gdp_m):
    s12 = flow.rolling(12).sum()
    g12 = gdp_m.rolling(12).sum().reindex(s12.index)
    return (s12 - s12.shift(12)) / g12 * 100

def main():
    if "--refresh" in sys.argv:
        refresh()
    tsf = load_tsf()
    gdp_m = load_gdp()
    out = pd.DataFrame({
        "tsf_total_flow": tsf["total"],
        "tsf_ex_govt_flow": tsf["ex_govt"],
        "tsf_govt_and_other_flow": tsf["govt_and_other"],
        "tsf_total_12m": tsf["total"].rolling(12).sum(),
        "gdp_12m": gdp_m.rolling(12).sum().reindex(tsf.index),
        "impulse_headline_pct_gdp": impulse(tsf["total"], gdp_m),
        "impulse_ex_govt_pct_gdp": impulse(tsf["ex_govt"], gdp_m),
    })
    # Government bonds enter the MOFCOM total from 2019 (special bonds Sep 2018);
    # a headline value needs both 12m windows inside 2019+, so blank before Dec 2020.
    out.loc[out.index < pd.Period("2020-12"), "impulse_headline_pct_gdp"] = float("nan")
    out.index = out.index.astype(str)
    out.to_csv(HERE / "credit_impulse_v0.csv", float_format="%.3f")
    chart(out)
    print(out.dropna(subset=["impulse_ex_govt_pct_gdp"]).iloc[::6, -2:].round(2).to_string())
    print(out.tail(6).iloc[:, -2:].round(2).to_string())

def chart(out):
    d = out.copy(); d.index = pd.PeriodIndex(d.index, freq="M").to_timestamp()
    d = d.dropna(subset=["impulse_ex_govt_pct_gdp"])
    INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
    BLUE, ORANGE = "#257de0", "#f47230"
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ax.axhline(0, color=INK2, lw=1)
    ax.plot(d.index, d["impulse_ex_govt_pct_gdp"], color=ORANGE, lw=2, label="Ex-government bonds (private credit)")
    ax.plot(d.index, d["impulse_headline_pct_gdp"], color=BLUE, lw=2, label="Headline (total TSF)")
    for col, colr in (("impulse_headline_pct_gdp", BLUE), ("impulse_ex_govt_pct_gdp", ORANGE)):
        last = d[col].dropna()
        ax.annotate(f"{last.iloc[-1]:+.1f}", (last.index[-1], last.iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.set_title("China credit impulse: 12-month change in new credit, % of GDP", loc="left", fontsize=13, color=INK)
    ax.set_ylabel("% of 12-month nominal GDP", color=INK2)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.text(0.01, 0.01, "Source: PBoC TSF via MOFCOM data centre (2015-Apr 2026) and PBoC monthly releases (May-Oct 2026); GDP: FRED/OECD to 2022, NBS 2023-26.\n"
             "Headline starts Dec 2020 (government bonds fully in TSF from 2019).", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(HERE / "credit_impulse_v0.png")

if __name__ == "__main__":
    main()
