# China credit impulse vs global assets: findings v1 (4 Dec 2026)

**Headline finding:** the *level* of China's credit impulse used to lead copper, AUD and KOSPI by about 9 months, but that link broke in 2023. The *direction* of the impulse (rising or falling over 3 months) kept working in both periods. Across 2014-2025, all four assets did better in the 12 months after a rising impulse than after a falling one: 8 out of 8 asset-period pairs.

Built from: PBoC TSF (Jan 2012 to Oct 2026: 2012-14 from PBoC tables, 2015-Apr 2026 from MOFCOM, May-Oct 2026 from PBoC monthly releases; Sep-Dec 2012 from press reports of PBoC releases), NBS and FRED GDP, FRED and Yahoo prices. Code: `build_impulse.py`, `test_leads.py`, `test_v1.py`. Every number below is in `results_v1.csv` or `direction_signal_v1.csv`.

## 1. The level link broke in 2023
At a fixed 9-month lead (chosen from the literature, not fitted), the private-credit (ex-government-bond) impulse vs each asset's 12-month return:

| Asset | 2014-22 | 2023-26 |
|---|---|---|
| Copper | 0.83 | -0.37 |
| AUD/USD | 0.70 | -0.25 |
| KOSPI | 0.74 | -0.20 |
| Iron ore | 0.48 | 0.34 |

Chart: `rolling_corr_v1.png`. The rolling 36-month correlation for copper, AUD and KOSPI drops from about 0.8-0.9 to below zero during 2024-25. Iron ore, the most China-specific asset, is the only one where the link held (about 0.4-0.5).

## 2. Why it broke (evidence so far)
- **Other drivers took over.** Copper's correlation with US stocks fell from 0.81 (2017-22) to 0.37 (2023-26), and with the dollar from -0.82 to -0.43. In other words, copper became idiosyncratic: supply problems and grid/AI demand (hypothesis, not yet tested).
- **KOSPI is a chip index.** Its correlation with the Philadelphia Semiconductor Index stayed high (0.85, then 0.77). The 2025-26 KOSPI surge is the memory-chip cycle, not China.
- **The impulse adds little beyond global factors.** Regressing each asset on the lagged impulse plus the dollar and US stocks (or chips, for KOSPI), the impulse's HAC t-stat is 0.2-1.4 for commodities and AUD. It adds at most 4 percentage points of R-squared.

## 3. Direction beats level
Signal: is the ex-government impulse, as published (one-month lag), higher than 3 months earlier? Average next-12-month return (chart: `direction_v1.png`):

| Asset | 2014-22 rising | 2014-22 falling | 2023-25 rising | 2023-25 falling |
|---|---|---|---|---|
| Copper | +7% | -1% | +21% | +11% |
| Iron ore | +9% | -1% | -2% | -8% |
| AUD/USD | -1% | -5% | +3% | 0% |
| KOSPI | +8% | -3% | +42% | +19% |

The spread is positive in all 8 cases. Pooled over Dec 2013-Oct 2025 signals, the 3-month change has HAC t-stats of 2.0-2.3 for all four assets and hit rates of 55-61%. The level of the impulse does not reach t = 2.1 for any asset. Why it fits: in 2025 private credit was still contracting (level about -4% of GDP) but recovering fast (to about 0 by Dec 2025). The level said "bearish"; the direction said "improving". Copper and KOSPI rallied.

Caveat: each period holds only about 5 independent years of 12-month returns. The cleaner way to say it is "consistent in sign", not "statistically proven".

## 4. Current reading (data to Oct 2026, published mid-Nov)
- **Private (ex-government) impulse: -1.1% of GDP and falling.** It peaked near +0.4% in Feb 2026, and its 3-month change is now -0.8 pp (Jul to Oct). On the direction rule, that is a **falling** signal: the first clear one since 2024.
- **Headline impulse: -1.9% of GDP.** It fell from +3.5% (mid-2025) to a low of -2.7% in Aug 2026. It has ticked up for two months, as government bond issuance picked up in Sep.
- **Read for the next 12 months (my interpretation, not a forecast):** private credit, the part that matters most for metals, is rolling over again. Historically a falling impulse came with 12-month returns 3-23 pp lower than a rising one (all 8 asset-period cases). That argues against adding to metals or AUD on a China story. Iron ore is still the cleanest China-specific expression, because its link held after 2023. A dated call to log: **bearish tilt on iron ore while the private impulse keeps falling; revisit when Nov-Dec TSF is released (mid-Dec and mid-Jan).**
- **Data quality:** May-Oct come from the release figures, which are rounded to RMB 10bn on the large items, so each of those months carries about +/-RMB 10-50bn of rounding error. Oct 2026 total (RMB 1.15tn) matches the PBoC headline. GDP for Q4 2026 is estimated (2025Q4 grown at the Q3 nominal rate).

## 5. What to do next
1. Done for 2012-14 (adds the 2015-16 cycle). The PBoC has no monthly TSF table before 2012, so 2009 stays out of the test; describe it qualitatively.
2. Test copper against supply (LME stocks or mine disruptions) and iron ore against China steel output, to explain the break properly.
3. Turn the direction signal into a dated, live call in the trade journal, e.g. "iron ore: neutral, flips to bearish if Nov TSF shows the private impulse falling".
4. Write up as a 4-6 page note plus a GitHub repo.
