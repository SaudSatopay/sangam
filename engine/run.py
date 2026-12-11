# -*- coding: utf-8 -*-
"""
SANGAM end-to-end run (ALL DATA SYNTHETIC):
  generate -> unify -> detector A train/calibrate -> backtest vs baselines
  -> live detection (A, B, C) -> EV ranking -> routing -> simulated workflow
  -> app/data/sangam-data.js  +  engine/REPORT.md

Run from the cnl-ps1 folder:   python engine/run.py
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate as G  # noqa: E402
import sangam as S    # noqa: E402
import recipes as RM  # noqa: E402
import whatif as WI   # noqa: E402
import pilot as PL    # noqa: E402

ROOT = os.path.dirname(HERE)
OUT_JS = os.path.join(ROOT, "app", "data", "sangam-data.js")
OUT_REPORT = os.path.join(HERE, "REPORT.md")
BENCH = os.path.join(HERE, "bench.json")


def r2(x, n=2):
    return None if x is None else round(float(x), n)


def join_and(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# --------------------------------------------------------------------------
def opp_title(x):
    c0 = G.CAT_IDS[x["cats"][0]]
    cat = G.CAT[c0]
    if x["type"] == "solution":
        rec = G.RECIPES[x["recipe"]]
        k = x["k"]
        shorts = [G.CAT[G.CAT_IDS[c]]["short"] for c in x["cats"]]
        unit = rec["unit"] if k == 1 else (rec["unit"] + ("es" if rec["unit"].endswith("s") else "s"))
        return f"Complete the {rec['name']} ({k} {unit}): add {join_and(shorts)}"
    if x["type"] == "next_product":
        return f"{cat['name']}: est. {x['qty']} {cat['unit'].split('/')[0]}"
    if x.get("sub") == "contract":
        return f"Renew {cat['short']}: {x['qty']} {cat['unit'].split('/')[0]} (ends {S.fmt_date(x['end_date'])})"
    if x.get("sub") == "amc_attach":
        return f"Attach AMC to {x['qty']} devices leaving or out of warranty"
    return f"Add monitoring SaaS to {x['qty']} cameras"


def opp_json(x, live, org, D, wi=None):
    acc = D["accounts"]
    a = x["a"]
    owner = org.rep_names[x["owner"]]
    co = [org.rep_names[c] for c in x["co"] if org.rep_names[c] != owner]
    if co:
        split = {owner: 60}
        for c in co:
            v = round(40 / len(co), 1)
            split[c] = int(v) if v == int(v) else v
    else:
        split = {owner: 100}
    pi = int(org.partner[a])
    partner = None
    if pi >= 0:
        partner = dict(id=acc.at[pi, "id"], name=acc.at[pi, "name"], credited=True)
    o = dict(id=x["id"], account_id=acc.at[a, "id"], type=x["type"], title=opp_title(x),
             recipe=G.RECIPE_IDS[x["recipe"]] if x["recipe"] is not None else None,
             categories=[G.CAT_IDS[c] for c in x["cats"]], p_win=r2(x["p"], 3), value_lakh=r2(x["value"]),
             margin_lakh=r2(x["margin"]), ev_lakh=r2(x["ev"], 3), fit=r2(x["fit"]),
             reasons=S.build_reasons(x, live), bom=x["bom"], owner=owner, co_owners=co, partner=partner,
             credit_split=split, created=str(x["created"].date()), status=x["status"], age_days=int(x["age"]),
             sla=x["sla"], history=x["history"])
    if x["type"] == "solution":
        o["addons"] = x["addons"]
        o["coverage"] = r2(x["coverage"])
        o["p_roles"] = dict(zip(o["categories"], x["p_roles"]))
    if x.get("reassigned_from"):
        o["reassigned_from"] = x["reassigned_from"]
    if wi is not None:
        w = wi(x, o["reasons"])
        if w:
            o["whatif"] = w
    return o


def opp_brief(x, D):
    """Compact opportunity for the partner view (any qualifying opportunity, listed or not)."""
    acc = D["accounts"]
    return dict(id=x["id"], account_id=acc.at[x["a"], "id"], type=x["type"], title=opp_title(x),
                recipe=G.RECIPE_IDS[x["recipe"]] if x["recipe"] is not None else None,
                p_win=r2(x["p"], 3), value_lakh=r2(x["value"]), margin_lakh=r2(x["margin"]), ev_lakh=r2(x["ev"], 3),
                bom=x["bom"], coverage=r2(x["coverage"]) if x["type"] == "solution" else None)


def partner_block(D, live, org, quiet_case):
    """What a partner would see in a partner edition: its own end customers' gaps (never another partner's),
    plus network totals for CNL. Uses every qualifying opportunity, not only the reps' top-10 lists."""
    acc = D["accounts"]
    ex = live["ex"]
    pf = [x for x in live["final"] if org.partner[x["a"]] >= 0]
    by_p = defaultdict(list)
    for x in pf:
        by_p[int(org.partner[x["a"]])].append(x)
    served_all = acc.index[acc["partner_idx"] >= 0]
    if quiet_case:
        p = int(acc.index[acc["id"] == quiet_case["partner_id"]][0])
    else:
        p = max(by_p, key=lambda k: sum(x["ev"] for x in by_p[k]))
    served = []
    for a in acc.index[acc["partner_idx"] == p]:
        a = int(a)
        recs = sorted(((float(ex["cov"][a, ri]), G.RECIPE_IDS[ri]) for ri in range(len(G.RECIPES)) if ex["cov"][a, ri] > 0),
                      reverse=True)[:3]
        served.append(dict(id=acc.at[a, "id"], name=acc.at[a, "name"], city=acc.at[a, "city"],
                           segment=G.SEG_LABEL[acc.at[a, "segment"]], spend_12m_lakh=r2(ex["acc12"][a] / 1e5),
                           recipes=[dict(recipe=r, coverage=r2(c)) for c, r in recs],
                           opportunities=[opp_brief(x, D) for x in sorted(by_p.get(p, []), key=lambda x: -x["ev"])
                                          if x["a"] == a]))
    own = [opp_brief(x, D) for x in sorted([x for x in live["final"] if x["a"] == p], key=lambda x: -x["ev"])[:4]]
    pdiv = live["pdiv"]
    return dict(partner=dict(id=acc.at[p, "id"], name=acc.at[p, "name"], city=acc.at[p, "city"],
                             segment=G.SEG_LABEL[acc.at[p, "segment"]], region=acc.at[p, "region"],
                             cnl_owner=org.rep_names[org.own[p, pdiv[p]]],
                             spend_12m_lakh=r2(ex["acc12"][p] / 1e5)),
                served=served, own=own,
                network=dict(partners=int(acc.loc[served_all, "partner_idx"].nunique()),
                             served_accounts=int(len(served_all)),
                             opportunities=len(pf), value_lakh=r2(sum(x["value"] for x in pf)),
                             margin_lakh=r2(sum(x["margin"] for x in pf)), ev_lakh=r2(sum(x["ev"] for x in pf), 2),
                             all_opportunities=len(live["final"]),
                             all_value_lakh=r2(sum(x["value"] for x in live["final"]))))


def account_json(a, D, cube, live, org):
    acc = D["accounts"].iloc[a]
    ex = live["ex"]
    spend = ex["acc12"][a] / 1e5
    divs = {d: r2(ex["d12"][a, i] / 1e5) for i, d in enumerate(G.DIV_IDS) if ex["d12"][a, i] > 0}
    wallet = max(float(acc["est_wallet_12m"]) / 1e5, spend)
    recipes = []
    for ri, roles in enumerate(S.ROLES):
        cov = float(ex["cov"][a, ri])
        if cov <= 0:
            continue
        owned = sorted({G.CAT_IDS[c] for ro in roles for c in ro["cats"] if ex["q12"][a, c] > 0})
        missing = [ro["cat"] for ro in roles if ro["core"] and ex["q12"][a, ro["cats"]].sum() == 0]
        recipes.append(dict(recipe=G.RECIPE_IDS[ri], owned=owned, missing=missing, coverage=r2(cov)))
    recipes = sorted(recipes, key=lambda x: -x["coverage"])[:4]
    tx = D["tx"]
    t = tx[(tx["account_idx"] == a) & (tx["month"] >= 25)]
    tl = t.groupby(["month", "category"], as_index=False).agg(qty=("qty", "sum"), value=("value", "sum"))
    tl = tl.sort_values("value", ascending=False).head(18).sort_values(["month", "value"], ascending=[True, False])
    timeline = [dict(month=G.month_str(int(r.month)), division=G.CAT[r.category]["division"], category=r.category,
                     qty=int(r.qty), value_lakh=r2(r.value / 1e5)) for r in tl.itertuples()]
    sg = D["signals"]
    s = sg[(sg["account_idx"] == a) & (sg["month"] >= 25)].sort_values(["month", "day"]).tail(8)
    signals = [dict(month=G.month_str(int(r.month)), type=r.type, text=r.text) for r in s.itertuples()]
    bought_divs = sorted({G.CAT_DIV[c] for c in range(G.NC) if cube.L[a, c, S.M - 1] > 0})
    pi = int(acc["partner_idx"])
    return dict(id=acc["id"], name=acc["name"], segment=G.SEG_LABEL[acc["segment"]], city=acc["city"],
                region=acc["region"], gstin=acc["gstin"], gstin_2=acc["gstin2"] if isinstance(acc["gstin2"], str) else None,
                primary_owner=org.rep_names[org.own[a, live["pdiv"][a]]],
                owners={G.DIV_IDS[d]: org.rep_names[org.own[a, d]] for d in bought_divs},
                partner_id=D["accounts"].at[pi, "id"] if pi >= 0 else None,
                partner_name=D["accounts"].at[pi, "name"] if pi >= 0 else None,
                spend_12m_lakh=r2(spend), division_spend_lakh=divs, est_wallet_lakh=r2(wallet),
                share_pct=r2(100 * spend / wallet if wallet > 0 else 0, 1), recipes=recipes, timeline=timeline,
                signals=signals)


def unify_examples(uni, D):
    R = uni["records"]
    acc = D["accounts"]
    out = []

    def ex_for(ai, label):
        g = R[R["true_account_idx"] == ai].sort_values("record_id")
        variants = []
        for r in g.itertuples():
            variants.append(dict(division=r.division, record_id=r.record_id, name=r.name,
                                 gstin=r.gstin if isinstance(r.gstin, str) else None, city=r.city,
                                 method=r.method, confidence=r2(r.confidence, 3)))
        methods = sorted({v["method"] for v in variants})
        same = g["root"].nunique() == 1
        return dict(account_id=acc.at[ai, "id"], golden_name=acc.at[ai, "name"], label=label, variants=variants,
                    method=" + ".join(methods), confidence=r2(min(v["confidence"] for v in variants), 3),
                    resolved_to_one_account=bool(same))

    out.append(ex_for(0, "GSTIN exact + fuzzy name/city for a record with no GSTIN"))
    pan_acc = R.loc[R["method"] == "pan", "true_account_idx"]
    cand = [a for a in pan_acc.unique() if R[R["true_account_idx"] == a]["root"].nunique() == 1]
    if cand:
        out.append(ex_for(int(sorted(cand)[0]), "Second GST registration in another state, linked by PAN"))
    rv = R.loc[R["method"] == "review", "true_account_idx"]
    if len(rv):
        out.append(ex_for(int(sorted(rv.unique())[0]), "Typo / missing GSTIN: sent to the review queue"))
    return out


def find_decoy(D, live, cube):
    """A recent decoy signal (no project behind it in the synthetic truth) for an account where SANGAM
    raised nothing, with the rule that stopped it, computed from the engine's own numbers."""
    sg = D["signals"]
    raised = defaultdict(set)                     # account -> categories covered by a raised opportunity
    for x in live["final"]:
        raised[x["a"]] |= set(x["cats"])
    s = sg[(sg["decoy"] == True) & sg["type"].isin(["tender", "new_site", "quote_request"])].copy()  # noqa: E712
    s["date"] = [S.mdate(int(m), int(d)) for m, d in zip(s["month"], s["day"])]
    s = s[(S.TODAY - s["date"]).dt.days <= 45]

    def scope(r):
        if isinstance(r["recipe"], str):
            return {c for c in range(G.NC) if S.CR_CORE[c, G.RECIPE_IDX[r["recipe"]]]}
        if isinstance(r["category"], str):
            return {G.CAT_IDX[r["category"]]}
        return set(range(G.NC))

    s = s[[not (scope(r) & raised.get(int(r["account_idx"]), set())) for _, r in s.iterrows()]]
    if s.empty:
        return None
    s["pri"] = s["type"].map({"tender": 0, "new_site": 1, "quote_request": 2})
    r = s.sort_values(["pri", "date", "account_idx"], ascending=[True, False, True]).iloc[0]
    a = int(r["account_idx"])
    ex, P = live["ex"], live["P"]
    cands = [x for x in live["cands"] if x["a"] == a]
    parts, rel_cats = [], list(range(G.NC))
    if isinstance(r["recipe"], str):
        ri = G.RECIPE_IDX[r["recipe"]]
        cov = float(ex["cov"][a, ri])
        rn = G.RECIPES[ri]["name"]
        rel_cats = [c for c in range(G.NC) if S.CR_CORE[c, ri]]
        if cov >= 1:
            parts.append(f"every core {rn} piece was already bought from CNL in the last 12 months (coverage 100%), "
                         f"so there is no gap to sell into")
        elif cov < 0.4:
            parts.append(f"only {cov:.0%} of the {rn} core pieces come from CNL, below the 40% solution-gap rule")
    elif isinstance(r["category"], str):
        c = G.CAT_IDX[r["category"]]
        rel_cats = [c]
        if ex["q12"][a, c] > 0:
            parts.append(f"{G.CAT[r['category']]['short']} was already bought from CNL in the last 12 months "
                         f"(replenishment, not cross-sell)")
    elig = [c for c in rel_cats if live["rowid"][a, c] >= 0]
    if elig:
        cb = max(elig, key=lambda c: P[a, c])
        pc = P[a, cb]
        cx = [x for x in cands if x["type"] == "next_product" and x["cats"][0] == cb]
        nm = G.CAT[G.CAT_IDS[cb]]["short"]
        if pc < S.P_MIN:
            parts.append(f"best P(win) on a related line ({nm}) is {pc:.1%}, under the {S.P_MIN:.0%} floor: "
                         f"no purchase, recipe or install-base evidence backs the signal")
        elif cx and cx[0]["ev"] < S.EV_MIN:
            parts.append(f"P(win) for {nm} is {pc:.0%}, but on a typical order the expected value (P x margin) is only "
                         f"₹{cx[0]['ev'] * 1e5:,.0f}, below the ₹{S.EV_MIN * 1e5:,.0f} floor")
        elif cx and cx[0]["fit"] < 1:
            parts.append(f"fit cut to {cx[0]['fit']:.2f} after a recent 'Not now' on {nm}")
    if not parts:
        parts.append("no line cleared the P(win) and EV floors")
    why = "SANGAM saw the signal but raised nothing for it: " + "; ".join(parts) + "."
    return dict(account_id=D["accounts"].at[a, "id"], account_idx=a, signal_type=r["type"], signal=r["text"],
                day=str(r["date"].date()), why=why,
                ground_truth="Decoy: in the synthetic ground truth no project sits behind this signal.")


# --------------------------------------------------------------------------
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    timings = {}

    def tick(name):
        timings[name] = round(time.time() - t0, 1)
        print(f"[{timings[name]:6.1f}s] {name}", flush=True)

    D = G.generate(G.SEED)
    tick("generate")
    uni = S.unify(D["masters"])
    tick("unify")
    cube = S.Cube(D)
    org = S.Org(D)
    tick("cube")
    det = S.DetectorA(cube).fit()
    tick(f"detector A trained (best_iter={det.best_iter})")
    bt = S.backtest(cube, det, org)
    bt["leakage"] = [S.leakage_check(D, cube, t) for t in (S.TRAIN_T[-1], S.TEST_T[0])]
    tick("backtest + leakage check")
    live = S.live_run(D, cube, det, org, bt, uni)
    live = S.simulate_workflow(live, org, D)
    tick("live run")
    rmine = RM.mine(D["tx"])
    recipes_block = RM.export(rmine, RM.score(rmine))
    tick(f"recipe miner ({recipes_block['found']}/{recipes_block['planted_total']} planted recipes rediscovered)")
    wi = WI.build(live, det, bt)
    pilot_block = PL.run(D, cube)
    tick("pilot sizing")

    acc = D["accounts"]
    reps = D["reps"]
    # ---------------- opportunities export ----------------
    listed = live["listed"]
    opps = [opp_json(x, live, org, D, wi) for x in sorted(listed, key=lambda x: (org.rep_names[x["owner"]], -x["ev"]))]
    tick("what-if re-scoring")
    opp_by_id = {o["id"]: o for o in opps}
    hero_x = [x for x in live["final"] if x["a"] == 0 and x["type"] == "solution"]
    hero_x = sorted(hero_x, key=lambda x: -x["ev"])
    hero_sl = [x for x in hero_x if G.RECIPE_IDS[x["recipe"]] == "smart_lab"]
    hero_opp = opp_by_id.get(hero_sl[0]["id"]) if hero_sl else None
    priya_idx = org.rep_names.index("Priya R.")
    priya_list = sorted([o for o in opps if o["owner"] == "Priya R."], key=lambda o: -o["ev_lakh"])
    hero_rank = next((i + 1 for i, o in enumerate(priya_list) if hero_opp and o["id"] == hero_opp["id"]), None)

    # ---------------- demo cases ----------------
    quiet = [o for o in opps if o["partner"]]
    quiet = sorted(quiet, key=lambda o: -o["ev_lakh"])[0] if quiet else None
    quiet_case = None
    if quiet:
        qa = acc.index[acc["id"] == quiet["account_id"]][0]
        quiet_case = dict(account_id=quiet["account_id"], opportunity_id=quiet["id"], partner_id=quiet["partner"]["id"],
                          partner_name=quiet["partner"]["name"], routed_to=quiet["owner"],
                          reason=(f"{acc.at[qa, 'name']} is served through partner {quiet['partner']['name']} "
                                  f"({quiet['partner']['id']}). SANGAM routes the opportunity to the partner's owner "
                                  f"{quiet['owner']} with the partner credited; no direct pitch to the end customer."))
    decoy = find_decoy(D, live, cube)

    # ---------------- accounts export ----------------
    ref = sorted({acc.index[acc["id"] == o["account_id"]][0] for o in opps} | {0}
                 | ({decoy["account_idx"]} if decoy else set()))
    accounts = [account_json(int(a), D, cube, live, org) for a in ref]

    # ---------------- head screen (West) ----------------
    west = [o for o in opps if org.rep_region[org.rep_names.index(o["owner"])] == "West"]
    open_st = {"new", "accepted", "quoted", "escalated", "reassigned"}
    sg = D["signals"]
    sg_dates = pd.to_datetime([G.date_str(int(m), int(d)) for m, d in zip(sg["month"], sg["day"])])
    west_acc = set(acc.index[acc["region"] == "West"])
    s30 = int(((S.TODAY - sg_dates).days < 30).__and__(sg["account_idx"].isin(west_acc).to_numpy()).sum())
    ibs = live["ex"]["ibs"]
    wa = np.array(sorted(west_acc))
    hw = ibs["hw"][wa]
    covered = np.minimum(hw, np.maximum(cube.amc_act[wa, S.M], cube.mon_act[wa, S.M]))
    attach_pct = 100 * covered.sum() / max(hw.sum(), 1)
    n_acc = sum(o["status"] in ("accepted", "quoted", "won", "lost") for o in west)
    funnel = [dict(stage="Signals (30 days)", n=s30), dict(stage="Opportunities raised", n=len(west)),
              dict(stage="Accepted", n=n_acc),
              dict(stage="Quoted", n=sum(o["status"] in ("quoted", "won", "lost") for o in west)),
              dict(stage="Won", n=sum(o["status"] == "won" for o in west))]
    rep_stats = []
    for i, r in reps.iterrows():
        if r.role != "rep" or r.region != "West":
            continue
        mine = [o for o in west if o["owner"] == r["name"]]
        acted = [o for o in mine if o["status"] != "new" or o["age_days"] >= 2]
        rep_stats.append(dict(rep=r["name"], division=r.division, open=sum(o["status"] in open_st for o in mine),
                              accepted_pct=r2(100 * sum(o["status"] in ("accepted", "quoted", "won", "lost") for o in mine)
                                              / max(len(acted), 1), 1),
                              won_lakh=r2(sum(o["value_lakh"] for o in mine if o["status"] == "won")),
                              overdue=sum(o["sla"]["state"] in ("reminder", "escalated", "reassigned") for o in mine)))
    merges = []
    for o in sorted(west, key=lambda o: -o["ev_lakh"]):
        x = next(x for x in listed if x["id"] == o["id"])
        if x["type"] == "solution" and x.get("merge_ids"):
            merges.append(dict(account_id=o["account_id"], recipe=o["recipe"], into=o["id"], merged_ids=x["merge_ids"],
                               co_owners=o["co_owners"]))
    head = dict(rep="Arjun Mehta", region="West",
                kpis=dict(signals_30d=s30, opportunities_open=sum(o["status"] in open_st for o in west),
                          pipeline_cr=r2(sum(o["value_lakh"] for o in west if o["status"] in open_st) / 100),
                          recurring_attach_pct=r2(attach_pct, 1),
                          escalated=sum(o["status"] == "escalated" for o in west),
                          won_cr_qtd=r2(sum(o["value_lakh"] for o in west if o["status"] == "won") / 100, 3)),
                funnel=funnel, rep_stats=rep_stats,
                escalations=[o["id"] for o in west if o["status"] == "escalated"], merges=merges[:15])

    # ---------------- unify / backtest blocks ----------------
    us = uni["stats"]
    unify_block = dict(raw_records=us["raw_records"], unified_accounts=us["unified_accounts"],
                       true_accounts=us["true_accounts"], by_gstin=us["by_gstin"], by_pan=us["by_pan"],
                       by_name=us["by_name"], review_queue=us["review_queue"],
                       missing_gstin_records=us["missing_gstin_records"],
                       precision=us["precision"], recall=us["recall"], metric="pairwise, % (record pairs)",
                       thresholds=dict(auto_merge=S.AUTO_T, review=S.REVIEW_T),
                       examples=unify_examples(uni, D), review_sample=uni["review"][:5])
    bm = bt["metrics"]
    info = bt["info"]

    def mblock(m):
        return dict(precision_at_10=r2(m["precision_at_10"], 3), recall_at_20=r2(m["recall_at_20"], 3),
                    solution_hit=r2(m["solution_hit"], 3), calibration_error_pts=r2(m["calibration_error_pts"], 2),
                    captured_value_lakh=r2(m["captured_value_lakh"], 1), auc=r2(m["auc"], 3))

    lift = dict(vs_popularity=r2(bm["model"]["precision_at_10"] / max(bm["popularity"]["precision_at_10"], 1e-9)),
                vs_co_purchase=r2(bm["model"]["precision_at_10"] / max(bm["co_purchase"]["precision_at_10"], 1e-9)),
                basis="precision_at_10",
                captured_value=dict(
                    vs_popularity=r2(bm["model"]["captured_value_lakh"] / max(bm["popularity"]["captured_value_lakh"], 1e-9)),
                    vs_co_purchase=r2(bm["model"]["captured_value_lakh"] / max(bm["co_purchase"]["captured_value_lakh"], 1e-9))))
    split = dict(train="Snapshots M12-M21 (Dec 2024-Sep 2025); labels through M24 (Dec 2025)",
                 tune="Snapshots M24-M27; labels M25-M30 (Jan-Jun 2026): early stopping on M24-25, isotonic on M26-27",
                 test="Snapshots M31-M33 (Jul-Sep 2026); labels M32-M36 (Aug-Dec 2026, Dec only to the 8th)")
    notes = [
        "SYNTHETIC data: these numbers prove that the pipeline and the measurement run end to end, not real-world accuracy.",
        "Unit of prediction: account x category not bought from CNL in the previous 12 months; label = bought within the next 3 months.",
        "precision@10: mean over rep x snapshot top-10 lists (next-product rows routed to each rep); recall@20: share of all positives in the test window that appear in a rep's top-20 (micro).",
        "solution_hit: share of flagged gaps (40% <= core coverage < 100%) in each rep's top-10 gap list where >=1 missing core role was bought within 90 days; each method ranks the same gaps with its own per-category scores.",
        f"Unranked base rate across all {info['n_test_gaps']:,} flagged test gaps: {info['solution_hit_all_flagged']:.1%}.",
        "calibration_error_pts: mean |predicted - observed| over 10 equal-count bins of predicted probability (percentage points). Baselines are empirical rates from the training window, so they are probabilities too.",
        "captured_value_lakh: CNL cross-sell purchase value (next 3 months) of the rows in all reps' top-10 lists, per monthly run (mean over 3 test snapshots).",
        f"Total cross-sell value per test snapshot: ₹{info['total_xsell_value_lakh_per_snapshot']:,.0f} lakh; test base rate {info['base_rate_test']:.1%}.",
        "Baseline ties are broken by the account's 12-month CNL spend (bigger account first), which makes the baselines stronger.",
        "Month 36 (Dec 2026) holds data up to 8 Dec only, so labels for the M33 snapshot are slightly truncated.",
        f"Solution P(win) = isotonic( 1 - prod(1 - p_c) over missing core roles ), fitted on {info['n_tune_gaps']:,} tune-window gaps; test calibration error of solution P(win): {info['gap_calibration_error_pts']:.1f} pts.",
        "Leakage check: features of snapshots " + ", ".join(f"M{x['snapshot']}" for x in bt["leakage"])
        + (" are identical when every later transaction, signal, install-base and contract record is deleted."
           if all(x["identical"] for x in bt["leakage"]) else " CHANGED when later data was deleted: investigate."),
    ]
    backtest_block = dict(split=split, metrics={k: mblock(bm[k]) for k in ("model", "popularity", "co_purchase")},
                          lift=lift, calibration_bins=[dict(p_pred=r2(b["p_pred"], 4), p_obs=r2(b["p_obs"], 4), n=b["n"])
                                                       for b in bm["model"]["bins"]],
                          n_test_rows=info["n_test_rows"], n_train_rows=info["n_train_rows"],
                          base_rate_test=r2(info["base_rate_test"], 4), solution_hit_all_flagged=r2(info["solution_hit_all_flagged"], 3),
                          leakage_check=bt["leakage"], notes=notes)

    hero_sig = D["signals"]
    hs = hero_sig[(hero_sig["account_idx"] == 0) & (hero_sig["type"] == "tender")].iloc[-1]
    demo = dict(signal_event=dict(account_id="A-0001", type="tender", text=hs["text"],
                                  source="GST e-invoice / public tender portal (synthetic)",
                                  day=G.date_str(int(hs["month"]), int(hs["day"]))),
                hero_opportunity=hero_opp, hero_rank_in_priya_list=hero_rank, quiet_case=quiet_case,
                decoy_case={k: v for k, v in decoy.items() if k != "account_idx"} if decoy else None)

    meta = dict(today=G.TODAY, seed=G.SEED, synthetic=True,
                disclaimer="ALL DATA IS SYNTHETIC. Company and person names are fictitious; GSTIN/PAN are format-valid but invented.",
                months=G.N_MONTHS, first_month=G.month_str(1), last_month=G.month_str(G.N_MONTHS),
                n_accounts=int(len(acc)), n_reps=int((reps["role"] == "rep").sum()), n_heads=int((reps["role"] == "head").sum()),
                units=dict(money="₹ lakh in *_lakh fields, ₹ crore in *_cr fields; unit_price in ₹ per unit",
                           probabilities="0-1 fractions (p_win, precision, recall, solution_hit, coverage)"),
                divisions=G.DIVISIONS,
                categories=[dict(id=c["id"], name=c["name"], division=c["division"], margin_pct=c["margin_pct"],
                                 recurring=c["recurring"], unit_price=c["unit_price"], unit=c["unit"]) for c in G.CATEGORIES],
                recipes=[dict(id=r["id"], name=r["name"], unit=r["unit"],
                              roles=[dict(category=ro["category"], core=ro["core"], **({"alt": ro["alt"]} if ro.get("alt") else {}))
                                     for ro in r["roles"]]) for r in G.RECIPES],
                segments=[G.SEG_LABEL[s] for s in G.SEGMENTS], regions=G.REGIONS,
                cnl_revenue_cr_2026=r2(D["tx"].loc[D["tx"]["month"] >= 25, "value"].sum() / 1e7, 0))
    scale_block = None
    if os.path.exists(BENCH):
        with open(BENCH, encoding="utf-8") as f:
            scale_block = json.load(f)
    data = dict(meta=meta, unify=unify_block, backtest=backtest_block, recipes_mined=recipes_block,
                pilot=pilot_block, partner=partner_block(D, live, org, quiet_case), scale=scale_block,
                reps=[dict(id=r.id, name=r["name"], division=r.division, region=r.region, city=r.city, role=r.role)
                      for _, r in reps.iterrows()],
                accounts=accounts, opportunities=opps, head=head, demo=demo)
    os.makedirs(os.path.dirname(OUT_JS), exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)
    with open(OUT_JS, "w", encoding="utf-8", newline="\n") as f:
        f.write("/* SANGAM demo data - ALL DATA IS SYNTHETIC (generated by engine/run.py, seed 42). */\n")
        f.write("window.SANGAM = " + payload + ";\n")
    size_kb = os.path.getsize(OUT_JS) / 1024
    tick(f"export written ({size_kb:,.0f} KB)")

    write_report(data, uni, bt, live, D, hero_opp, hero_rank, priya_list, size_kb, time.time() - t0, timings)
    total = time.time() - t0
    # ---------------- console summary ----------------
    print("\n=== SANGAM run summary (SYNTHETIC DATA) ===")
    print(f"runtime {total:.1f}s | export {size_kb:,.0f} KB | accounts exported {len(accounts)} | opportunities {len(opps)}")
    print(f"unify: {us['raw_records']} records -> {us['unified_accounts']} accounts (truth {us['true_accounts']}); "
          f"gstin {us['by_gstin']}, pan {us['by_pan']}, name {us['by_name']}, review {us['review_queue']}; "
          f"precision {us['precision']}% recall {us['recall']}%")
    for k in ("model", "popularity", "co_purchase"):
        m = bm[k]
        print(f"{k:12s} p@10 {m['precision_at_10']:.3f}  r@20 {m['recall_at_20']:.3f}  sol_hit {m['solution_hit']:.3f}  "
              f"cal_err {m['calibration_error_pts']:.2f}pts  captured ₹{m['captured_value_lakh']:,.1f} L  auc {m['auc']:.3f}")
    print(f"lift p@10 vs popularity {lift['vs_popularity']}x, vs co-purchase {lift['vs_co_purchase']}x")
    if hero_opp:
        print(f"hero: {hero_opp['title']} | value ₹{hero_opp['value_lakh']} L | margin ₹{hero_opp['margin_lakh']} L | "
              f"P(win) {hero_opp['p_win']} | EV ₹{hero_opp['ev_lakh']} L | rank in Priya's list {hero_rank}")
        for r in hero_opp["reasons"]:
            print("   -", r["text"], r["contribution"])
    print("Priya top 5:")
    for o in priya_list[:5]:
        print(f"   {o['id']} {o['account_id']} [{o['type']}] {o['title']} EV ₹{o['ev_lakh']} L ({o['status']})")


# --------------------------------------------------------------------------
def write_report(data, uni, bt, live, D, hero_opp, hero_rank, priya_list, size_kb, runtime, timings):
    us = data["unify"]
    b = data["backtest"]
    m = b["metrics"]
    k = data["head"]["kpis"]
    pct = lambda x: f"{100 * x:.1f}%"  # noqa: E731
    lines = []
    L = lines.append
    L("# SANGAM engine - results report")
    L("")
    L("> **All data is synthetic.** These numbers prove that the pipeline and the measurement run end to end on a")
    L("> realistic, noisy synthetic world. They are **not** evidence of real-world accuracy. Real accuracy comes from a")
    L("> 4-week backtest on CNL's own ERP / e-invoice data, using exactly this harness.")
    L("")
    L(f"Run: `python engine/run.py` (seed {data['meta']['seed']}, today = {data['meta']['today']}), runtime {runtime:.0f} s, "
      f"export {size_kb:,.0f} KB.")
    L("")
    L("## Synthetic world")
    L("")
    tx = D["tx"]
    L(f"- {data['meta']['n_accounts']:,} accounts (10% sub-distributors, 40% resellers, 30% system integrators, 20% enterprises), "
      f"{data['meta']['n_reps']} reps + {data['meta']['n_heads']} sales heads, 5 divisions, {len(data['meta']['categories'])} categories, "
      f"6 solution recipes, 36 months (Jan 2024 - Dec 2026).")
    L(f"- {len(tx):,} CNL invoice lines; {len(D['leaks']):,} competitor purchases kept only as hidden wallet; "
      f"{len(D['signals']):,} business signals ({int(D['signals']['decoy'].sum()):,} are decoys with no project); "
      f"{len(D['projects']):,} latent projects ({100 * (1 - D['projects']['signalled'].mean()):.0f}% with no signal).")
    L(f"- CNL revenue in the sample: ₹{tx.loc[tx.month.between(13, 24), 'value'].sum() / 1e7:,.0f} Cr (2025); "
      f"estimated wallet share {100 * tx.loc[tx.month >= 25, 'value'].sum() / D['accounts']['true_wallet_12m'].sum():.0f}%.")
    L("")
    L("## 1. Unify (one account per customer across divisions)")
    L("")
    L("| Metric | Value |")
    L("|---|---|")
    L(f"| Raw division customer records | {us['raw_records']:,} |")
    L(f"| Records with no GSTIN | {us['missing_gstin_records']:,} |")
    L(f"| Unified accounts (truth: {us['true_accounts']:,}) | {us['unified_accounts']:,} |")
    L(f"| Linked by exact GSTIN | {us['by_gstin']:,} records |")
    L(f"| Linked by PAN across state registrations | {us['by_pan']:,} records |")
    L(f"| Linked by fuzzy name + city (>= {S.AUTO_T}) | {us['by_name']:,} records |")
    L(f"| Sent to review queue ({S.REVIEW_T}-{S.AUTO_T}, or other city) | {us['review_queue']:,} records |")
    L(f"| Pairwise precision | {us['precision']:.2f}% |")
    L(f"| Pairwise recall (review queue unresolved) | {us['recall']:.2f}% |")
    L("")
    L("Synthetic name variants (case, punctuation, Pvt Ltd / Private Limited, branch suffixes, M/s, one-edit typos) are")
    L("milder than real masters (abbreviations, transliteration, re-used trade names), so expect a larger review queue on CNL data.")
    L("")
    L("## 2. Backtest (detector A next product, detector B solution gap)")
    L("")
    for kk, v in b["split"].items():
        L(f"- **{kk}**: {v}")
    L(f"- Test rows: {b['n_test_rows']:,} (account x category, not bought in prior 12 months); base rate {pct(b['base_rate_test'])}.")
    L("")
    L("| Method | Precision@10 | Recall@20 | Solution hit | Calibration error | Captured value / run | AUC |")
    L("|---|---|---|---|---|---|---|")
    names = {"model": "SANGAM (LightGBM + isotonic)", "popularity": "Popularity baseline", "co_purchase": "Co-purchase rules"}
    for kk in ("model", "popularity", "co_purchase"):
        x = m[kk]
        L(f"| {names[kk]} | {pct(x['precision_at_10'])} | {pct(x['recall_at_20'])} | {pct(x['solution_hit'])} | "
          f"{x['calibration_error_pts']:.2f} pts | ₹{x['captured_value_lakh']:,.1f} lakh | {x['auc']:.3f} |")
    L("")
    lf = b["lift"]
    L(f"- **Lift (precision@10)**: {lf['vs_popularity']}x vs popularity, {lf['vs_co_purchase']}x vs co-purchase.")
    L(f"- **Lift (captured value)**: {lf['captured_value']['vs_popularity']}x vs popularity, "
      f"{lf['captured_value']['vs_co_purchase']}x vs co-purchase.")
    L(f"- Solution hit base rate over all flagged test gaps (unranked): {pct(b['solution_hit_all_flagged'])}.")
    L("")
    L("Calibration (model, test window, 10 equal-count bins):")
    L("")
    L("| Bin | Mean predicted | Observed | Rows |")
    L("|---|---|---|---|")
    for i, cb in enumerate(b["calibration_bins"]):
        L(f"| {i + 1} | {100 * cb['p_pred']:.2f}% | {100 * cb['p_obs']:.2f}% | {cb['n']:,} |")
    L("")
    bi = bt["info"]
    L(f"Calibration context: isotonic was fitted on M26-M27 snapshots (base rate {pct(bi['base_rate_calibration_window'])}); "
      f"test base rate by snapshot " + ", ".join(f"M{t_} {pct(v)}" for t_, v in bi["base_rate_by_test_snapshot"].items())
      + "; mean prediction by snapshot " + ", ".join(f"M{t_} {pct(v)}" for t_, v in bi["mean_pred_by_test_snapshot"].items())
      + f". Calibration error on the two snapshots with complete labels (M31-M32): {bi['calibration_error_complete_labels_pts']:.2f} pts. "
      "The model over-predicts slightly in every bin; a monthly re-calibration on the latest window would remove most of it.")
    L("")
    L("Notes:")
    L("")
    for n in b["notes"]:
        L(f"- {n}")
    L("")
    L("## 3. Hero opportunity (A-0001 Shree Infotech Pvt Ltd, Pune; owner Priya R.)")
    L("")
    if hero_opp:
        L(f"- **{hero_opp['title']}** ({hero_opp['id']}, type {hero_opp['type']}, recipe {hero_opp['recipe']}, "
          f"core coverage {pct(hero_opp['coverage'])})")
        L(f"- Value ₹{hero_opp['value_lakh']:,.2f} lakh, margin ₹{hero_opp['margin_lakh']:,.2f} lakh, "
          f"**P(win) {hero_opp['p_win']:.3f}**, fit {hero_opp['fit']}, EV ₹{hero_opp['ev_lakh']:,.3f} lakh; "
          f"rank {hero_rank} in Priya R.'s list.")
        L(f"- Per-role P (detector A, calibrated): " + ", ".join(f"{c} {p:.3f}" for c, p in hero_opp["p_roles"].items()))
        L(f"- Owner {hero_opp['owner']}; co-owners {', '.join(hero_opp['co_owners']) or '-'}; credit split {hero_opp['credit_split']}.")
        L("- BOM: " + "; ".join(f"{x['item']} x {x['qty']} @ ₹{x['unit_price']:,}" for x in hero_opp["bom"]))
        L("- Reasons (TreeSHAP groups -> templates):")
        for r in hero_opp["reasons"]:
            L(f"  - {r['text']} (share {r['contribution']:.2f})")
    else:
        L("- The engine did not surface a Smart lab gap for A-0001 in this run.")
    L("")
    L("Priya R.'s top 10 today:")
    L("")
    L("| # | Opportunity | Account | Type | P(win) | Margin ₹L | EV ₹L | Status |")
    L("|---|---|---|---|---|---|---|---|")
    for i, o in enumerate(priya_list[:10]):
        L(f"| {i + 1} | {o['title']} | {o['account_id']} | {o['type']} | {o['p_win']:.2f} | {o['margin_lakh']:.2f} | "
          f"{o['ev_lakh']:.3f} | {o['status']} |")
    L("")
    L("## 4. Sales head view (Arjun Mehta, West) - simulated workflow state")
    L("")
    L(f"- Signals in last 30 days: {k['signals_30d']:,}; open opportunities: {k['opportunities_open']}; "
      f"pipeline ₹{k['pipeline_cr']:,.2f} Cr; recurring attach {k['recurring_attach_pct']}%; escalated {k['escalated']}; "
      f"won QTD ₹{k['won_cr_qtd']:,.3f} Cr.")
    L("- Statuses, ages and escalations are simulated (plausible, deterministic), not predicted.")
    L("")
    dm = data["demo"]
    if dm["quiet_case"]:
        L(f"- Quiet case: {dm['quiet_case']['reason']}")
    if dm["decoy_case"]:
        L(f"- Decoy case ({dm['decoy_case']['account_id']}): signal \"{dm['decoy_case']['signal']}\" on {dm['decoy_case']['day']}. "
          f"{dm['decoy_case']['why']} {dm['decoy_case']['ground_truth']}")
    L("")
    rm = data["recipes_mined"]
    L("## 5. Recipe miner (the recipe book from invoice history)")
    L("")
    L(f"- Method: {rm['method']}")
    L(f"- Input: {rm['n_lines']:,} CNL invoice lines (account, month, category, qty only); {rm['n_project_lines']:,} project-like; "
      f"{rm['n_episodes']:,} episodes with 2+ categories.")
    L(f"- **Rediscovered {rm['found']} of {rm['planted_total']} planted recipes without being given them**; core roles recovered: "
      f"{sum(x['core_found'] for x in rm['planted'])} of {sum(x['core_total'] for x in rm['planted'])}.")
    L("")
    L("| Mined bundle (share of its episodes) | Episodes | Accounts | Closest planted recipe | Core found | Extra | Verdict |")
    L("|---|---|---|---|---|---|---|")
    for b in rm["bundles"]:
        mm = b["match"]
        cats = ", ".join(f"{c['category']} {100 * c['share']:.0f}%" for c in b["categories"])
        L(f"| {cats} | {b['episodes']} | {b['accounts']} | {mm['name']} | {mm['core_found']}/{mm['core_total']} | {mm['extra']} | "
          f"{'rediscovered' if mm['rediscovered'] else 'candidate for review'} |")
    L("")
    L("- Scoring against the planted recipes uses generator ground truth after mining (the miner never sees it). "
      "On CNL data every mined bundle goes to the Solutions team before the engine uses it.")
    L("")
    ho = data["demo"]["hero_opportunity"]
    if ho and ho.get("whatif"):
        w = ho["whatif"]
        L("## 6. What-if (hero opportunity): the model re-run with evidence removed")
        L("")
        L("| Removed | P(win) |")
        L("|---|---|")
        for mask, pv in enumerate(w["p"]):
            rm_ = [w["drivers"][i] for i in range(len(w["drivers"])) if mask >> i & 1]
            L(f"| {', '.join(rm_) if rm_ else '(nothing: live score)'} | {100 * pv:.1f}% |")
        n_wi = sum(1 for o in data["opportunities"] if o.get("whatif"))
        L("")
        L(f"- Re-scored through LightGBM + isotonic (+ solution isotonic) for {n_wi} of {len(data['opportunities'])} exported "
          "opportunities (all whose reasons come from the model). Event evidence is set to never-happened; spend, "
          "division and turnover are set to the median account.")
        L("")
    pl = data["pilot"]
    L("## 7. Pilot sizing (300 vs 300, simulated on the synthetic variance)")
    L("")
    L(f"- Design: {pl['design']['analysis']}; {pl['design']['test']}; {pl['design']['sims']:,} simulated pilots per lift; "
      f"pool {pl['m6']['pool']:,} active accounts in {' and '.join(pl['design']['regions'])}.")
    L("")
    L("| True lift | Cross-sell revenue, ANCOVA (6 mo) | Revenue, unadjusted (6 mo) | Accounts buying a new category (6 mo) | New category (4 mo) |")
    L("|---|---|---|---|---|")
    for r6, r4 in zip(pl["m6"]["rows"], pl["m4"]["rows"]):
        L(f"| +{100 * r6['lift']:.0f}% | {100 * r6['power_ancova']:.0f}% | {100 * r6['power_raw']:.0f}% | "
          f"{100 * r6['power_new_category']:.0f}% | {100 * r4['power_new_category']:.0f}% |")
    L("")
    fmt = lambda v: f"+{100 * v:.0f}%" if v else "not reached by +50%"  # noqa: E731
    L(f"- Minimum detectable lift at 80% power: new-category adoption {fmt(pl['m6']['mde_new_category'])} at 6 months "
      f"({fmt(pl['m4']['mde_new_category'])} by month 4); cross-sell revenue {fmt(pl['m6']['mde_ancova'])}.")
    L(f"- False-alarm rate at zero lift: {100 * pl['m6']['false_alarm_ancova']:.1f}% (target 5%). Base share of accounts buying "
      f"a new category in 6 months: {100 * pl['m6']['base_new_category_share']:.0f}%.")
    L("- Consequence for the pilot: the go/stop rule uses new-category adoption (detectable); cross-sell revenue per account is "
      "too lumpy to judge at 300 vs 300, so it is reported with a confidence interval and rupees are attributed through an "
      "opportunity holdout (a share of raised opportunities is withheld, so shown vs withheld conversion is SANGAM's effect).")
    L("")
    pb = data["partner"]
    nw = pb["network"]
    L("## 8. Partner view")
    L("")
    L(f"- Partner shown: {pb['partner']['name']} ({pb['partner']['id']}, {pb['partner']['city']}); serves "
      f"{len(pb['served'])} end customer(s) with {sum(len(x['opportunities']) for x in pb['served'])} qualifying opportunity(ies).")
    L(f"- Network (synthetic): {nw['partners']} partners serve {nw['served_accounts']} enterprise accounts; "
      f"{nw['opportunities']} qualifying opportunities worth ₹{nw['value_lakh']:,.1f} lakh route to partners "
      f"(of {nw['all_opportunities']:,} worth ₹{nw['all_value_lakh']:,.1f} lakh in all).")
    L("")
    sc = data.get("scale")
    if sc and sc.get("runs"):
        L("## 9. Scale benchmark (real timings on synthetic worlds)")
        L("")
        L(f"- Machine: {sc['machine']['cpu']}, {sc['machine']['ram_gb']} GB RAM, LightGBM {sc['machine']['lightgbm_threads']} threads; measured {sc['measured']}.")
        L("")
        L("| Accounts | Division records | Invoice lines | Unify | Features | Train + validate | Nightly score + route | Pipeline | Peak memory |")
        L("|---|---|---|---|---|---|---|---|---|")
        for r in sc["runs"]:
            t = r["seconds"]
            L(f"| {r['accounts']:,} | {r['division_records']:,} | {r['invoice_lines']:,} | {t['unify']:.1f}s | {t['features']:.1f}s | "
              f"{t['train_validate']:.1f}s | {t['nightly_score_route']:.1f}s | {r['pipeline_seconds']:.1f}s | {r['peak_memory_gb']} GB |")
        L("")
        L("- Nightly scoring and routing, features and training grow roughly in step with accounts. Unify grows faster: "
          "records without a GSTIN are compared by name with every account in the same state that shares a word. "
          "It runs once from scratch; in production only new records are matched. Same 40 reps at every size.")
        L("")
    L("## Timings")
    L("")
    L(", ".join(f"{kk}: {v}s" for kk, v in timings.items()))
    L("")
    with open(OUT_REPORT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
