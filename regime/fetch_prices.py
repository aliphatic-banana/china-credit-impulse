"""Refresh the daily prices and monthly NBS output used by the regime page.

Each source is fetched separately. If one fails (site down, blocked, renamed
function), the last saved file is kept and the page is built from it, so a bad
day never breaks the site.
"""
import sys
import traceback
from pathlib import Path

import pandas as pd

RR = Path(__file__).resolve().parent.parent / "raw" / "regime"


def save(df, name, key):
    """Merge new rows into the saved file (new values win), keep history."""
    path = RR / name
    if path.exists():
        old = pd.read_csv(path, dtype={key: str})
        df = pd.concat([old, df]).drop_duplicates(subset=[key], keep="last")
    df = df.sort_values(key)
    df.to_csv(path, index=False)
    print(f"  {name}: {len(df)} rows, last {df[key].iloc[-1]}")


def futures(sym, name):
    import akshare as ak
    d = ak.futures_zh_daily_sina(symbol=sym)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    save(d[["date", "open", "high", "low", "close", "volume"]], name, "date")


def index(sym, name):
    import akshare as ak
    fn = getattr(ak, "index_zh_daily_sina", None) or ak.stock_zh_index_daily  # renamed in akshare 1.20.44
    d = fn(symbol=sym)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    save(d[["date", "open", "high", "low", "close", "volume"]], name, "date")


def yields():
    import akshare as ak
    start = (pd.Timestamp.today() - pd.Timedelta(days=120)).strftime("%Y%m%d")
    d = ak.bond_zh_us_yield_em(start_date=start)
    d["日期"] = pd.to_datetime(d["日期"]).dt.strftime("%Y-%m-%d")
    d = d.dropna(subset=["中国国债收益率10年"])
    save(d, "cn_us_10y_daily.csv", "日期")


def nbs(path, name):
    """NBS monthly output table (wide: one column per month). Merge by column."""
    import akshare as ak
    new = ak.macro_china_nbs_nation(kind="月度数据", path=path, period="LAST13")
    f = RR / name
    old = pd.read_csv(f, index_col=0) if f.exists() else None
    if old is not None:
        for c in new.columns:
            old[c] = new[c].reindex(old.index).combine_first(old.get(c, pd.Series(index=old.index, dtype=float)))
        cols = sorted(old.columns, key=lambda c: (int(c.split("年")[0]), int(c.split("年")[1].rstrip("月"))), reverse=True)
        old = old[cols]
    else:
        old = new
    old.to_csv(f)
    print(f"  {name}: latest {old.columns[0]}")


JOBS = [
    ("DCE iron ore", lambda: futures("I0", "ironore_I0_daily.csv")),
    ("SHFE rebar", lambda: futures("RB0", "rebar_RB0_daily.csv")),
    ("China 10y yield", yields),
    ("CSI 300", lambda: index("sh000300", "csi300_daily.csv")),
    ("CSI Consumer", lambda: index("sh000932", "csi_consumer_000932_daily.csv")),
    ("CSI Infrastructure", lambda: index("sz399995", "csi_infra_399995_daily.csv")),
    ("NBS cement", lambda: nbs("工业 > 工业主要产品产量 > 水泥", "nbs_cement.csv")),
    ("NBS crude steel", lambda: nbs("工业 > 工业主要产品产量 > 粗钢", "nbs_crude_steel.csv")),
]

if __name__ == "__main__":
    failed = []
    for label, job in JOBS:
        print(label)
        try:
            job()
        except Exception:
            failed.append(label)
            print("  FAILED, keeping last saved file")
            traceback.print_exc(limit=1, file=sys.stdout)
    print("done;", "failed: " + ", ".join(failed) if failed else "all sources updated")
