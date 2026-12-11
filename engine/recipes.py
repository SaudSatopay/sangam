# -*- coding: utf-8 -*-
"""
SANGAM recipe miner: finds solution recipes in CNL's own invoice history, so the recipe book grows with the
portfolio instead of being written by hand.

Input: CNL invoice lines only (account, month, category, quantity). It never reads the generator's project ids,
line kinds or the planted recipes; those are used only afterwards, to score what it found (like Unify is scored
against ground truth).

1. Project-like lines: a category the account had not bought in the previous 6 months, or a quantity above
   2.5x the account's median for that category (a project, not routine replenishment).
2. Episodes: an account's project-like lines chained while gaps are at most 1 month and the span at most
   5 months (a project's parts arrive over a few months).
3. Seeds: category triples that appear together in at least 20 episodes with lift >= 2 (together far more
   often than chance), strongest first (support x log lift).
4. Grow: add every category bought in >= 25% of the episodes that contain most (75%) of the bundle and at least
   2x more often than its base rate; repeat until stable. Partial projects still count, which matters because
   customers buy many parts from competitors.
5. Keep a bundle only if it is not a near-duplicate of a stronger one (Jaccard < 0.5, and less than 75% of
   the smaller one contained in the other). Core roles = bought in >= 50% of the bundle's episodes; the rest
   are add-ons.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

import generate as G

NC = G.NC
LOOKBACK = 6
SPIKE = 2.5
MIN_SEED_SUP = 20
SEED_LIFT = 2.0
GROW_CONF = 0.25
GROW_LIFT = 2.0
SOFT = 0.75
CORE_CONF = 0.5
MAX_BUNDLES = 8


def project_episodes(tx):
    t = tx[["account_idx", "month", "category", "qty"]].copy()
    t["c"] = t["category"].map(G.CAT_IDX).astype(int)
    t = t.sort_values(["account_idx", "c", "month"], kind="mergesort")
    med = t.groupby(["account_idx", "c"])["qty"].transform("median")
    prev = t.groupby(["account_idx", "c"])["month"].shift(1)
    pl = t[(prev.isna() | (t["month"] - prev > LOOKBACK) | (t["qty"] > SPIKE * med)) & (t["month"] > LOOKBACK)]
    pl = pl.sort_values(["account_idx", "month", "c"], kind="mergesort")
    eps = []
    for a, g in pl.groupby("account_idx", sort=True):
        ms, cs = g["month"].to_numpy(), g["c"].to_numpy()
        start = last = ms[0]
        cur = {int(cs[0])}
        for m, c in zip(ms[1:], cs[1:]):
            if m - last <= 1 and m - start <= 4:
                cur.add(int(c))
                last = m
            else:
                eps.append((int(a), int(start), frozenset(cur)))
                start = last = m
                cur = {int(c)}
        eps.append((int(a), int(start), frozenset(cur)))
    return [e for e in eps if len(e[2]) >= 2], int(len(pl)), int(len(t))


def mine(tx):
    eps, n_pl, n_lines = project_episodes(tx)
    N = len(eps)
    X = np.zeros((N, NC), bool)
    acct = np.array([e[0] for e in eps])
    for i, e in enumerate(eps):
        X[i, sorted(e[2])] = True
    p1 = X.mean(0)
    seeds = []
    for s in itertools.combinations(range(NC), 3):
        sup = int(X[:, list(s)].all(1).sum())
        if sup < MIN_SEED_SUP:
            continue
        lift = (sup / N) / float(np.prod(p1[list(s)]))
        if lift >= SEED_LIFT:
            seeds.append((sup * np.log(lift), s, sup, lift))
    seeds.sort(key=lambda z: (-z[0], z[1]))
    kept = []
    for score, s, sup, lift in seeds:
        B = set(s)
        for _ in range(6):
            need = min(len(B), max(3, int(np.ceil(SOFT * len(B)))))
            m = X[:, sorted(B)].sum(1) >= need
            conf = X[m].mean(0)
            nb = set(s) | {c for c in range(NC) if conf[c] >= GROW_CONF and conf[c] / max(p1[c], 1e-9) >= GROW_LIFT}
            if nb == B:
                break
            B = nb
        B = frozenset(B)
        dup = False
        for k in kept:
            inter = len(B & k["set"])
            if inter / len(B | k["set"]) >= 0.5 or inter / min(len(B), len(k["set"])) >= 0.75:
                dup = True
                break
        if dup:
            continue
        need = min(len(B), max(3, int(np.ceil(SOFT * len(B)))))
        m = X[:, sorted(B)].sum(1) >= need
        conf = X[m].mean(0)
        set_lift = float(m.mean() / max(np.prod([p1[c] for c in B]) ** (need / len(B)), 1e-12))
        kept.append(dict(set=B, seed=s, seed_support=sup, seed_lift=float(lift), episodes=int(m.sum()),
                         accounts=int(len(np.unique(acct[m]))), conf={c: float(conf[c]) for c in B},
                         score=float(score)))
        if len(kept) >= MAX_BUNDLES:
            break
    # pairwise co-purchase lift between categories across episodes (for the constellation view)
    co = X.T.astype(float) @ X.astype(float)
    edges = []
    for i in range(NC):
        for j in range(i + 1, NC):
            if co[i, j] >= 25:
                lift = (co[i, j] / N) / (p1[i] * p1[j])
                if lift >= 1.8:
                    edges.append((i, j, int(co[i, j]), float(lift)))
    return dict(bundles=kept, n_episodes=N, n_project_lines=n_pl, n_lines=n_lines, p1=p1, edges=edges)


def planted():
    out = []
    for r in G.RECIPES:
        core, allc = [], set()
        for ro in r["roles"]:
            cc = {G.CAT_IDX[ro["category"]]} | {G.CAT_IDX[x] for x in ro.get("alt", [])}
            allc |= cc
            if ro["core"]:
                core.append(cc)
        out.append(dict(id=r["id"], name=r["name"], core=core, all=allc))
    return out


def score(res):
    """Compare mined bundles with the planted recipes (ground truth, used only here)."""
    P = planted()
    rows = []
    for b in res["bundles"]:
        S = b["set"]
        best = max(P, key=lambda r: (len(S & r["all"]) / len(S | r["all"]), r["id"]))
        core_found = sum(1 for cc in best["core"] if cc & S)
        extra = len(S - best["all"])
        b["match"] = dict(recipe=best["id"], name=best["name"], jaccard=round(len(S & best["all"]) / len(S | best["all"]), 2),
                          core_found=core_found, core_total=len(best["core"]), extra=extra,
                          rediscovered=bool(core_found / len(best["core"]) >= 0.6 and extra <= 1))
    per = []
    for r in P:
        ms = [b for b in res["bundles"] if b["match"]["recipe"] == r["id"] and b["match"]["rediscovered"]]
        best = max(ms, key=lambda b: (b["match"]["core_found"], b["match"]["jaccard"])) if ms else None
        per.append(dict(recipe=r["id"], name=r["name"], found=best is not None,
                        core_found=best["match"]["core_found"] if best else 0, core_total=len(r["core"])))
    return per


def export(res, per):
    names = {c["id"]: c["name"] for c in G.CATEGORIES}
    bundles = []
    for b in res["bundles"]:
        cats = sorted(b["set"], key=lambda c: (-b["conf"][c], c))
        bundles.append(dict(
            categories=[dict(category=G.CAT_IDS[c], name=names[G.CAT_IDS[c]], division=G.DIV_IDS[G.CAT_DIV[c]],
                             core=bool(b["conf"][c] >= CORE_CONF), share=round(b["conf"][c], 2)) for c in cats],
            seed=[G.CAT_IDS[c] for c in b["seed"]], seed_lift=round(b["seed_lift"], 1), episodes=b["episodes"],
            accounts=b["accounts"], match=b["match"]))
    return dict(
        method="Project-like CNL invoice lines (new category in 6 months, or a 2.5x quantity spike) chained into "
               "episodes; seed triples with lift >= 2 grown by conditional co-purchase; near-duplicates removed.",
        n_lines=res["n_lines"], n_project_lines=res["n_project_lines"], n_episodes=res["n_episodes"],
        bundles=bundles, planted=per,
        found=sum(p["found"] for p in per), planted_total=len(per),
        base_share={G.CAT_IDS[c]: round(float(res["p1"][c]), 3) for c in range(NC)},
        edges=[dict(a=G.CAT_IDS[i], b=G.CAT_IDS[j], n=n, lift=round(l, 1)) for i, j, n, l in res["edges"]])


if __name__ == "__main__":
    import sys
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    D = G.generate(G.SEED)
    res = mine(D["tx"])
    per = score(res)
    print(f"mined in {time.time() - t0:.1f}s; episodes {res['n_episodes']:,}; project-like lines "
          f"{res['n_project_lines']:,} of {res['n_lines']:,}")
    for b in res["bundles"]:
        mm = b["match"]
        cats = "+".join(("*" if b["conf"][c] >= CORE_CONF else "") + G.CAT_IDS[c] for c in sorted(b["set"], key=lambda c: -b["conf"][c]))
        print(f"  {cats:80s} ep={b['episodes']:4d} acc={b['accounts']:4d} -> {mm['recipe']:18s} core {mm['core_found']}/{mm['core_total']} "
              f"extra {mm['extra']} jac {mm['jaccard']} {'REDISCOVERED' if mm['rediscovered'] else 'candidate'}")
    print("planted:", [(p["recipe"], p["found"], f"{p['core_found']}/{p['core_total']}") for p in per])
