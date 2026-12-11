# -*- coding: utf-8 -*-
"""
SANGAM what-if: re-runs the real model with a reason's evidence taken away, so a rep (or a judge) can see what
actually moves the score. Not an approximation from the SHAP shares: the feature rows are rebuilt and scored again
through LightGBM, the isotonic calibration and, for solutions, the solution-level calibration.

"Take the evidence away" means:
- event groups (tender, quote request, new site, support tickets, install base, recipe progress, purchase
  history): set to "never happened" (counts 0, recency 99);
- level groups (spend, division relationship, turnover band): set to the median account in today's snapshot.

For every exported opportunity whose reasons come from the model, all 2^n combinations of its n (<= 3) reasons
are scored. whatif.p[mask] is P(win) with reason i removed when bit i of mask is set; p[0] equals the live P(win).
"""
from __future__ import annotations

import numpy as np

import sangam as S

LEVEL_GROUPS = {"spend", "division", "turnover"}
RECENCY = {"c_recency", "div_recency"}


def _neutral(df, groups, med):
    d = df.copy()
    for g in groups:
        for i in S.GROUP_COLS[g]:
            f = S.FEATS[i]
            if g in LEVEL_GROUPS:
                d[f] = med[f]
            else:
                d[f] = 99 if f in RECENCY else 0
    return d


def build(live, det, bt):
    df = live["df"]
    med = {f: float(df[f].median()) for f in S.FEATS if f not in S.CAT_FEATS}
    rowid, q12 = live["rowid"], live["ex"]["q12"]
    g_iso = bt["g_iso"]

    def one(x, reasons):
        if x["type"] == "renewal" and x.get("sub") == "contract":
            return None                       # contract renewals are scored by renewal rates, not the model
        drivers = [r["driver"] for r in reasons if r["driver"] in S.GROUPS and r["driver"] != "peer"][:3]
        if not drivers:
            return None
        a = x["a"]
        if x["type"] == "solution":
            roles = [ro for ro in S.ROLES[x["recipe"]] if ro["core"] and q12[a, ro["cats"]].sum() == 0]
            cats = sorted({c for ro in roles for c in ro["cats"] if rowid[a, c] >= 0})
        else:
            cats = [x["cats"][0]] if rowid[a, x["cats"][0]] >= 0 else []
        if not cats:
            return None
        base = df.iloc[[int(rowid[a, c]) for c in cats]]
        ps = []
        for mask in range(1 << len(drivers)):
            groups = [drivers[i] for i in range(len(drivers)) if mask >> i & 1]
            pc = dict(zip(cats, det.prob(_neutral(base, groups, med) if groups else base)))
            if x["type"] == "solution":
                pr = [max(pc.get(c, 0.0) for c in ro["cats"]) for ro in roles]
                p = float(g_iso.predict([1 - float(np.prod([1 - v for v in pr]))])[0])
            else:
                p = float(pc[cats[0]])
            ps.append(round(p, 4))
        if abs(ps[0] - x["p"]) > 1e-3:
            raise AssertionError(f"what-if base {ps[0]} != live p {x['p']} for {x['id']}")
        return dict(drivers=drivers, p=ps)

    return one
