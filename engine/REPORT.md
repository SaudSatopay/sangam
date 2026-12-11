# SANGAM engine - results report

> **All data is synthetic.** These numbers prove that the pipeline and the measurement run end to end on a
> realistic, noisy synthetic world. They are **not** evidence of real-world accuracy. Real accuracy comes from a
> 4-week backtest on CNL's own ERP / e-invoice data, using exactly this harness.

Run: `python engine/run.py` (seed 42, today = 2026-12-08), runtime 14 s, export 1,392 KB.

## Synthetic world

- 2,000 accounts (10% sub-distributors, 40% resellers, 30% system integrators, 20% enterprises), 40 reps + 4 sales heads, 5 divisions, 20 categories, 6 solution recipes, 36 months (Jan 2024 - Dec 2026).
- 71,011 CNL invoice lines; 47,738 competitor purchases kept only as hidden wallet; 24,037 business signals (2,629 are decoys with no project); 6,929 latent projects (32% with no signal).
- CNL revenue in the sample: ₹809 Cr (2025); estimated wallet share 62%.

## 1. Unify (one account per customer across divisions)

| Metric | Value |
|---|---|
| Raw division customer records | 8,113 |
| Records with no GSTIN | 1,233 |
| Unified accounts (truth: 2,000) | 2,033 |
| Linked by exact GSTIN | 6,207 records |
| Linked by PAN across state registrations | 512 records |
| Linked by fuzzy name + city (>= 0.92) | 1,190 records |
| Sent to review queue (0.78-0.92, or other city) | 21 records |
| Pairwise precision | 99.94% |
| Pairwise recall (review queue unresolved) | 99.07% |

Synthetic name variants (case, punctuation, Pvt Ltd / Private Limited, branch suffixes, M/s, one-edit typos) are
milder than real masters (abbreviations, transliteration, re-used trade names), so expect a larger review queue on CNL data.

## 2. Backtest (detector A next product, detector B solution gap)

- **train**: Snapshots M12-M21 (Dec 2024-Sep 2025); labels through M24 (Dec 2025)
- **tune**: Snapshots M24-M27; labels M25-M30 (Jan-Jun 2026): early stopping on M24-25, isotonic on M26-27
- **test**: Snapshots M31-M33 (Jul-Sep 2026); labels M32-M36 (Aug-Dec 2026, Dec only to the 8th)
- Test rows: 82,286 (account x category, not bought in prior 12 months); base rate 4.4%.

| Method | Precision@10 | Recall@20 | Solution hit | Calibration error | Captured value / run | AUC |
|---|---|---|---|---|---|---|
| SANGAM (LightGBM + isotonic) | 25.0% | 14.4% | 31.0% | 0.99 pts | ₹493.8 lakh | 0.771 |
| Popularity baseline | 14.2% | 9.1% | 25.4% | 0.59 pts | ₹367.9 lakh | 0.704 |
| Co-purchase rules | 12.9% | 7.6% | 21.2% | 2.06 pts | ₹453.2 lakh | 0.672 |

- **Lift (precision@10)**: 1.76x vs popularity, 1.94x vs co-purchase.
- **Lift (captured value)**: 1.34x vs popularity, 1.09x vs co-purchase.
- Solution hit base rate over all flagged test gaps (unranked): 11.8%.

Calibration (model, test window, 10 equal-count bins):

| Bin | Mean predicted | Observed | Rows |
|---|---|---|---|
| 1 | 0.69% | 0.64% | 8,229 |
| 2 | 1.08% | 0.86% | 8,229 |
| 3 | 1.52% | 1.36% | 8,229 |
| 4 | 1.90% | 1.62% | 8,229 |
| 5 | 2.67% | 2.18% | 8,229 |
| 6 | 4.13% | 3.04% | 8,229 |
| 7 | 5.16% | 4.55% | 8,228 |
| 8 | 5.35% | 4.84% | 8,228 |
| 9 | 10.36% | 8.31% | 8,228 |
| 10 | 20.70% | 16.27% | 8,228 |

Calibration context: isotonic was fitted on M26-M27 snapshots (base rate 5.1%); test base rate by snapshot M31 4.7%, M32 4.6%, M33 3.7%; mean prediction by snapshot M31 5.3%, M32 5.4%, M33 5.4%. Calibration error on the two snapshots with complete labels (M31-M32): 0.67 pts. The model over-predicts slightly in every bin; a monthly re-calibration on the latest window would remove most of it.

Notes:

- SYNTHETIC data: these numbers prove that the pipeline and the measurement run end to end, not real-world accuracy.
- Unit of prediction: account x category not bought from CNL in the previous 12 months; label = bought within the next 3 months.
- precision@10: mean over rep x snapshot top-10 lists (next-product rows routed to each rep); recall@20: share of all positives in the test window that appear in a rep's top-20 (micro).
- solution_hit: share of flagged gaps (40% <= core coverage < 100%) in each rep's top-10 gap list where >=1 missing core role was bought within 90 days; each method ranks the same gaps with its own per-category scores.
- Unranked base rate across all 16,680 flagged test gaps: 11.8%.
- calibration_error_pts: mean |predicted - observed| over 10 equal-count bins of predicted probability (percentage points). Baselines are empirical rates from the training window, so they are probabilities too.
- captured_value_lakh: CNL cross-sell purchase value (next 3 months) of the rows in all reps' top-10 lists, per monthly run (mean over 3 test snapshots).
- Total cross-sell value per test snapshot: ₹5,184 lakh; test base rate 4.4%.
- Baseline ties are broken by the account's 12-month CNL spend (bigger account first), which makes the baselines stronger.
- Month 36 (Dec 2026) holds data up to 8 Dec only, so labels for the M33 snapshot are slightly truncated.
- Solution P(win) = isotonic( 1 - prod(1 - p_c) over missing core roles ), fitted on 21,534 tune-window gaps; test calibration error of solution P(win): 3.1 pts.
- Leakage check: features of snapshots M21, M31 are identical when every later transaction, signal, install-base and contract record is deleted.

## 3. Hero opportunity (A-0001 Shree Infotech Pvt Ltd, Pune; owner Priya R.)

- **Complete the Smart lab (12 labs): add interactive panels, Wi-Fi APs and AMC** (OP-00001, type solution, recipe smart_lab, core coverage 40.0%)
- Value ₹32.88 lakh, margin ₹4.71 lakh, **P(win) 0.688**, fit 1.0, EV ₹3.236 lakh; rank 1 in Priya R.'s list.
- Per-role P (detector A, calibrated): ifp 0.249, wifi_ap 0.297, amc 0.249
- Owner Priya R.; co-owners Divya B., Ishita P.; credit split {'Priya R.': 60, 'Divya B.': 20, 'Ishita P.': 20}.
- BOM: Interactive flat panels x 12 @ ₹140,000; Wi-Fi access points x 24 @ ₹22,000; AMC / extended warranty x 240 @ ₹4,500
- Reasons (TreeSHAP groups -> templates):
  - Won a Zilla Parishad (Pune) tender for computer labs in 12 government schools (7 Dec 2026) (share 0.63)
  - Already buys from CNL in Enterprise IT (₹132.8 lakh), Networking (₹32.3 lakh), Software & Services (₹7.6 lakh) over the last 12 months (share 0.18)
  - Already buys 2 of 5 core Smart lab pieces from CNL: 240 laptops (Oct 2026), Cat6 structured cabling for 12 sites (Sep 2026) (share 0.12)

Priya R.'s top 10 today:

| # | Opportunity | Account | Type | P(win) | Margin ₹L | EV ₹L | Status |
|---|---|---|---|---|---|---|---|
| 1 | Complete the Smart lab (12 labs): add interactive panels, Wi-Fi APs and AMC | A-0001 | solution | 0.69 | 4.71 | 3.236 | new |
| 2 | Complete the Smart lab (16 labs): add interactive panels and cabling | A-1080 | solution | 0.26 | 3.98 | 1.023 | won |
| 3 | Complete the Campus Wi-Fi (4 campuses): add Wi-Fi APs and firewalls | A-1142 | solution | 0.34 | 2.53 | 0.858 | new |
| 4 | Complete the Smart lab (2 labs): add interactive panels, cabling and AMC | A-0148 | solution | 0.34 | 2.44 | 0.826 | quoted |
| 5 | Complete the Server room (3 rooms): add servers, storage arrays and racks | A-1501 | solution | 0.22 | 3.23 | 0.704 | quoted |
| 6 | Complete the Server room (2 rooms): add servers, storage arrays and switches | A-0894 | solution | 0.31 | 2.24 | 0.695 | new |
| 7 | Complete the Hybrid office (3 offices): add laptops, Microsoft 365 and firewalls | A-0124 | solution | 0.20 | 3.12 | 0.640 | accepted |
| 8 | Complete the Server room (9 rooms): add servers, storage arrays and racks | A-1142 | solution | 0.06 | 9.69 | 0.623 | quoted |
| 9 | Complete the Retail store (15 stores): add printers, IP cameras and UPS units | A-1794 | solution | 0.25 | 1.96 | 0.484 | new |
| 10 | Complete the Server room (1 room): add servers and storage arrays | A-1092 | solution | 0.46 | 1.03 | 0.470 | reassigned |

## 4. Sales head view (Arjun Mehta, West) - simulated workflow state

- Signals in last 30 days: 235; open opportunities: 84; pipeline ₹29.51 Cr; recurring attach 22.6%; escalated 6; won QTD ₹0.512 Cr.
- Statuses, ages and escalations are simulated (plausible, deterministic), not predicted.

- Quiet case: Mangal Polymers Ltd is served through partner Aarav Electronics Traders (A-1207). SANGAM routes the opportunity to the partner's owner Asha A. with the partner credited; no direct pitch to the end customer.
- Decoy case (A-1236): signal "Won a Municipal Corporation (Hyderabad) tender for CCTV surveillance at 4 sites" on 2026-12-04. SANGAM saw the signal but raised nothing for it: only 25% of the Surveillance site core pieces come from CNL, below the 40% solution-gap rule; P(win) for IP cameras is 14%, but on a typical order the expected value (P x margin) is only ₹1,388, below the ₹2,000 floor. Decoy: in the synthetic ground truth no project sits behind this signal.

## 5. Recipe miner (the recipe book from invoice history)

- Method: Project-like CNL invoice lines (new category in 6 months, or a 2.5x quantity spike) chained into episodes; seed triples with lift >= 2 grown by conditional co-purchase; near-duplicates removed.
- Input: 71,011 CNL invoice lines (account, month, category, qty only); 26,038 project-like; 5,881 episodes with 2+ categories.
- **Rediscovered 6 of 6 planted recipes without being given them**; core roles recovered: 24 of 28.

| Mined bundle (share of its episodes) | Episodes | Accounts | Closest planted recipe | Core found | Extra | Verdict |
|---|---|---|---|---|---|---|
| storage 88%, ups 84%, server 83%, rack 76% | 224 | 202 | Server room | 4/5 | 0 | rediscovered |
| nvr 93%, ip_camera 88%, vms 87%, monitoring 55% | 214 | 193 | Surveillance site | 3/4 | 0 | rediscovered |
| wifi_ap 92%, cabling 92%, ifp 90%, amc 90%, desktop 76%, monitoring 70% | 63 | 61 | Smart lab | 5/5 | 0 | rediscovered |
| wifi_ap 95%, cabling 92%, firewall 90%, rack 71%, monitoring 67% | 106 | 100 | Campus Wi-Fi | 3/4 | 0 | rediscovered |
| wifi_ap 93%, firewall 92%, m365 91%, laptop 88%, endpoint 88%, monitor 65% | 99 | 95 | Hybrid office | 5/5 | 0 | rediscovered |
| printer 100%, wifi_ap 100%, firewall 100% | 114 | 110 | Hybrid office | 2/5 | 0 | candidate for review |
| printer 91%, ip_camera 86%, ups 86%, nvr 75%, desktop 74% | 65 | 64 | Retail store | 4/5 | 0 | rediscovered |

- Scoring against the planted recipes uses generator ground truth after mining (the miner never sees it). On CNL data every mined bundle goes to the Solutions team before the engine uses it.

## 6. What-if (hero opportunity): the model re-run with evidence removed

| Removed | P(win) |
|---|---|
| (nothing: live score) | 68.8% |
| tender | 25.7% |
| division | 45.5% |
| tender, division | 17.5% |
| recipe | 68.8% |
| tender, recipe | 25.7% |
| division, recipe | 55.6% |
| tender, division, recipe | 18.5% |

- Re-scored through LightGBM + isotonic (+ solution isotonic) for 307 of 376 exported opportunities (all whose reasons come from the model). Event evidence is set to never-happened; spend, division and turnover are set to the median account.

## 7. Pilot sizing (300 vs 300, simulated on the synthetic variance)

- Design: winsorised at the 99th percentile; ANCOVA on pre-period cross-sell and total revenue; accounts paired on segment and pre-period revenue; one-sided, 5%; 2,000 simulated pilots per lift; pool 1,082 active accounts in South and West.

| True lift | Cross-sell revenue, ANCOVA (6 mo) | Revenue, unadjusted (6 mo) | Accounts buying a new category (6 mo) | New category (4 mo) |
|---|---|---|---|---|
| +0% | 4% | 4% | 5% | 5% |
| +5% | 7% | 7% | 20% | 15% |
| +10% | 11% | 11% | 51% | 34% |
| +15% | 15% | 15% | 81% | 58% |
| +20% | 20% | 20% | 96% | 81% |
| +25% | 27% | 26% | 100% | 94% |
| +30% | 34% | 33% | 100% | 99% |
| +40% | 48% | 48% | 100% | 100% |
| +50% | 62% | 60% | 100% | 100% |

- Minimum detectable lift at 80% power: new-category adoption +15% at 6 months (+20% by month 4); cross-sell revenue not reached by +50%.
- False-alarm rate at zero lift: 4.5% (target 5%). Base share of accounts buying a new category in 6 months: 64%.
- Consequence for the pilot: the go/stop rule uses new-category adoption (detectable); cross-sell revenue per account is too lumpy to judge at 300 vs 300, so it is reported with a confidence interval and rupees are attributed through an opportunity holdout (a share of raised opportunities is withheld, so shown vs withheld conversion is SANGAM's effect).

## 8. Partner view

- Partner shown: Aarav Electronics Traders (A-1207, Bengaluru); serves 1 end customer(s) with 4 qualifying opportunity(ies).
- Network (synthetic): 59 partners serve 60 enterprise accounts; 144 qualifying opportunities worth ₹955.7 lakh route to partners (of 5,529 worth ₹43,963.9 lakh in all).

## 9. Scale benchmark (real timings on synthetic worlds)

- Machine: AMD Ryzen 5 7600X 6-Core Processor, 31.1 GB RAM, LightGBM 4 threads; measured 2026-12-09.

| Accounts | Division records | Invoice lines | Unify | Features | Train + validate | Nightly score + route | Pipeline | Peak memory |
|---|---|---|---|---|---|---|---|---|
| 2,000 | 8,113 | 71,011 | 1.1s | 0.5s | 2.2s | 1.1s | 4.8s | 0.56 GB |
| 5,000 | 20,353 | 182,158 | 6.8s | 1.1s | 6.3s | 2.5s | 16.7s | 1.14 GB |
| 10,000 | 40,649 | 359,897 | 32.0s | 2.5s | 15.6s | 6.4s | 56.5s | 2.11 GB |
| 20,000 | 81,186 | 721,820 | 154.5s | 5.2s | 47.6s | 12.4s | 219.8s | 4.11 GB |
| 40,000 | 162,895 | 1,444,226 | 702.4s | 9.3s | 99.8s | 23.5s | 835.1s | 8.1 GB |

- Nightly scoring and routing, features and training grow roughly in step with accounts. Unify grows faster: records without a GSTIN are compared by name with every account in the same state that shares a word. It runs once from scratch; in production only new records are matched. Same 40 reps at every size.

## Timings

generate: 2.1s, unify: 3.2s, cube: 3.3s, detector A trained (best_iter=105): 5.5s, backtest + leakage check: 6.1s, live run: 7.2s, recipe miner (6/6 planted recipes rediscovered): 7.3s, pilot sizing: 9.4s, what-if re-scoring: 12.7s, export written (1,392 KB): 13.9s
