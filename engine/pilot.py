# -*- coding: utf-8 -*-
"""
SANGAM pilot sizing: how big a lift can a 300-vs-300 pilot actually detect?

Uses the synthetic world's account-level variance (the real sizing re-runs this on CNL's data in week 4).
Design simulated, exactly as proposed:
- pool: active accounts (CNL revenue in the pre-period) in two regions, West and South;
- each draw: 600 accounts, paired on segment and pre-period revenue, one of each pair randomly to SANGAM;
- primary metric: cross-sell revenue per account (CNL revenue in categories the account had not bought in the
  previous 12 months) over the pilot window;
- a true lift L is applied to the SANGAM arm's pilot-window revenue;
- analysis fixed in advance: values winsorised at the pool's 99th percentile, then ANCOVA
  (pilot revenue ~ arm + pre-period cross-sell + pre-period total revenue), one-sided test of arm > 0 at 5%.
  The unadjusted two-sample comparison is reported alongside.
- secondary metric: share of accounts that buy at least one new category (two-proportion z-test).
Power = share of 2,000 simulated pilots in which the lift is detected. MDE = smallest lift with power >= 80%.
"""
from __future__ import annotations

import numpy as np

import generate as G
import sangam as S

LIFTS = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
N_SIM = 2000
ARM = 300
Z95 = 1.6448536269514722


def _windows(cube, pre_end, months):
    """Pre-period = the 6 months to pre_end; pilot window = the next `months` months."""
    CV, CQ = cube.CV, cube.CQ
    b12_pre = S.W(CQ, pre_end - 17, pre_end - 6) > 0
    b12_post = S.W(CQ, pre_end - 11, pre_end) > 0
    pre = S.W(CV, pre_end - 5, pre_end)
    post = S.W(CV, pre_end + 1, pre_end + months)
    pre_x = np.where(~b12_pre, pre, 0).sum(1)
    post_x = np.where(~b12_post, post, 0).sum(1)
    post_new = (np.where(~b12_post, S.W(CQ, pre_end + 1, pre_end + months), 0) > 0).any(1)
    return pre.sum(1), pre_x, post_x, post_new


def _ancova_t(y, arm, x1, x2):
    """t statistic of the arm coefficient in OLS y ~ 1 + arm + x1 + x2, vectorised over simulations (rows)."""
    n = y.shape[1]
    X = np.stack([np.ones_like(y), arm, x1, x2], 2)            # (sims, n, 4)
    XtX = np.einsum("sni,snj->sij", X, X)
    Xty = np.einsum("sni,sn->si", X, y)
    inv = np.linalg.inv(XtX)
    beta = np.einsum("sij,sj->si", inv, Xty)
    resid = y - np.einsum("sni,si->sn", X, beta)
    s2 = (resid ** 2).sum(1) / (n - 4)
    return beta[:, 1] / np.sqrt(s2 * inv[:, 1, 1])


def run(D, cube, pre_end=24):
    acc = D["accounts"]
    rng = np.random.default_rng([G.SEED, 2026])
    pool_regions = {"West", "South"}
    out = {}
    for months in (4, 6):
        tot_pre, pre_x, post_x, post_new = _windows(cube, pre_end, months)
        pool = np.nonzero(acc["region"].isin(pool_regions).to_numpy() & (tot_pre > 0))[0]
        cap = np.percentile(post_x[pool], 99)
        capx = np.percentile(pre_x[pool], 99)
        capt = np.percentile(tot_pre[pool], 99)
        seg = acc["segment"].map({s: i for i, s in enumerate(G.SEGMENTS)}).to_numpy()
        draws = np.stack([rng.choice(pool, size=2 * ARM, replace=False) for _ in range(N_SIM)])
        # pair on segment, then pre-period revenue: sort, consecutive pairs, coin flip within each pair
        key = seg[draws] * 1e12 + tot_pre[draws]
        order = np.argsort(key, axis=1, kind="mergesort")
        draws = np.take_along_axis(draws, order, 1)
        flip = rng.random((N_SIM, ARM)) < 0.5
        arm = np.zeros((N_SIM, 2 * ARM))
        arm[:, 0::2] = flip
        arm[:, 1::2] = ~flip
        yb = post_x[draws]
        x1 = np.minimum(pre_x[draws], capx) / 1e5
        x2 = np.minimum(tot_pre[draws], capt) / 1e5
        nb = post_new[draws].astype(float)
        p0 = nb.mean()
        rows = []
        for L in LIFTS:
            y = np.minimum(yb * np.where(arm == 1, 1 + L, 1.0), cap * (1 + L)) / 1e5
            t_anc = _ancova_t(y, arm, x1, x2)
            m1, m0 = (y * arm).sum(1) / ARM, (y * (1 - arm)).sum(1) / ARM
            v1 = ((y - m1[:, None]) ** 2 * arm).sum(1) / (ARM - 1)
            v0 = ((y - m0[:, None]) ** 2 * (1 - arm)).sum(1) / (ARM - 1)
            t_raw = (m1 - m0) / np.sqrt(v1 / ARM + v0 / ARM)
            # secondary: relative lift L in the share buying a new category
            extra = (rng.random(nb.shape) < (p0 * L) / max(1 - p0, 1e-9)) & (arm == 1) & (nb == 0)
            nb2 = np.where(extra, 1.0, nb)
            q1, q0 = (nb2 * arm).sum(1) / ARM, (nb2 * (1 - arm)).sum(1) / ARM
            qp = (q1 + q0) / 2
            z = (q1 - q0) / np.sqrt(np.maximum(qp * (1 - qp) * 2 / ARM, 1e-12))
            rows.append(dict(lift=L, power_ancova=round(float((t_anc > Z95).mean()), 3),
                             power_raw=round(float((t_raw > Z95).mean()), 3),
                             power_new_category=round(float((z > Z95).mean()), 3)))

        def mde(k):
            for r in rows:
                if r["lift"] > 0 and r[k] >= 0.8:
                    return r["lift"]
            return None

        out[f"m{months}"] = dict(months=months, rows=rows, mde_ancova=mde("power_ancova"), mde_raw=mde("power_raw"),
                                 mde_new_category=mde("power_new_category"), pool=int(len(pool)),
                                 base_new_category_share=round(float(p0), 3),
                                 false_alarm_ancova=rows[0]["power_ancova"], false_alarm_raw=rows[0]["power_raw"])
    return dict(design=dict(arm=ARM, regions=sorted(pool_regions), sims=N_SIM, test="one-sided, 5%",
                            metric="cross-sell revenue per account (categories not bought in the previous 12 months)",
                            analysis="winsorised at the 99th percentile; ANCOVA on pre-period cross-sell and total revenue; "
                                     "accounts paired on segment and pre-period revenue",
                            window=f"pre-period M{pre_end - 5}-M{pre_end}, pilot window from M{pre_end + 1}",
                            synthetic=True),
                **out)
