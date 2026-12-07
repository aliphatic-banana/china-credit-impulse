# Data inventory: China credit regime project

Downloaded 7 Dec 2026 for the regime tracker (see the project outline doc). Raw files only: nothing is cleaned or merged yet.
Units: 亿元 (RMB 100m) unless stated. "VERIFY" in a file = figure not yet checked against the Ministry of Finance (MoF) release.

## Axis 1: what government borrowing pays for
| File | What | Coverage | Source | Status |
|---|---|---|---|---|
| local_bonds_monthly.csv | Monthly flows: total, new (general/special), refinancing (general/special), maturities repaid, of which by refinancing bonds, and swap_refinancing = refinancing minus maturities repaid by refinancing | Nov 2017 to Oct 2026 (108 months) | MoF Budget Dept monthly releases (yss.mof.gov.cn archive, 87 releases), MoF Debt Office and China News Service reposts for Oct 2025 onward, NDRC reposts for late 2022 to early 2023; URL per row | See gaps below |
| local_bonds_ytd.csv | Same fields, year-to-date as published | Same | Same | Same |
| local_bonds_annual.csv | Yearly totals, plus the 2015-19 swap bonds | 2015-2025, 2026 Jan-Oct | MoF releases; URL per row | 2015-16 totals and new bonds still to verify; 2018 swap vs refinancing split to verify |
| sources/local_bond_release_texts.json | Verbatim text of every release parsed, so any number can be re-checked offline | | | |

How the monthly table was built: each release gives the month and the year to date. Where a month was missing, it is the difference of two year-to-date figures (listed in `derived_fields`). "Maturities repaid by refinancing bonds" is only published year to date, so its monthly value is always a difference.

Checks: the months add up to the published December year-to-date totals for 2019-2025 (within 1-16 of 100 million yuan of rounding; 2019 new bonds are 16 off because the Dec 2019 release has decimals). The Oct 2025 and Mar 2026 figures were read by a web tool rather than downloaded, and they agree with the neighbouring year-to-date totals.

Reading notes:
- 2017-2019 "refinancing" = swap bonds plus refinancing bonds (the releases do not split them). In 2018 Jan-Apr it was all swap/refinancing.
- swap_refinancing goes negative in some months because refinancing bonds are often issued a month before the debt they repay. Use quarterly or rolling 12-month sums (as planned for Axis 1).
- The hidden-debt swap shows up clearly: Oct-Nov 2023 (special refinancing round, about 1.3tn) and Nov 2024 onward (2tn a year).

Gaps: Jan-Feb 2018 (only the two months together: 285, all swap), Oct and Nov 2022 (only the two together: total 9276), 2018 general/special split of new bonds for most months, refinancing general/special split for 2026 Jan-Feb and Apr-Jun, maturities for Apr-May 2026 (the reposts left them out).

The split of new special bonds into project bonds vs "special new special bonds" (land buybacks, arrears) is only in broker research (2026 Jan-Oct: about 2.7tn project vs 1.2tn special, per Yicai, citing 企业预警通).

## Axis 2: private demand (plus the existing private impulse in credit_impulse_v0.csv)
| File | What | Coverage | Source |
|---|---|---|---|
| nbs_property_sales_area.csv / _value.csv | New home sales, YTD | 2012-02 to 2026-10 | NBS via akshare |
| nbs_property_construction_area.csv | Floor area under construction and new starts, YTD | 2012-2026 | NBS |
| nbs_property_investment.csv | Property investment, YTD | 2012-2026 | NBS |
| nbs_real_estate_climate_index.csv | National real estate climate index | to 2026 | NBS via eastmoney |
| nbs_crude_steel.csv, nbs_rebar_output.csv, nbs_cement.csv | Output: month, YTD, y/y | 2012-2026 | NBS |
| nbs_fai_overview.csv | Fixed-asset investment growth, total and private | 2012-2026 | NBS |
| nbs_fai_by_industry_growth.csv | FAI growth by industry. Infrastructure = transport/storage/post + water/environment/public facilities + utilities | 2018-2026 | NBS |
| fai_monthly.csv | FAI level and growth | 2012-2026 | eastmoney |

NBS files are wide (rows = indicators, columns = months, newest first). Some January values are missing because NBS publishes Jan-Feb combined.

## Assets
| File | What | Coverage | Source |
|---|---|---|---|
| ironore_I0_daily.csv | DCE iron ore futures, main contract (CNY/t) | 2013-10 to 2026-12 | sina via akshare |
| rebar_RB0_daily.csv | SHFE rebar futures, main contract | 2010-2026 | sina |
| csi_infra_399995_daily.csv | CSI infrastructure engineering index | 2015-06 to 2026-12 | sina |
| construction_materials_index.csv | Construction materials index | 2011-2026 | eastmoney |
| csi300_daily.csv | CSI 300 | 2002-2026 | sina |
| csi_consumer_000932_daily.csv | CSI consumer staples | 2009-2026 | sina |
| cn_us_10y_daily.csv | China and US govt bond yields (2/5/10/30y) | 2010-2026 | eastmoney |
| cbond_interbank_govt_ytm / _wealth | ChinaBond interbank govt bond index: yield, total return | 2002-2026 | ChinaBond |
| cbond_enterprise_total_ytm / _wealth | ChinaBond enterprise bond index (historically mostly LGFV issuers): LGFV-spread proxy | 2006-2026 | ChinaBond |
| cbond_enterprise_AA_ytm / _wealth | Lower-rated enterprise bonds: weak-LGFV proxy | 2007-2026 | ChinaBond |
| cbond_guizhou_local_ytm / _wealth | Guizhou local govt bonds: weakest-province stress gauge | 2016-2026 | ChinaBond |
| ../fred_PIORECRUSDM.csv | Iron ore, IMF monthly (USD/t) | 1992-2026 | FRED, already in tracker |

ChinaBond has no dedicated LGFV (城投) index on its free site; the enterprise-bond indices are a proxy, and their duration differs from the govt index, so the spread is approximate.

## Not yet sourced
- Monthly local bond split before 2026 (see the gap above).
- Land-sale revenue (MoF monthly fiscal release; same access problem).
- SGX iron ore futures (DCE and IMF prices cover the same exposure).
