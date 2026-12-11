# QA BANK · SANGAM finale (private, do not share or submit)

Rehearse aloud. Every answer: **LIVE** (2 to 5 sentences, first sentence answers), **SHOW** (one thing on screen), **IF PUSHED** (one line deeper). Under 30 seconds each. No AI assistant listens or answers during judging.

Owners: **Saud** business and vision, **Harsh** data and model, **Parva** product, pilot and rules. If a question lands on the wrong person, they say "Harsh built that, Harsh?" and hand over. Never two people answering at once.

## Honest limits: say these before the jury finds them

1. **The data is synthetic.** "Every model number you saw is on synthetic data we generated, 36 months, 2,000 accounts. It proves the pipeline and the measurement run end to end. It does not prove accuracy on CNL's customers. That is why our first ask is a four-week backtest on read-only CNL data."
2. **The recipes are mined, then approved.** "We hid six recipes in the synthetic world. The miner found all six from invoice lines alone, 24 of their 28 core pieces, plus one candidate bundle. That shows the method works; it doesn't show CNL's recipes look like ours. On CNL data the miner proposes and the Solutions team approves every recipe."
3. **True wallet share is an estimate.** "Nobody can see what a customer buys from competitors. We estimate the wallet from turnover band and segment, so the pilot's stop rule counts accounts buying a new category against a control group, which needs no estimate."
4. **Not yet wired into Business Central or the CRM.** "The prototype is standalone. Integration is read-only exports first; Business Central has standard APIs. Write-back comes only after shadow mode."
5. **A 300 v 300 pilot can't prove a rupee lift.** "We simulated the pilot 2,000 times before asking for it. Rupees per account swing so much that a real +20% shows up only one time in five. So the go or stop call counts accounts buying a new category: +15% is caught four times in five. Rupees are attributed through a holdout of raised opportunities."
6. **Adoption is the biggest risk, not the model.** "If reps ignore the list, nothing else matters. That is why it lives inside the CRM and a WhatsApp digest, caps at ten a day, and why the stop rule includes 'reps ignore the list'."

## Numbers at a glance (re-verify on the Engine tab at T-15)

Unify 8,113 records → 2,033 accounts (true 2,000), precision 99.94%, recall 99.07%, 21 to review · top-10 precision 25% vs 14% popularity vs 13% co-purchase (1.8×) · recall@20 14% vs 9% · solution hit 31% vs 25% · calibration ±1.0 pts (popularity ±0.6) · captured ₹4.94 Cr vs ₹4.53 Cr per monthly run (1.09×) · AUC 0.77 · hero ₹32.9 lakh, 69%, EV ₹3.2 lakh, rank 1 · test rows 82,286, base rate 4.4%. Recipe miner 6/6 recipes, 24/28 core pieces, 7 bundles (1 new candidate: printers, Wi-Fi APs, firewalls), 5,881 bursts from 71,011 lines · what-if on 307 of 376 opportunities; hero without the tender 69% → 26%, without recipe progress no change · pilot: new-category MDE +15% at month 6 (power 81%), +20% at month 4; rupees per account power 20% at +20%, 62% at +50%; false alarms 4.5%; pool 1,082 West and South accounts. scale (measured, synthetic): nightly scoring 1.1 s at 2,000 accounts → 24 s at 40,000; full rebuild 4.8 s → 14 min (unify 12 of it), peak 8.1 GB, same 40 reps. All Simulated. Business numbers Sourced. Pilot numbers Targets.

## Weak spots in our own numbers (know them cold)

**"Your model is worse calibrated than the popularity rule."**
LIVE: Yes: 1.0 points against 0.6. Ours over-predicts slightly in every bin, partly because December only has data to the 8th; on the two complete test months it is 0.7. Both are under one point, and we recalibrate monthly. What matters for ranking is that the order is right, and on that ours is 1.8 times better.

**"Captured value is barely better than co-purchase."**
LIVE: Right, 1.09 times on value, while precision is 1.8 times. Co-purchase rules catch the big repeat orders; our list finds more of the next purchases, including smaller ones. In the pilot we'd tune the fit term toward value if CNL prefers big tickets over hit rate.

**"25% precision means three out of four suggestions are wrong."**
LIVE: Three out of four don't turn into a purchase within 90 days; the base rate is about 4%, so a quarter is six times better than random and 1.8 times better than the best rule. A rep working ten a day gets two or three real conversations they would otherwise miss.

**"99.9% match precision is too good to be true."**
LIVE: On our synthetic data, yes: our name variants are milder than real customer masters. Real data will send more records to the review queue. That's why ambiguous matches go to a person instead of merging automatically.

**"Your full rebuild went from 5 seconds to 14 minutes. That's not linear."**
LIVE: Right, and only one step does that: matching records that have no GSTIN by name, against every account in the same state that shares a word. At 40,000 accounts it's 12 of the 14 minutes. It runs once; after that only new records are matched. Nightly scoring and routing stays linear: 24 seconds at 40,000 accounts.
SHOW: Engine tab, scale panel, click 40,000: the Unify bar. IF PUSHED: the known fix is tighter blocking, on rarer words plus city. We kept the demo's matcher fixed so every number you saw stays reproducible.

**"Your pilot targets changed."**
LIVE: Yes, because we sized the pilot. A 300 against 300 pilot can't prove a +20% rupee lift; it would see it one time in five. New-category adoption is what it can prove, so that's the stop rule, and rupees come from the holdout.

**"69% for the hero is very high."**
LIVE: It's high because the tender signal is strong: twelve labs, and they already bought the laptops and cabling. Across all flagged gaps the base rate is about 12%. The ranking uses the probability, so a weak gap never outranks a strong one.

## What the AI built (know every row)

| Part | What it is | Who decides |
|---|---|---|
| Unify | GSTIN exact → same PAN in another state → name and city similarity → human review queue | Code; a person resolves the review queue |
| Next product | LightGBM classifier per account and category; label = bought within 90 days; reasons from TreeSHAP | Model scores, rep decides |
| Solution gap | Recipe coverage from the last 12 months; flags 40 to 99% covered recipes; missing roles become one opportunity | Rules + model probabilities |
| Renewal | Warranty, AMC and licence end dates; hardware without AMC; cameras without monitoring | Rules |
| Ranking | Expected value = chance to win × margin × fit; ten per rep per day | Code |
| Routing | Owner by division and account, co-owners, partner-first, 90-day merge, 48 h / 5 day / 10 day clock | Written rules, auditable |
| Recipe miner | Purchase bursts in invoice lines → seed triples with lift ≥ 2 → bundles grown by soft membership → deduplicated | Miner proposes; the Solutions team approves |
| What-if | The model re-scored with each top reason switched off, every combination, precomputed for 307 of 376 opportunities | Nobody: it only explains |
| Pilot sizing | 2,000 simulated 300-v-300 pilots, matched pairs, one-sided 5% test, power for rupees and for new-category adoption | The team, before the pilot |
| Receipts | Every action logged with who, data used, rule and what left CNL; each entry carries a hash of the previous one | Audit |
| Scale benchmark | The whole pipeline timed on synthetic worlds of 2,000 to 40,000 accounts | Measured |
| Prototype | Static web app on the engine's output, runs offline | People act; nothing is sent automatically |

## New since the last rehearsal: what-if, receipts, WhatsApp, recipe miner, pilot power, partners

**"How do I know the reasons are real and not decoration?"** (Harsh)
LIVE: Switch one off. In Why now, each reason has a switch; the model scores the account again without it. Without the tender, Shree Infotech drops from 69% to 26%. It's the same model run on changed inputs, not a template.
SHOW: My day, hero, Why now tab, tender switch. IF PUSHED: switching off "recipe progress" alone changes nothing, because the calibrated score is flat there. We show that rather than hide it.

**"How did the engine find recipes nobody gave it?"** (Harsh)
LIVE: It looks for bursts: an account buying new categories, or a quantity spike, within a few months. Products that keep turning up in the same bursts, far more than chance, grow into a bundle. It found all six hidden recipes and one new candidate.
SHOW: Engine tab, recipe book (hover a bundle). IF PUSHED: seed triples need lift of at least 2; we only compared against the hidden recipes after mining, so the score isn't tuned to the answer.

**"What if the miner suggests nonsense?"** (Parva)
LIVE: It suggests, a person approves. The new candidate in the demo, printers with Wi-Fi and firewalls, goes to the Solutions team, not to reps. Nothing reaches a rep's list until a recipe is approved.

**"Can your pilot even detect a lift?"** (Parva)
LIVE: We checked before asking. 2,000 simulated pilots of 300 against 300: a +15% rise in accounts buying a new category is caught four times in five. Rupees are too lumpy at this size, so they aren't the stop rule; we attribute rupees with a holdout of raised opportunities instead.
SHOW: Engine tab, pilot panel, drag the slider to +20%. IF PUSHED: false alarms 4.5% when nothing changes, against the 5% we allow.

**"Does it scale to all of CNL?"** (Harsh)
LIVE: We measured it rather than claim it. Synthetic worlds up to 40,000 accounts through the whole engine on one desktop. Nightly scoring grows in step with accounts. The same 40 reps get a top ten at every size: more accounts, no new hires.
SHOW: Engine tab, scale panel. IF PUSHED: see "Your full rebuild went from 5 seconds to 14 minutes" in Weak spots.

**"What is a receipt? Is this a blockchain?"** (Parva)
LIVE: No blockchain. Every action writes a receipt: who, which data it used, which rule allowed it, and what left CNL, which is always nothing. Each receipt carries a hash of the one before, so a deleted or edited entry shows. In production it's an append-only audit table.
SHOW: press L. IF PUSHED: the DPDP and Competition Act cards sit on top of the receipts.

**"Is the WhatsApp digest real? What about DPDP?"** (Parva)
LIVE: It's a mock of a WhatsApp Business digest to the rep, CNL's own employee, not to customers. Taps write back to the CRM. Nothing is ever sent to a customer from it.
SHOW: press W, tap Accept. IF PUSHED: production uses approved message templates and the rep opts in.

**"Why would partners pay, and doesn't it leak CNL's data?"** (Saud)
LIVE: Partners see the half-bought recipes in their own customers, which is new revenue for them and new orders for CNL. They never see another partner's accounts, prices or margins. Recipes are shared; customers never are. The fee on the slider is an assumption, not a forecast.
SHOW: press 5, the partner portal. IF PUSHED: CNL works with 10,000+ partners (Annual Report 2025-26); even a small paid share is recurring revenue CNL doesn't have today.

## Business (CNL leadership, sales heads)

**How does this raise revenue per customer?**
LIVE: Three ways. More categories per account, because every division sees what the others sold. Whole solutions instead of single boxes, because half-bought recipes are flagged. And recurring lines, because every hardware sale is checked for AMC and monitoring. The pilot measures all three against a control group.
SHOW: slide 4, the recipe ring. IF PUSHED: every 1% more revenue from existing customers is about ₹27 Cr a year at FY26 scale.

**What do reps have to do differently?**
LIVE: Open one list of ten each morning, inside the CRM or on WhatsApp. Accept, quote, or tap Not now with a reason. That's it; the engine does the reading across divisions.
SHOW: the My day screen. IF PUSHED: Not-now reasons are the training data that makes next month better.

**Won't this create fights between divisions over credit?**
LIVE: Overlaps are merged before anyone sees them: same account and recipe within 90 days becomes one opportunity with co-owners and a written 60/40 credit split. The rule is decided by sales leadership once, not argued deal by deal.
SHOW: Region tab, "Overlaps merged". IF PUSHED: the split is a setting, not code.

**CNL sells through partners. Doesn't this compete with them?**
LIVE: Never. If a partner serves the account, the opportunity goes to the partner's CNL owner, and the partner closes it. The engine helps partners sell more CNL products, which is the long-term product: SANGAM for partners.
SHOW: the partner-served account in the demo. IF PUSHED: Competition Act: one partner's prices are never visible to another.

**What will it cost to build and run?**
LIVE: The pilot needs a small team for six months: two data engineers, one ML engineer, one product owner, working with CNL's IT. Scoring is a nightly batch, so infrastructure is a single cloud server, not a platform. Exact cost depends on CNL's IT setup, which is what the first four weeks scope.
IF PUSHED: Our estimate, not a quote. We'd rather show the backtest first and price after.

**How long until CNL sees revenue?**
LIVE: Week four, the backtest on CNL's data tells us if it works. Month two, shadow mode. Months three to six, reps work the list and we measure. The written gate at month six decides scale or stop.

**Why not buy Salesforce Einstein or Dynamics Copilot?**
LIVE: Those score leads inside one CRM. CNL's problem is across divisions and inside a distributor's data: GSTIN-level unification, solution recipes, partner-first routing and OEM deal registration. SANGAM can feed whichever CRM CNL runs; it is the logic, not another CRM.

**How does this help the ₹6,000 Cr target?**
LIVE: The target needs revenue to grow faster than headcount. SANGAM makes each rep's day go to the highest expected value across all divisions, so the same team covers more of each account.

## Technical (data, model)

**Why gradient boosting and not deep learning or collaborative filtering?**
LIVE: The data is tabular, a few thousand accounts per region, with strong business features like tenders and install base. Gradient boosting is the strongest family for that, trains in seconds, and gives exact per-prediction reasons through TreeSHAP. Collaborative filtering is our co-purchase baseline, and we beat it.
SHOW: Engine tab. IF PUSHED: explainability is a judging criterion; a black box a rep can't question won't get used.

**How do you measure accuracy?**
LIVE: A time split. Train on months 1 to 24, tune on 25 to 30, test on 31 to 36, which the model never saw. We measure precision of each rep's top ten, recall in the top twenty, how often solution gaps convert, and calibration, against two rules of thumb.
SHOW: slide 11. IF PUSHED: calibration matters because the chance to win multiplies the margin in the ranking.

**Isn't it circular to test on data you generated?**
LIVE: Yes, that's the limit, and we say it first. Synthetic data shows the machinery and the measurement work end to end. It can't show real accuracy. The four-week backtest on CNL's data is the real test, with the same code and the same metrics.

**How do you clean and unify messy records?**
LIVE: GSTIN first, exact match. Then PAN, which is inside the GSTIN, to join the same company's registrations in other states. Then name and city similarity for records without a GSTIN. Anything ambiguous goes to a person, never auto-merged.
SHOW: Account tab, "Merged from". IF PUSHED: we scored match precision and recall against the generator's ground truth.

**New accounts with no history (cold start)?**
LIVE: They get segment and region priors and the recipe rules from day one; the model weight grows as history arrives. Renewal and solution-gap detectors don't need long history.

**What about drift?**
LIVE: Monthly retraining on outcomes and Not-now reasons, and a calibration check every month. If calibration drifts beyond a set band, the model falls back to the last good version.

**How do you stop the list from spamming reps?**
LIVE: Ten a day per rep, ranked by expected value, and fit drops when a rep says Not now. The quiet case in the demo shows an account where it deliberately raises nothing.

## Regulatory and trust

**DPDP Act?**
LIVE: Buyer contacts are personal data. We use them only for the sales purpose, keep the minimum, store in India, and support deletion. Scoring runs on company-level data: GSTIN, invoices, install base.

**Competition law and partner data?**
LIVE: One partner's prices or margins are never shown to another, routing rules are the same for every partner, and they are written down for audit.

**Where does the tender signal come from?**
LIVE: Public tender award notices, matched to the account by name and GSTIN, plus CNL's own invoices and CRM. No purchased third-party data.

## Skeptic

**This is a dashboard. What's actually new?**
LIVE: Two things a dashboard can't do. It reads across five divisions as one account, and it knows recipes, so it sees a half-bought solution no single division can see. Then it gives every opportunity an owner and a clock.

**Why would a sales head trust a model?**
LIVE: Because every score shows its reasons, the model never sends or prices anything, and the pilot has a control group and a stop rule written in advance.

## Team and process

**Who built what?**
LIVE: Saud leads the team and owns the AI and product design. Harsh owns the data: the model, the detectors and the backtest. Parva owns the product: the prototype screens and the pilot design. (Confirm this split as a team before the day.) We used AI coding assistants to move faster; we can walk through any line.

**What did you change since Round 1?**
LIVE: Round 1 was the design. Now the engine runs: synthetic data, unification, three detectors, the backtest against baselines, and the prototype you saw is driven by that output.

## Rehearsal log

| Date | Who asked | Question | Miss | Fix |
|---|---|---|---|---|
| | | | | |
