# China credit impulse vs global assets

Builds China's credit impulse from PBoC total social financing (TSF) data and tests how well it leads copper, iron ore, AUD/USD and the KOSPI.

![China credit impulse](credit_impulse_v0.png)

## Findings so far (Dec 2026)
- **The level of the impulse used to lead.** Over 2014-22, at a fixed 9-month lead, the private-credit (ex-government-bond) impulse correlated 0.7-0.8 with copper, AUD and KOSPI 12-month returns. **The link broke in 2023**: those correlations are now negative. Iron ore is the only asset where it held.
- **The direction of the impulse still works.** In both 2014-22 and 2023-25, all four assets returned more over the next 12 months after the impulse rose (3-month change > 0) than after it fell. That's 8 of 8 cases, with HAC t-stats of 2.0-2.3. The level alone isn't significant.
- **Current reading (Oct 2026 data):** the private impulse is -1.1% of GDP and falling; the headline impulse is -1.9%. China credit is not a tailwind for metals.

Full write-up of numbers and caveats: [FINDINGS_v1.md](FINDINGS_v1.md). First pass: [FINDINGS_v0.md](FINDINGS_v0.md).

## Method
```
impulse_t = (sum of TSF flow over last 12m - same sum 12m earlier) / nominal GDP over last 12m
```
- **Headline** = total TSF. Valid from Dec 2020: government bonds enter the series fully only from 2019.
- **Ex-government** = RMB loans + FX loans + entrusted + trust + undiscounted bankers' acceptances + corporate bonds + equity. This definition is consistent since 2012.
- **Publication lag:** month t is released mid t+1. Forward tests use the impulse only once it was public.
- Asset returns are 12-month log changes. Regressions use Newey-West (12-lag) standard errors because the returns overlap.

## Data
| Series | Source | Coverage |
|---|---|---|
| TSF monthly, by component | PBoC tables (2012-14), MOFCOM data centre copy of PBoC data (2015-Apr 2026), PBoC monthly releases as republished by eastmoney / thepaper / nbd (May-Oct 2026; Sep-Dec 2012) | Jan 2012 - Oct 2026 |
| Nominal GDP | FRED `CHNGDPNQDSMEI` (to 2022), NBS releases (2023-26) | quarterly |
| Copper, iron ore | FRED `PCOPPUSDM`, `PIORECRUSDM` (IMF) | monthly |
| AUD/USD, broad USD | FRED `DEXUSAL`, `DTWEXBGS` | daily -> monthly avg |
| KOSPI, S&P 500, SOX | Yahoo Finance `^KS11`, `^GSPC`, `^SOX` | monthly |

Raw downloads are saved, with dates, in `raw/`.

## Run
```
pip install -r requirements.txt
python build_impulse.py      # impulse + chart  -> credit_impulse_v0.csv/.png
python test_leads.py         # lead-lag scan    -> lead_lag_*.csv, lead_lag_v0.png, overlay_v0.png
python test_v1.py            # fixed lag, rolling, forward, direction -> results_v1.csv, *_v1.png
```

## Known limitations
- Only about 12 independent years of overlapping 12-month returns, so treat results as evidence, not proof.
- The PBoC has no monthly TSF table before 2012, so the 2009 stimulus is outside the test window.
- Some figures are estimates: Dec 2012 components (full year minus Jan-Nov), quarters NBS did not print (split from annual totals), and 2026Q4 GDP.
- Monthly figures for May-Oct 2026 come from rounded release figures (about +/- RMB 10-50bn per month).
