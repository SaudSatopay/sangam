# SANGAM engine

The data engine behind the SANGAM finale demo for Creative Newtech Ltd (CNL), PS1.
**All data is synthetic.** Company and person names are generated from word lists and are fictitious. GSTINs and PANs
are format-valid (the GSTIN check character is computed) but invented.

## Run

From the `cnl-ps1` folder:

```
python engine/run.py
```

Needs Python 3.10 with numpy, pandas, scikit-learn and lightgbm. No network access. The run is deterministic
(seed 42; LightGBM in deterministic mode with 4 threads), takes about 20 seconds (recipe miner, what-if and 2,000 simulated pilots included), and produces two files:

- `app/data/sangam-data.js`: `window.SANGAM = {...};` (UTF-8, about 1.35 MB). Two runs give byte-identical files.
- `engine/REPORT.md`: every headline number, regenerated on each run so the report always matches the data file.

## Files

| File | What it does |
|---|---|
| `generate.py` | Synthetic world: catalogue (5 divisions, 20 categories with margin, unit price and recurring flag), 6 solution recipes, 2,000 accounts with valid-format GSTIN/PAN (some with a second state registration; 15% of enterprises served through a partner), 40 reps + 4 sales heads, 36 months of transactions from a latent process, business signals, install base with warranty end dates, contracts, and messy per-division customer masters with ground truth. Run it alone for a quick size check. |
| `sangam.py` | The engine. **Unify**: exact GSTIN, then same PAN across states, then fuzzy name + city (difflib token-set similarity) with a review queue, scored pairwise against ground truth. **Cube and features**: a dense account x category x month view, with 45 features per (account, category not bought in 12 months). **Detector A**: LightGBM plus isotonic calibration, with TreeSHAP reasons. **Detector B**: solution gaps. **Detector C**: renewals and annuity. **Backtest**: against popularity and co-purchase baselines, plus a leakage check. **Live run**: EV ranking, overlap merging, routing, the 10-per-rep cap and a simulated workflow. |
| `run.py` | Orchestrates the steps above, builds the export (accounts, opportunities, head screen, demo cases) and writes `REPORT.md`. |
| `recipes.py` | **Recipe miner.** Finds project-like purchase bursts in invoice lines (a new category in the last 6 months, or a quantity spike over 2.5x the account's median, chained within 1 month and spanning at most 4), seeds bundles from category triples with lift of at least 2, grows them with soft membership, and deduplicates. Scored against the planted recipes only after mining. Result: 6 of 6 recipes, 24 of 28 core pieces, 1 new candidate. |
| `whatif.py` | **What-if reasons.** For each opportunity (except contract renewals), re-scores the model with each of its top three reasons switched off, in every combination (level features set to the median, event features zeroed). The app shows the result live in the Why now tab. Asserts the all-on score equals the live score. |
| `pilot.py` | **Pilot sizing.** 2,000 simulated 300-v-300 pilots on West and South accounts, pairs matched on segment and pre-period revenue, one-sided 5% test. Power for rupees per account (ANCOVA, winsorised) and for the share of accounts buying a new category, at 4 and 6 months. |
| `bench.py` | **Scale benchmark.** Runs the whole pipeline on synthetic worlds of 1x to 20x the demo size (`SANGAM_SCALE`), each in a fresh process, and writes wall-clock times and peak memory to `bench.json`. `run.py` picks the file up if it exists. Run: `python engine/bench.py 1 2.5 5 10 20`. |
| `REPORT.md` | Generated results report (do not edit by hand). |

## Design

SANGAM treats every customer as one account across divisions, because cross-sell signal only appears once the slices are joined.
**Unify** joins the per-division masters into one account using GSTIN, then PAN, then name and city. Anything ambiguous goes to a person rather than being merged.
**Detect** asks three questions of every account each night:
- What will this account plausibly buy next that it hasn't bought from CNL in a year (detector A)?
- Which solution has it half-bought from us (detector B)?
- What recurring revenue is due or missing (detector C)?

Every candidate gets a calibrated probability, a rupee margin and a fit score. It is ranked by expected value (EV), and it carries plain-English reasons built from the account's own facts.
**Route** sends each opportunity to one accountable owner, with co-owners and a 60/40 credit split for cross-division solutions. Overlapping pitches are merged. Partner-served accounts go only through the partner's owner, and a clock escalates silence.
The world is synthetic but generated from a latent process rather than from rules the model could memorise:
- Projects are preceded noisily by signals.
- Some signals are decoys.
- A third of projects arrive unannounced.
- Many components leak to competitors.

The backtest is a strict time split, with a test that features don't change when future data is deleted. The numbers therefore measure the pipeline honestly, but they are still synthetic numbers.

## Key formulas and rules

- **Detector A**: one row per (account, category) not bought from CNL in the previous 12 months. Label = bought within the next 3 months.
  - Train on snapshots M12-M21 (labels through M24 = Dec 2025).
  - Early-stop on M24-M25 and fit isotonic calibration on M26-M27 (all labels in M25-M30).
  - Test on M31-M33 (labels M32-M36). M36 = Dec 2026 holds data only up to today, 8 Dec.
- **Reasons**: LightGBM `pred_contrib=True` (TreeSHAP).
  - Contributions are summed per driver group (tender, quote, new site, support, turnover, recipe, install base, spend, division, history), and the top 3 positive groups are filled into deterministic templates with the account's actual numbers and dates.
  - Category, segment and region base rates are treated as part of the prior, like the SHAP bias term. They are shown only as a fallback when fewer than two account-specific drivers are positive.
  - `contribution` = that group's share of the account-specific positive push.
- **Detector B (solution gap)**: coverage = share of a recipe's core roles bought from CNL in the last 12 months (a role can have an alternative, e.g. desktops or laptops). A gap is flagged when 40% <= coverage < 100%.
  - `P(win) = g(1 - prod over missing core roles of (1 - p_role))`, where `p_role` is detector A's calibrated probability (max over a role's alternatives) and `g` is an isotonic map fitted on tune-window gaps (the independence assumption overstates the joint probability; `g` corrects it).
  - Value = sum over missing core roles of `qty x unit price`. Qty = role qty per unit x k.
  - k (number of labs, sites, etc.) is the smallest scale implied by the largest single-month order of each core role the account already buys, capped at 20.
  - AMC and monitoring qty = devices the account already owns in the recipe.
  - Optional roles are listed as `addons` (not in value).
- **Detector C**:
  - AMC, monitoring, licence or endpoint contracts ending in the next 90 days use the empirical renewal rate per category.
  - Devices out of warranty, or leaving warranty within about 90 days, with no AMC trigger an AMC attach.
  - Cameras with no monitoring trigger a monitoring SaaS opportunity.
  - Attach P(win) comes from detector A when it has a row, otherwise from the historical attach rate. Value is annual.
- **Next product**: value = median order quantity for the segment and category x sqrt(account size factor) x unit price.
- **EV** = P(win) x margin (₹ lakh) x fit. Fit starts at 1.0, then: x0.85 if partner-served, x0.9 if the account is in the unify review queue, x0.3 after a 'Not now' in the last 60 days.
  - Raise only if P(win) >= 5% and EV >= ₹2,000.
  - Per account, keep the best solution gap plus a second one only if it shares no missing category. Next-product and attach candidates for the gap's missing categories are merged into it, which is the overlap rule.
- **Routing**:
  - Solution: the account's primary owner (the division with the most 12-month spend). Co-owners are the owners of the missing roles' divisions. Credit 60/40.
  - Next product: the owner of that division for the account (territory rep).
  - Renewal: the Software & Services rep.
  - Partner-served: the partner's owner, partner credited, never direct.
  - Each rep gets the top 10 by EV.
- **SLA clock**: no action in 48 h sends a reminder; 5 days escalates to the regional sales head; 10 days reassigns to the other rep for the same division and region. Workflow states and histories are simulated (deterministic), not predicted.

## Export notes

- Money: `*_lakh` fields are in ₹ lakh and `*_cr` in ₹ crore. `unit_price` is ₹ per unit. Probabilities are 0-1 fractions.
- Status values: `new`, `accepted`, `quoted`, `won`, `lost`, `not_now`, `escalated`, `reassigned`. SLA states: `ok`, `reminder`, `escalated`, `reassigned`.
- Accounts: only those referenced by exported opportunities, plus the hero and the decoy account. Per account, to stay under 1.5 MB:
  - `timeline` keeps the 18 largest month x category entries of the last 12 months.
  - `signals` keeps the 8 most recent.
  - `recipes` keeps the 4 with the highest coverage.
- `demo.decoy_case` is picked using the generator's ground-truth decoy flag (for the demo only; the engine never sees it).
  `est_wallet_lakh` is a noisy stand-in for an e-invoice-turnover-based wallet estimate.
