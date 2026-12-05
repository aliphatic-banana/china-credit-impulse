"""Add one month's PBoC TSF release (year-to-date figures) to raw/pboc_releases_<year>_cumulative.csv.

The PBoC's monthly 金融统计数据报告 gives year-to-date (累计) TSF and its parts. Copy them
in 亿元 (1 万亿 = 10000 亿; 减少 = negative), e.g. for Jan-Oct 2026:

    python add_release.py 2026-10 --total 286100 --rmb-loans 109100 --fx-loans 2546 \
        --entrusted 2084 --trust -1798 --bankers-accept -939 --corp-bonds 31000 \
        --govt-bonds 114900 --equity 5705 --source https://...

Checks: the parts must roughly add up to the total (the remainder is ABS and write-offs,
normally under 10%), and year-to-date figures must be later than the last row.
Then run `python tracker.py` (or push: the GitHub Action runs it for you).
"""
import argparse, sys
from pathlib import Path
import pandas as pd

RAW = Path(__file__).resolve().parent / "raw"
COLS = ["total", "rmb_loans", "fx_loans", "entrusted", "trust", "bankers_accept", "corp_bonds", "govt_bonds", "equity"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("month", help="data month, YYYY-MM")
    for c in COLS:
        ap.add_argument("--" + c.replace("_", "-"), type=float, required=True)
    ap.add_argument("--source", default="")
    ap.add_argument("--force", action="store_true", help="overwrite an existing row for this month")
    a = ap.parse_args()
    m = pd.Period(a.month, freq="M")
    f = RAW / f"pboc_releases_{m.year}_cumulative.csv"
    df = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["month"] + COLS + ["source"])
    if "source" not in df.columns:
        df["source"] = ""
    row = {"month": str(m), **{c: getattr(a, c) for c in COLS}, "source": a.source}
    parts = sum(row[c] for c in COLS[1:])
    gap = (row["total"] - parts) / row["total"]
    if abs(gap) > 0.10:
        sys.exit(f"parts add to {parts:.0f} vs total {row['total']:.0f} ({gap:+.1%}); check the units (亿元) and signs")
    if str(m) in set(df["month"].astype(str)):
        if not a.force:
            sys.exit(f"{m} already in {f.name}; use --force to replace it")
        df = df[df["month"].astype(str) != str(m)]
    earlier = df[df["month"].astype(str) < str(m)]
    if len(earlier) and row["total"] < 0.5 * float(earlier.iloc[-1]["total"]):
        print("warning: YTD total is far below last month's; are these monthly rather than cumulative figures?")
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True).sort_values("month")
    for c in COLS:
        df[c] = df[c].astype(float).round(0).astype(int)
    df.to_csv(f, index=False)
    print(f"added {m} to {f.name} (parts cover {1 - gap:.1%} of total)")

if __name__ == "__main__":
    main()
