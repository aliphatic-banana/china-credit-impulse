# Data inventory: China credit regime project

Downloaded 7 Dec 2026 for the regime tracker (see the project outline doc). Raw files only: nothing is cleaned or merged yet.
Units: 亿元 (RMB 100m) unless stated. "VERIFY" in a file = figure not yet checked against the Ministry of Finance (MoF) release.

## Axis 1: what government borrowing pays for
| File | What | Coverage | Source | Status |
|---|---|---|---|---|
| local_bonds_annual.csv | Local bond issuance: new (general/special), refinancing, 2015-19 swap bonds, maturities repaid and how much by refinancing bonds | 2015-2025 yearly, 2026 Jan-Oct, Oct 2026 | MoF releases as republished by Xinhua/CNS/CSJ/Guangming/NDRC (URL per row) | Partial. 2015, 2016, 2018, 2024 need checking; some years lack maturities |

Swap refinancing estimate = refinancing issuance minus maturities repaid by refinancing bonds. Checks out: 2023 ≈ 1.39tn (the special refinancing round), 2025 ≈ 2.3tn, 2026 Jan-Oct ≈ 2.07tn (the 2tn/yr swap quota).

**Gap: monthly history.** The MoF publishes monthly releases, but mof.gov.cn blocks overseas visitors, and cninfo's bond-level API now needs a token. Options:
1. Export from CEIC or Wind (NUS library terminals): fastest.
2. Collect each monthly release from republished news (about 100 pages since 2018).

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
