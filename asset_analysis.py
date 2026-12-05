"""Live asset analysis for the tracker: does the credit impulse still move each asset?

Called by tracker.py on every run, so these numbers update as new data arrives.
  1. Overlay: private impulse pushed forward 9 months vs each asset's 12-month return,
     both as z-scores on one axis (the impulse line runs 9 months past today: where it points).
  2. Link strength: correlation at the 9-month lead, 2014-22 vs since 2023, and the
     rolling 36-month correlation now.
  3. Direction signal by period: average next-12-month return after rising vs falling,
     and hit rates, 2014-22 vs since 2023.
  4. Live scorecard: each logged call is scored once 12 months have passed.
"""
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from test_leads import load, fred, kospi

LAG, WIN = 9, 36
BREAK = pd.Period("2023-01", "M")
NAMES = {"copper": "Copper", "iron_ore": "Iron ore", "audusd": "AUD/USD", "kospi": "KOSPI"}
COLORS = {"copper": "#257de0", "iron_ore": "#f47230", "audusd": "#00b894", "kospi": "#6a4ce2"}
INK, INK2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#f3f3f3"
RET, IMP = "#257de0", "#f47230"


def _style(ax):
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)


def _z(s, ref):
    return (s - ref.mean()) / ref.std()


def link_stats(imp, yoy):
    out, roll = {}, {}
    for k, name in NAMES.items():
        d = pd.concat([imp.shift(LAG).rename("imp"), yoy[name].rename("ret")], axis=1).dropna()
        r = d.imp.rolling(WIN).corr(d.ret).dropna()
        roll[k] = r
        pre, post = d[d.index < BREAK], d[d.index >= BREAK]
        now = float(r.iloc[-1])
        out[k] = dict(corr_pre=float(pre.imp.corr(pre.ret)), corr_post=float(post.imp.corr(post.ret)),
                      roll_now=now, roll_month=str(r.index[-1]),
                      status="Holding" if now >= 0.3 else "Weak" if now >= 0 else "Broken")
    return out, roll


def direction_stats(imp):
    known = imp.copy(); known.index = known.index + 1          # usable the month after
    chg = known.diff(3)
    px = {"copper": fred("PCOPPUSDM"), "iron_ore": fred("PIORECRUSDM"), "audusd": fred("DEXUSAL"), "kospi": kospi()}
    out = {}
    for k, p in px.items():
        f = 100 * np.log(p.shift(-12) / p)
        d = pd.concat([chg.rename("c"), f.rename("f")], axis=1).dropna()
        res = {}
        for lab, dd in (("pre", d[d.index < BREAK]), ("post", d[d.index >= BREAK])):
            up, dn = dd[dd.c > 0].f, dd[dd.c <= 0].f
            res[lab] = dict(rising=float(up.mean()), falling=float(dn.mean()), spread=float(up.mean() - dn.mean()),
                            hit=float(((dd.c > 0) == (dd.f > 0)).mean()), n=int(len(dd)),
                            start=str(dd.index[0]), end=str(dd.index[-1]))
        out[k] = res
    return out


def score_live(log, series, today):
    """Score each logged call 12 months after it was logged: right if the asset moved the signal's way."""
    today = pd.Timestamp(today)
    out = {k: dict(scored=0, right=0, pending=0, next_due=None) for k in NAMES}
    for _, r in log.iterrows():
        due = pd.Timestamp(r["logged_on"]) + pd.DateOffset(years=1)
        for k in NAMES:
            s = series[k]
            after = s[s.index >= due]
            if due > today or after.empty:
                out[k]["pending"] += 1
                if out[k]["next_due"] is None or due.strftime("%Y-%m-%d") < out[k]["next_due"]:
                    out[k]["next_due"] = due.strftime("%Y-%m-%d")
                continue
            ret = np.log(after.iloc[0] / float(r[k]))
            out[k]["scored"] += 1
            out[k]["right"] += int((ret > 0) == (r["signal"] == "RISING"))
    return out


def overlay_chart(imp, yoy, link, path):
    lead = imp.copy(); lead.index = lead.index + LAG            # impulse plotted where it points
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.6), dpi=160, sharex=True)
    for ax, (k, name) in zip(axes.flat, NAMES.items()):
        ret = yoy[name].dropna()
        ld = lead[lead.index >= ret.index[0]]
        common = pd.concat([ld, ret], axis=1).dropna()
        zr, zi = _z(ret, common.iloc[:, 1]), _z(ld, common.iloc[:, 0])
        ax.axvspan(BREAK.to_timestamp(), zi.index[-1].to_timestamp(), color=SHADE, lw=0)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.plot(zr.index.to_timestamp(), zr, color=RET, lw=1.8)
        past = zi[zi.index <= ret.index[-1]]
        ax.plot(past.index.to_timestamp(), past, color=IMP, lw=1.8)
        fut = zi[zi.index >= ret.index[-1]]
        ax.plot(fut.index.to_timestamp(), fut, color=IMP, lw=1.8, ls=(0, (3, 2)))
        L = link[k]
        ax.set_title(f"{name}:  corr {L['corr_pre']:+.2f} (2014-22) → {L['corr_post']:+.2f} (2023-)",
                     loc="left", fontsize=10, color=INK)
        _style(ax)
    for ax in axes[:, 0]:
        ax.set_ylabel("Std. devs from average", color=INK2, fontsize=8)
    h = [plt.Line2D([], [], color=RET, lw=1.8), plt.Line2D([], [], color=IMP, lw=1.8),
         plt.Line2D([], [], color=IMP, lw=1.8, ls=(0, (3, 2)))]
    fig.legend(h, ["Asset 12-month return", "Private credit impulse, 9 months earlier",
                   "Impulse already known, pointing ahead"], loc="upper left", ncol=3, frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.01, 0.995))
    fig.text(0.01, 0.01, "Both lines are z-scores (2014 onward) so they share one axis. Grey = since 2023, when the level link broke. "
             "Source: PBoC TSF, NBS, FRED (IMF prices, AUD), Yahoo (KOSPI).", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95)); fig.savefig(path); plt.close(fig)


def rolling_chart(roll, path):
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=160)
    last = max(r.index[-1] for r in roll.values()).to_timestamp()
    ax.axvspan(BREAK.to_timestamp(), last, color=SHADE, lw=0)
    ax.axhline(0, color=INK2, lw=1)
    ends = []
    for k, r in roll.items():
        x = r.index.to_timestamp()
        ax.plot(x, r, color=COLORS[k], lw=2, label=NAMES[k])
        ends.append([r.iloc[-1], x[-1], k])
    ends.sort(key=lambda e: e[0])                               # nudge end labels apart
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 0.12)
    for y, x, k in ends:
        ax.text(x + pd.Timedelta(days=25), y, f"{NAMES[k]} {roll[k].iloc[-1]:+.2f}",
                fontsize=8, color=INK, va="center")
    ax.set_xlim(right=last + pd.Timedelta(days=420))
    ax.set_ylim(-1, 1)
    _style(ax)
    ax.set_ylabel("Correlation", color=INK2, fontsize=9)
    ax.set_title("Rolling 36-month correlation: private impulse (9-month lead) vs 12-month return",
                 loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=8, loc="lower left", ncol=4)
    fig.text(0.01, 0.01, "Grey = since 2023. Source: PBoC TSF, NBS, FRED, Yahoo.", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(path); plt.close(fig)


def run(docs, log, series, today):
    ci, yoy = load()
    imp = ci["impulse_ex_govt_pct_gdp"].dropna()
    link, roll = link_stats(imp, yoy)
    direction = direction_stats(imp)
    live = score_live(log, series, today)
    overlay_chart(imp, yoy, link, Path(docs) / "assets_overlay.png")
    rolling_chart(roll, Path(docs) / "rolling_corr.png")
    return dict(link=link, direction=direction, live=live)
