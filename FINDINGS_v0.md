# Does China's credit impulse lead global assets? First results (v0, 4 Dec 2026)

**Short answer:** yes, but more weakly than its reputation suggests, and much less since 2023. Over 2016-2026, the private-credit impulse leads copper, iron ore and AUD by about 6-9 months, with correlations around 0.45. Most of that link disappears once the US dollar is controlled for. From mid-2023 onward the impulse and asset prices split apart: copper and KOSPI rallied in 2025-26 while Chinese credit was still contracting.

Charts: `lead_lag_v0.png` (correlation by lead time), `overlay_v0.png` (impulse moved forward vs returns). Numbers: `lead_lag_results.csv`, `lead_lag_all.csv`.

## Results at the best tradeable lead (2+ months)

| Impulse | Asset | Best lead (months) | Correlation | Months | Corr. pre-2021 | Corr. 2021+ | HAC t-stat with USD control |
|---|---|---|---|---|---|---|---|
| Ex-govt (2016-26) | Copper | 9 | 0.46 | 104 | 0.58 | 0.45 | 0.8 |
| Ex-govt | Iron ore | 6 | 0.45 | 107 | -0.31 | 0.68 | 1.5 |
| Ex-govt | AUD/USD | 7 | 0.48 | 106 | 0.69 | 0.43 | 0.7 |
| Ex-govt | KOSPI | 7 | 0.31 | 106 | 0.69 | 0.27 | -0.9 |
| Headline (2020-26) | Copper | 8 | 0.60 | 57 | - | - | 2.5 |
| Headline | Iron ore | 5 | 0.72 | 60 | - | - | 3.4 |
| Headline | AUD/USD | 3 | 0.60 | 62 | - | - | 2.0 |
| Headline | KOSPI | 5 | 0.57 | 60 | - | - | 1.9 |

Correlation = corr(impulse k months earlier, asset 12-month log return). The regression is the asset's y/y return on the lagged impulse plus the y/y change in the broad dollar index, with Newey-West (12 lags) standard errors.

## What it means
1. **The lead is real but moderate.** Copper, iron ore and AUD all peak at 6-9 months, which is in line with the 6-12 months in the literature. KOSPI is the weakest, as predicted.
2. **The dollar explains much of it.** With USD as a control, the ex-govt impulse is no longer significant for any asset. China credit and the dollar both move with the global cycle (2020 being the clearest case), so the raw correlation overstates China's own effect.
3. **The link broke after mid-2023.** On the overlay chart the lines track closely from 2017 to 2022, then separate. Copper's 2025-26 rally (to about $14,500/t in Oct 2026) and KOSPI's chip-driven surge happened while private credit was still contracting. Possible reasons, to be tested: copper supply problems and grid/AI demand, and the composition shift in credit.
4. **The headline looks stronger, but the sample is very short.** Since 2020 the headline correlations are 0.57-0.72 with t-stats of 2-3.4. That's only about five years of overlapping data, essentially one cycle, so it's an interesting lead rather than proof.

## Caveats
- **Very few independent observations.** Y/y returns overlap, so about 100 months is really about 8-9 independent years. Treat correlations as descriptive.
- **The best lag was chosen from the data.** That flatters the result. A fixed lag picked in advance (say 9 months) would be fairer.
- **History is short.** The 2009 and 2015-16 episodes aren't in the sample yet; that needs PBoC tables from before 2015.
- **Gaps from the data build** are listed in README.md.

## Next steps
1. Extend history back to 2002-2014 and fill May-Oct 2026, using manual PBoC downloads.
2. Re-run with a fixed 9-month lag, and use rolling 36-month correlations to show the post-2023 break.
3. Add a forward-return test: does the impulse today predict the next 12 months' return?
4. Write up a current reading: the impulse turned down again in 2026, so what does it imply for H1 2027?
