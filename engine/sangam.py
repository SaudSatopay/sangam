# -*- coding: utf-8 -*-
"""
SANGAM engine: Unify -> Detect (A next product, B solution gap, C renewal/annuity)
-> rank by expected value -> Route -> simulated Work state; plus the backtest.

Inputs are the SYNTHETIC tables from generate.py. Nothing here reads ground truth
except (a) Unify scoring and (b) backtest labels, which come from later months of
the same transaction table (strict time split).
"""
from __future__ import annotations

import re
from collections import defaultdict
from difflib import SequenceMatcher

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score

import generate as G

NC, ND, NR, M = G.NC, G.ND, len(G.RECIPES), G.N_MONTHS
TODAY = pd.Timestamp(G.TODAY)
AMC, MON = G.CAT_IDX["amc"], G.CAT_IDX["monitoring"]
SWS = G.DIV_IDX["sws"]

# time split (snapshot month t: features use months <= t, label = purchase in t+1..t+3)
TRAIN_T = list(range(12, 22))      # labels through month 24 (Dec 2025)
ES_T = [24, 25]                    # tune: early stopping   (labels months 25-28)
CAL_T = [26, 27]                   # tune: isotonic calibration (labels months 27-30)
TUNE_T = ES_T + CAL_T              # labels within months 25-30
TEST_T = [31, 32, 33]              # labels months 32-36 (Dec 2026 only to the 8th)
LIVE_T = 36

P_MIN = 0.05                       # minimum P(win) to raise an opportunity
EV_MIN = 0.02                      # minimum EV (₹ lakh) to raise an opportunity
CAP_PER_REP = 10

# --------------------------------------------------------------------------
# Recipe structure
# --------------------------------------------------------------------------
ROLES = []
for _r in G.RECIPES:
    ROLES.append([dict(cat=ro["category"], cats=[G.CAT_IDX[ro["category"]]] + [G.CAT_IDX[x] for x in ro.get("alt", [])],
                       core=ro["core"], qty=ro["qty"]) for ro in _r["roles"]])
CR = np.zeros((NC, NR), bool)
CR_CORE = np.zeros((NC, NR), bool)
for _ri, _roles in enumerate(ROLES):
    for _ro in _roles:
        for _c in _ro["cats"]:
            CR[_c, _ri] = True
            CR_CORE[_c, _ri] |= _ro["core"]
SR = ((CR.astype(int) @ CR.T.astype(int)) > 0) & ~np.eye(NC, dtype=bool)   # categories sharing a recipe
NS_CAT = np.zeros(NC)
for _r in G.NEWSITE_RECIPES:
    NS_CAT[CR[:, G.RECIPE_IDX[_r]]] = 1.0
IS_AMC = np.zeros(NC)
IS_AMC[AMC] = 1.0
AMC_DEVICE = np.array([G.CAT[c]["amc_device"] for c in G.CAT_IDS])
UNIT_PRICE = np.array([G.CAT[c]["unit_price"] for c in G.CAT_IDS], float)
MARGIN = np.array([G.CAT[c]["margin_pct"] for c in G.CAT_IDS], float) / 100.0


def _cum(X):
    return np.concatenate([np.zeros(X.shape[:-1] + (1,)), X.cumsum(-1)], axis=-1)


def W(cum, s, e):
    """Sum over months s..e inclusive (1-based) from a cumulative array."""
    s, e = max(s, 1), min(e, M)
    if e < s:
        return np.zeros(cum.shape[:-1])
    return cum[..., e] - cum[..., s - 1]


def fmt_date(ts):
    return f"{ts.day} {G.MONTH_ABBR[ts.month - 1]} {ts.year}"


def mdate(m, d):
    return pd.Timestamp(G.date_str(m, d))


# ==========================================================================
# 1. UNIFY
# ==========================================================================
_CITY_RE = re.compile(r"\b(" + "|".join(sorted((c.lower() for c in G.CITY_INFO), key=len, reverse=True)) + r")\b")
_LEGAL_TOK = {"pvt", "ltd", "llp", "co", "company", "private", "limited", "ms", "and"}
AUTO_T, REVIEW_T = 0.92, 0.78


def norm_tokens(name):
    s = name.lower().replace("m/s.", " ").replace("m/s", " ").replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bl l p\b", "llp", s)
    s = _CITY_RE.sub(" ", s)
    return [t for t in s.split() if t not in _LEGAL_TOK]


def _ratio(a, b):
    return SequenceMatcher(None, a, b).ratio() if (a or b) else 1.0


def name_similarity(ta, tb):
    """0.5 x token-set ratio + 0.5 x ratio of sorted tokens (both via difflib)."""
    sa, sb = set(ta), set(tb)
    inter = " ".join(sorted(sa & sb))
    t1 = " ".join(x for x in (inter, " ".join(sorted(sa - sb))) if x)
    t2 = " ".join(x for x in (inter, " ".join(sorted(sb - sa))) if x)
    ts = _ratio(t1, t2)
    if inter:
        ts = max(ts, _ratio(inter, t1), _ratio(inter, t2))
    return 0.5 * ts + 0.5 * _ratio(" ".join(sorted(ta)), " ".join(sorted(tb)))


class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra
        return ra


def unify(masters):
    R = masters.sort_values("record_id").reset_index(drop=True)
    n = len(R)
    uf = _UF(n)
    method = np.array(["new"] * n, dtype=object)
    conf = np.zeros(n)
    gst = R["gstin"].to_numpy()
    names, cities, states = R["name"].to_numpy(), R["city"].to_numpy(), R["state"].to_numpy()
    has_g = np.array([isinstance(g, str) for g in gst])
    # step 1: exact GSTIN
    by_g = defaultdict(list)
    for i in np.nonzero(has_g)[0]:
        by_g[gst[i]].append(int(i))
    for g in sorted(by_g):
        ids = by_g[g]
        if len(ids) > 1:
            for j in ids[1:]:
                uf.union(ids[0], j)
            for j in ids:
                method[j], conf[j] = "gstin", 1.0
    # step 2: same PAN (chars 3-12) across state registrations
    by_pan = defaultdict(list)
    for g in sorted(by_g):
        by_pan[g[2:12]].append(g)
    for pan in sorted(by_pan):
        gs = by_pan[pan]
        if len(gs) > 1:
            for g2 in gs[1:]:
                uf.union(by_g[gs[0]][0], by_g[g2][0])
                for j in by_g[g2]:
                    method[j], conf[j] = "pan", 0.98
    for i in np.nonzero(has_g & (method == "new"))[0]:
        method[i], conf[i] = "anchor", 1.0
    n_gstin = int((method == "gstin").sum())
    n_pan = int((method == "pan").sum())
    # step 3: fuzzy name + city for records without GSTIN (blocked by state + shared token)
    toks = [tuple(norm_tokens(x)) for x in names]
    comp, index = {}, defaultdict(set)
    memo = {}                      # name pairs repeat across blocks: score each distinct pair once

    def sim(ta, tb):
        v = memo.get((ta, tb))
        if v is None:
            v = memo[(ta, tb)] = name_similarity(ta, tb)
        return v

    def add_to(root, i):
        c = comp.setdefault(root, {"toks": set(), "cities": set(), "rec": i})
        c["toks"].add(toks[i])
        c["cities"].add(cities[i])
        for t in set(toks[i]):
            index[(states[i], t)].add(root)

    for i in np.nonzero(has_g)[0]:
        add_to(uf.find(int(i)), int(i))
    review = []
    n_name = 0
    for i in np.nonzero(~has_g)[0]:
        i = int(i)
        cands = set()
        for t in set(toks[i]):
            cands |= index.get((states[i], t), set())
        best, bs, bcm = None, 0.0, False
        for r in sorted(cands):
            c = comp[r]
            s = max(sim(toks[i], tt) for tt in c["toks"])
            cm = cities[i] in c["cities"]
            if s + 0.02 * cm > bs + 0.02 * bcm:
                best, bs, bcm = r, s, cm
        if best is not None and bs >= AUTO_T and bcm:
            uf.union(best, i)
            add_to(best, i)
            method[i], conf[i] = "name+city", round(bs, 3)
            n_name += 1
        else:
            if best is not None and (bs >= REVIEW_T and bcm or bs >= AUTO_T):
                review.append(dict(record_id=R.at[i, "record_id"], division=R.at[i, "division"], name=names[i],
                                   city=cities[i], candidate_record=R.at[comp[best]["rec"], "record_id"],
                                   candidate_name=names[comp[best]["rec"]], similarity=round(bs, 3),
                                   same_city=bool(bcm)))
                method[i], conf[i] = "review", round(bs, 3)
            add_to(i, i)
    roots = np.array([uf.find(i) for i in range(n)])
    truth = R["true_account_idx"].to_numpy()

    def npairs(labels):
        _, cnt = np.unique(labels, return_counts=True)
        return int((cnt * (cnt - 1) // 2).sum())

    joint = pd.Series(roots.astype(np.int64) * 100000 + truth).value_counts().to_numpy()
    tp = int((joint * (joint - 1) // 2).sum())
    pred_pairs, true_pairs = npairs(roots), npairs(truth)
    R["root"], R["method"], R["confidence"] = roots, method, conf
    stats = dict(raw_records=n, unified_accounts=int(len(np.unique(roots))), true_accounts=int(len(np.unique(truth))),
                 by_gstin=n_gstin, by_pan=n_pan, by_name=n_name, review_queue=len(review),
                 singletons=int((pd.Series(roots).value_counts() == 1).sum()),
                 missing_gstin_records=int((~has_g).sum()),
                 precision=round(100.0 * tp / max(pred_pairs, 1), 2), recall=round(100.0 * tp / max(true_pairs, 1), 2),
                 pairs_true=true_pairs, pairs_predicted=pred_pairs, pairs_correct=tp)
    return dict(stats=stats, records=R, review=review)


# ==========================================================================
# 2. CUBE (dense account x category x month view of CNL data)
# ==========================================================================
class Cube:
    def __init__(self, D):
        self.D = D
        acc = D["accounts"]
        self.A = A = len(acc)
        self.seg = acc["segment"].map({s: i for i, s in enumerate(G.SEGMENTS)}).to_numpy()
        self.region = acc["region"].map({r: i for i, r in enumerate(G.REGIONS)}).to_numpy()
        tx = D["tx"]
        a = tx["account_idx"].to_numpy()
        c = tx["category"].map(G.CAT_IDX).to_numpy()
        m = tx["month"].to_numpy() - 1
        V = np.zeros((A, NC, M))
        Q = np.zeros((A, NC, M))
        np.add.at(V, (a, c, m), tx["value"].to_numpy())
        np.add.at(Q, (a, c, m), tx["qty"].to_numpy())
        self.V, self.Q = V, Q
        self.CV, self.CQ = _cum(V), _cum(Q)
        months = np.arange(1, M + 1)
        self.L = np.maximum.accumulate(np.where(Q > 0, months, 0), axis=2)
        self.CD = np.zeros((NC, ND))
        self.CD[np.arange(NC), G.CAT_DIV] = 1
        VD = np.einsum("acm,cd->adm", V, self.CD)
        QD = np.einsum("acm,cd->adm", Q, self.CD)
        self.CVD = _cum(VD)
        self.LD = np.maximum.accumulate(np.where(QD > 0, months, 0), axis=2)
        anyb = Q.sum(1) > 0
        self.first = np.where(anyb.any(1), anyb.argmax(1) + 1, 999)
        # signals
        sg = D["signals"]
        sa, smi, typ = sg["account_idx"].to_numpy(), sg["month"].to_numpy() - 1, sg["type"].to_numpy()

        def cnt(mask):
            X = np.zeros((A, M))
            np.add.at(X, (sa[mask], smi[mask]), 1)
            return _cum(X)

        self.CTEN, self.CNS, self.CST = cnt(typ == "tender"), cnt(typ == "new_site"), cnt(typ == "support_ticket")
        mk = typ == "tender"
        X = np.zeros((A, NR, M))
        np.add.at(X, (sa[mk], sg.loc[mk, "recipe"].map(G.RECIPE_IDX).to_numpy(), smi[mk]), 1)
        self.CTENR = _cum(X)
        mk = typ == "quote_request"
        X = np.zeros((A, NC, M))
        np.add.at(X, (sa[mk], sg.loc[mk, "category"].map(G.CAT_IDX).to_numpy(), smi[mk]), 1)
        self.CQR = _cum(X)
        self.TB = D["tb"][:, 1:].astype(float)
        # install base (CNL-sold hardware incl. pre-2024 ERP records) and contracts
        ib = D["install_base"]
        ia, ic = ib["account_idx"].to_numpy(), ib["category"].map(G.CAT_IDX).to_numpy()
        ibm, iu, iw = ib["buy_month"].to_numpy(), ib["units"].to_numpy().astype(float), ib["warranty_end"].to_numpy()
        ct = D["contracts"]
        ca, cc = ct["account_idx"].to_numpy(), ct["category"].map(G.CAT_IDX).to_numpy()
        cs, ce, cq = ct["start_month"].to_numpy(), ct["end_month"].to_numpy(), ct["qty"].to_numpy().astype(float)
        cam = G.CAT_IDX["ip_camera"]
        self.ib_hw, self.ib_out, self.ib_w3, self.ib_cams = (np.zeros((A, M + 1)) for _ in range(4))
        self.amc_act, self.mon_act = np.zeros((A, M + 1)), np.zeros((A, M + 1))
        self.old_c = np.zeros((A, NC, M + 1))
        for t in range(1, M + 1):
            age = t - ibm
            alive = (ibm <= t) & (age < 60)
            self.ib_hw[:, t] = np.bincount(ia[alive], iu[alive], A)
            o = alive & (iw <= t)
            self.ib_out[:, t] = np.bincount(ia[o], iu[o], A)
            w3 = alive & (iw > t) & (iw <= t + 3)
            self.ib_w3[:, t] = np.bincount(ia[w3], iu[w3], A)
            cm = alive & (ic == cam)
            self.ib_cams[:, t] = np.bincount(ia[cm], iu[cm], A)
            old = (ibm <= t) & (age >= 42) & (age < 84)
            tmp = np.zeros((A, NC))
            np.add.at(tmp, (ia[old], ic[old]), iu[old])
            self.old_c[:, :, t] = tmp
            act = (cs <= t) & (t < ce)
            am, mo = act & (cc == AMC), act & (cc == MON)
            self.amc_act[:, t] = np.bincount(ca[am], cq[am], A)
            self.mon_act[:, t] = np.bincount(ca[mo], cq[mo], A)

    def ib_state(self, t):
        hw, out, w3 = self.ib_hw[:, t], self.ib_out[:, t], self.ib_w3[:, t]
        amc, cams, mon = self.amc_act[:, t], self.ib_cams[:, t], self.mon_act[:, t]
        out_noamc = np.maximum(0, out - amc)
        unc = np.maximum(0, hw - amc)
        w3_noamc = np.minimum(w3, np.maximum(0, unc - out_noamc))
        return dict(hw=hw, amc=amc, unc=unc, out_noamc=out_noamc, w3_noamc=w3_noamc, cams=cams,
                    cam_nomon=np.maximum(0, cams - mon))


def coverage(b12):
    A = b12.shape[0]
    cov = np.zeros((A, NR))
    RC = np.zeros((A, NC, NR), bool)
    role_cov = []
    for ri, roles in enumerate(ROLES):
        rc = np.stack([b12[:, ro["cats"]].any(1) for ro in roles], 1)
        core = np.array([ro["core"] for ro in roles])
        cov[:, ri] = rc[:, core].mean(1)
        for j, ro in enumerate(roles):
            for c in ro["cats"]:
                RC[:, c, ri] = rc[:, j]
        role_cov.append(rc)
    return cov, RC, role_cov


# ==========================================================================
# 3. FEATURES (one row per account x category NOT bought in the last 12 months)
# ==========================================================================
FEATS = ["seg", "region", "cat", "acc_s12", "acc_s3", "acc_growth", "months_active_12", "n_cats_12",
         "div_breadth", "div_s12", "div_recency", "div_ncats", "ever_c", "c_recency", "cat_pop", "seg_cat_pop",
         "rc_max_cov", "rc_gap_n", "rc_gap_best", "related_3m", "related_12m", "tender_3m", "tender_6m",
         "tender_match_3m", "tender_match_6m", "qr_c_3m", "qr_c_6m", "qr_any_3m", "ns_3m", "ns_6m",
         "ns_match_3m", "st_3m", "st_6m", "support_x_amc", "tb_last", "tb_mean3", "ib_hw", "ib_out_noamc",
         "ib_w3_noamc", "ib_amc_active", "ib_cams", "ib_cam_nomon", "old_units_c", "cat_ib_signal", "tenure"]
CAT_FEATS = ["seg", "region", "cat"]
GROUP_OF = {
    "tender_3m": "tender", "tender_6m": "tender", "tender_match_3m": "tender", "tender_match_6m": "tender",
    "qr_c_3m": "quote", "qr_c_6m": "quote", "qr_any_3m": "quote",
    "ns_3m": "new_site", "ns_6m": "new_site", "ns_match_3m": "new_site",
    "st_3m": "support", "st_6m": "support", "support_x_amc": "support",
    "tb_last": "turnover", "tb_mean3": "turnover",
    "rc_max_cov": "recipe", "rc_gap_n": "recipe", "rc_gap_best": "recipe", "related_3m": "recipe",
    "related_12m": "recipe",
    "ib_hw": "install_base", "ib_out_noamc": "install_base", "ib_w3_noamc": "install_base",
    "ib_amc_active": "install_base", "ib_cams": "install_base", "ib_cam_nomon": "install_base",
    "old_units_c": "install_base", "cat_ib_signal": "install_base",
    "acc_s12": "spend", "acc_s3": "spend", "acc_growth": "spend", "months_active_12": "spend",
    "n_cats_12": "spend", "tenure": "spend",
    "div_breadth": "division", "div_s12": "division", "div_recency": "division", "div_ncats": "division",
    "ever_c": "history", "c_recency": "history",
    "cat_pop": "peer", "seg_cat_pop": "peer", "seg": "peer", "region": "peer", "cat": "peer",
}
GROUPS = ["tender", "quote", "new_site", "support", "turnover", "recipe", "install_base", "spend",
          "division", "history", "peer"]
GROUP_COLS = {g: np.array([i for i, f in enumerate(FEATS) if GROUP_OF[f] == g]) for g in GROUPS}


def snapshot(cube, t, label=True):
    A = cube.A
    s12, q12 = W(cube.CV, t - 11, t), W(cube.CQ, t - 11, t)
    s3, p3 = W(cube.CV, t - 2, t), W(cube.CV, t - 5, t - 3)
    b12 = q12 > 0
    elig = ~b12
    acc12, acc3, accp3 = s12.sum(1), s3.sum(1), p3.sum(1)
    d12 = W(cube.CVD, t - 11, t)
    dc = G.CAT_DIV
    LDt, Lt = cube.LD[:, :, t - 1], cube.L[:, :, t - 1]
    cov, RC, role_cov = coverage(b12)
    covb = cov[:, None, :]
    gap = CR_CORE[None] & ~RC & (covb >= 0.4) & (covb < 1)
    ibs = cube.ib_state(t)
    oldc = cube.old_c[:, :, t]
    cib = np.log1p(oldc)
    cib[:, AMC] = np.log1p(ibs["out_noamc"] + ibs["w3_noamc"])
    cib[:, MON] = np.log1p(ibs["cam_nomon"])
    st3 = W(cube.CST, t - 2, t)
    ns3 = W(cube.CNS, t - 2, t)
    qr3 = W(cube.CQR, t - 2, t)
    crt = CR.T.astype(float)
    F = {
        "seg": cube.seg[:, None], "region": cube.region[:, None], "cat": np.arange(NC)[None, :],
        "acc_s12": np.log1p(acc12 / 1e5)[:, None], "acc_s3": np.log1p(acc3 / 1e5)[:, None],
        "acc_growth": (np.log1p(acc3 / 1e5) - np.log1p(accp3 / 1e5))[:, None],
        "months_active_12": (cube.Q[:, :, max(0, t - 12):t].sum(1) > 0).sum(1)[:, None],
        "n_cats_12": b12.sum(1)[:, None], "div_breadth": (d12 > 0).sum(1)[:, None],
        "div_s12": np.log1p(d12[:, dc] / 1e5), "div_recency": np.where(LDt > 0, t - LDt, 99)[:, dc],
        "div_ncats": (b12.astype(float) @ cube.CD)[:, dc],
        "ever_c": (Lt > 0).astype(float), "c_recency": np.where(Lt > 0, t - Lt, 99),
        "cat_pop": b12.mean(0)[None, :],
        "seg_cat_pop": np.stack([b12[cube.seg == s].mean(0) for s in range(len(G.SEGMENTS))])[cube.seg],
        "rc_max_cov": np.where(CR[None], covb, 0).max(2), "rc_gap_n": gap.sum(2),
        "rc_gap_best": np.where(gap, covb, 0).max(2),
        "related_3m": np.log1p((s3 @ SR) / 1e5), "related_12m": np.log1p((s12 @ SR) / 1e5),
        "tender_3m": W(cube.CTEN, t - 2, t)[:, None], "tender_6m": W(cube.CTEN, t - 5, t)[:, None],
        "tender_match_3m": W(cube.CTENR, t - 2, t) @ crt, "tender_match_6m": W(cube.CTENR, t - 5, t) @ crt,
        "qr_c_3m": qr3, "qr_c_6m": W(cube.CQR, t - 5, t), "qr_any_3m": qr3.sum(1)[:, None],
        "ns_3m": ns3[:, None], "ns_6m": W(cube.CNS, t - 5, t)[:, None], "ns_match_3m": ns3[:, None] * NS_CAT[None],
        "st_3m": st3[:, None], "st_6m": W(cube.CST, t - 5, t)[:, None], "support_x_amc": st3[:, None] * IS_AMC[None],
        "tb_last": cube.TB[:, t - 1][:, None], "tb_mean3": cube.TB[:, max(0, t - 3):t].mean(1)[:, None],
        "ib_hw": np.log1p(ibs["hw"])[:, None], "ib_out_noamc": np.log1p(ibs["out_noamc"])[:, None],
        "ib_w3_noamc": np.log1p(ibs["w3_noamc"])[:, None], "ib_amc_active": np.log1p(ibs["amc"])[:, None],
        "ib_cams": np.log1p(ibs["cams"])[:, None], "ib_cam_nomon": np.log1p(ibs["cam_nomon"])[:, None],
        "old_units_c": np.log1p(oldc), "cat_ib_signal": cib,
        "tenure": np.clip(t - cube.first + 1, 0, None)[:, None],
    }
    ai, ci = np.nonzero(elig)
    df = pd.DataFrame({k: np.broadcast_to(F[k], (A, NC))[ai, ci] for k in FEATS})
    for k in CAT_FEATS:
        df[k] = df[k].astype(int)
    df["a"], df["c"], df["t"] = ai, ci, t
    if label:
        qn, vn = W(cube.CQ, t + 1, t + 3), W(cube.CV, t + 1, t + 3)
        df["y"] = (qn[ai, ci] > 0).astype(int)
        df["yval"] = vn[ai, ci]
    ex = dict(s12=s12, q12=q12, b12=b12, cov=cov, RC=RC, role_cov=role_cov, d12=d12, acc12=acc12, gap=gap,
              ibs=ibs, oldc=oldc)
    return df, ex


def leakage_check(D, cube, t):
    """Rebuild the cube from data truncated at month t and confirm every feature of snapshot t is
    unchanged, i.e. features cannot see the label window."""
    Dt = dict(D)
    Dt["tx"] = D["tx"][D["tx"]["month"] <= t]
    Dt["signals"] = D["signals"][D["signals"]["month"] <= t]
    Dt["install_base"] = D["install_base"][D["install_base"]["buy_month"] <= t]
    Dt["contracts"] = D["contracts"][D["contracts"]["start_month"] <= t]
    tb = D["tb"].copy()
    tb[:, t + 1:] = 0
    Dt["tb"] = tb
    a, _ = snapshot(cube, t, label=False)
    b, _ = snapshot(Cube(Dt), t, label=False)
    same_rows = len(a) == len(b) and bool((a[["a", "c"]].to_numpy() == b[["a", "c"]].to_numpy()).all())
    bad = [f for f in FEATS if same_rows and float(np.abs(a[f].to_numpy() - b[f].to_numpy()).max()) > 1e-9]
    return dict(snapshot=t, rows=int(len(a)), identical=bool(same_rows and not bad), differing_features=bad)


# ==========================================================================
# 4. DETECTOR A (LightGBM + isotonic calibration)
# ==========================================================================
PARAMS = dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=200,
              feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=2.0,
              cat_smooth=10, seed=42, bagging_seed=42, feature_fraction_seed=42, data_random_seed=42,
              deterministic=True, force_row_wise=True, num_threads=4, verbose=-1)


class DetectorA:
    def __init__(self, cube):
        self.cube = cube
        self.snaps = {t: snapshot(cube, t) for t in TRAIN_T + TUNE_T + TEST_T}

    def rows(self, ts):
        return pd.concat([self.snaps[t][0] for t in ts], ignore_index=True)

    def fit(self):
        tr, es, ca = self.rows(TRAIN_T), self.rows(ES_T), self.rows(CAL_T)
        dtr = lgb.Dataset(tr[FEATS], tr["y"], categorical_feature=CAT_FEATS, free_raw_data=False)
        des = lgb.Dataset(es[FEATS], es["y"], categorical_feature=CAT_FEATS, reference=dtr)
        self.bst = lgb.train(PARAMS, dtr, num_boost_round=1500, valid_sets=[des],
                             callbacks=[lgb.early_stopping(100, verbose=False)])
        self.best_iter = int(self.bst.best_iteration or self.bst.current_iteration())
        self.iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(self.raw(ca), ca["y"])
        self.n_train, self.n_es, self.n_cal = len(tr), len(es), len(ca)
        self.base_train = float(tr["y"].mean())
        return self

    def raw(self, df):
        return self.bst.predict(df[FEATS], num_iteration=self.best_iter)

    def prob(self, df):
        return self.iso.predict(self.raw(df))

    def contrib(self, df):
        return self.bst.predict(df[FEATS], num_iteration=self.best_iter, pred_contrib=True)

    def prob_matrix(self, t, df=None):
        df = self.snaps[t][0] if df is None else df
        P = np.zeros((self.cube.A, NC))
        P[df["a"].to_numpy(), df["c"].to_numpy()] = self.prob(df)
        return P


def gap_table(cube, t, ex, Pdict, with_label=True):
    """All flagged solution gaps (40% <= core coverage < 100%) at snapshot t, vectorised per recipe.
    Pdict: name -> (A, NC) per-category probabilities. Returns DataFrame (one row per account x recipe)."""
    rows = []
    qn = W(cube.CQ, t + 1, t + 3) > 0 if with_label else None
    cov, role_cov = ex["cov"], ex["role_cov"]
    for ri, roles in enumerate(ROLES):
        flag = (cov[:, ri] >= 0.4) & (cov[:, ri] < 1)
        if not flag.any():
            continue
        core_j = [j for j, ro in enumerate(roles) if ro["core"]]
        miss = np.stack([~role_cov[ri][:, j] for j in core_j], 1)          # (A, ncore)
        out = {"a": np.nonzero(flag)[0], "recipe": ri, "cov": cov[flag, ri]}
        for name, P in Pdict.items():
            pr = np.stack([P[:, roles[j]["cats"]].max(1) for j in core_j], 1)
            out["raw_" + name] = (1 - np.prod(np.where(miss, 1 - pr, 1.0), axis=1))[flag]
        if with_label:
            hit = np.stack([qn[:, roles[j]["cats"]].any(1) for j in core_j], 1)
            out["hit"] = (hit & miss).any(1)[flag].astype(int)
        rows.append(pd.DataFrame(out))
    return pd.concat(rows, ignore_index=True)


# ==========================================================================
# 5. ROUTING HELPERS
# ==========================================================================
class Org:
    def __init__(self, D):
        self.D = D
        acc, reps = D["accounts"], D["reps"]
        self.reps = reps
        self.rep_names = reps["name"].tolist()
        self.rep_region = reps["region"].tolist()
        self.rep_div = reps["division"].tolist()
        key = {(r.division, r.region, r.group): i for i, r in reps.iterrows() if r.role == "rep"}
        A = len(acc)
        self.own = np.zeros((A, ND), int)           # territory owner per account x division
        for a, (reg, city) in enumerate(zip(acc["region"], acc["city"])):
            for d, did in enumerate(G.DIV_IDS):
                self.own[a, d] = key[(did, reg, G.TERR_GROUP[city])]
        self.partner = acc["partner_idx"].to_numpy()
        self.route = self.own.copy()                 # routing: partner-served -> partner's owner
        ps = self.partner >= 0
        self.route[ps] = self.own[self.partner[ps]]
        self.twin = {}
        for i, r in reps.iterrows():
            if r.role == "rep":
                self.twin[i] = key[(r.division, r.region, 1 - r.group)]
        self.head_of_region = {r.region: r["name"] for _, r in reps.iterrows() if r.role == "head"}

    def primary_div(self, d12):
        pd_ = d12.argmax(1)
        pd_[d12.sum(1) <= 0] = 0
        return pd_


# ==========================================================================
# 6. BACKTEST
# ==========================================================================
def _list_metrics(d, score, tie, k1=10, k2=20):
    d = d.sort_values(["t", "rep", score, tie, "a", "c"], ascending=[True, True, False, False, True, True])
    rank = d.groupby(["t", "rep"]).cumcount().to_numpy()
    top10, top20 = d[rank < k1], d[rank < k2]
    p10 = top10.groupby(["t", "rep"])["y"].mean().mean()
    rec20 = top20["y"].sum() / max(d["y"].sum(), 1)
    nt = d["t"].nunique()
    cap = top10["yval"].sum() / 1e5 / nt
    return dict(precision_at_10=float(p10), recall_at_20=float(rec20), captured_value_lakh=float(cap),
                hits_top10=int(top10["y"].sum()), lists=int(top10.groupby(["t", "rep"]).ngroups))


def _calibration(p, y, nb=10):
    order = np.argsort(p, kind="mergesort")
    bins = np.array_split(order, nb)
    rows = [dict(p_pred=float(p[b].mean()), p_obs=float(y[b].mean()), n=int(len(b))) for b in bins]
    err = float(np.mean([abs(r["p_pred"] - r["p_obs"]) for r in rows]) * 100)
    return err, rows


def backtest(cube, det, org):
    A = cube.A
    tr = det.rows(TRAIN_T)
    # --- baseline 1: popularity (segment x category purchase rate in the training window)
    glob = tr.groupby("c")["y"].mean().reindex(range(NC)).fillna(0).to_numpy()
    g = tr.groupby(["seg", "c"])["y"].agg(["sum", "count"])
    POP = np.tile(glob, (len(G.SEGMENTS), 1))
    for (s, c), r in g.iterrows():
        POP[s, c] = (r["sum"] + 5 * glob[c]) / (r["count"] + 5)
    # --- baseline 2: co-purchase rules  conf(c' -> c) = P(buy c in 3m | bought c' in last 6m)
    cnt, pos = np.zeros((NC, NC)), np.zeros((NC, NC))
    for t in TRAIN_T:
        df, ex = det.snaps[t]
        R6 = (W(cube.CQ, t - 5, t) > 0).astype(float)
        E = (~ex["b12"]).astype(float)
        Y = np.zeros((A, NC))
        Y[df["a"], df["c"]] = df["y"]
        cnt += R6.T @ E
        pos += R6.T @ (E * Y)
    CONF = (pos + 20 * glob[None]) / (cnt + 20)

    def co_matrix(t):
        R6 = W(cube.CQ, t - 5, t) > 0
        S = np.where(R6[:, :, None], CONF[None], 0).max(1)
        S[~R6.any(1)] = glob
        return S

    def pop_matrix():
        return POP[cube.seg]

    # --- gap isotonic g(): raw noisy-OR of calibrated per-category P -> observed solution hit (tune window)
    tune_gaps = []
    for t in TUNE_T:
        df, ex = det.snaps[t]
        tune_gaps.append(gap_table(cube, t, ex, {"model": det.prob_matrix(t)}))
    tg = pd.concat(tune_gaps, ignore_index=True)
    g_iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(tg["raw_model"], tg["hit"])

    # --- test window
    rows, gaps = [], []
    for t in TEST_T:
        df, ex = det.snaps[t]
        d = df[["a", "c", "t", "y", "yval"]].copy()
        d["raw_model"] = det.raw(df)
        d["p_model"] = det.iso.predict(d["raw_model"])
        Pp, Pc = pop_matrix(), co_matrix(t)
        d["p_pop"] = Pp[d["a"], d["c"]]
        d["p_co"] = Pc[d["a"], d["c"]]
        d["rep"] = org.route[d["a"].to_numpy(), G.CAT_DIV[d["c"].to_numpy()]]
        d["tie"] = ex["acc12"][d["a"]]
        rows.append(d)
        Pm = np.zeros((A, NC))
        Pm[d["a"], d["c"]] = d["p_model"]
        gt = gap_table(cube, t, ex, {"model": Pm, "pop": Pp, "co": Pc})
        pdiv = org.primary_div(ex["d12"])
        gt["rep"] = org.route[gt["a"].to_numpy(), pdiv[gt["a"].to_numpy()]]
        gt["t"] = t
        gt["tie"] = ex["acc12"][gt["a"]]
        gaps.append(gt)
    te = pd.concat(rows, ignore_index=True)
    gp = pd.concat(gaps, ignore_index=True)
    gp["p_model"] = g_iso.predict(gp["raw_model"])

    def sol_hit(score):
        x = gp.sort_values(["t", "rep", score, "tie", "a", "recipe"], ascending=[True, True, False, False, True, True])
        top = x[x.groupby(["t", "rep"]).cumcount() < 10]
        return float(top["hit"].mean())

    out = {}
    for name, sc, pc in (("model", "raw_model", "p_model"), ("popularity", "p_pop", "p_pop"),
                         ("co_purchase", "p_co", "p_co")):
        lm = _list_metrics(te, sc, "tie")
        err, bins = _calibration(te[pc].to_numpy(), te["y"].to_numpy())
        gscore = {"model": "raw_model", "popularity": "raw_pop", "co_purchase": "raw_co"}[name]
        out[name] = dict(precision_at_10=lm["precision_at_10"], recall_at_20=lm["recall_at_20"],
                         solution_hit=sol_hit(gscore), calibration_error_pts=err,
                         captured_value_lakh=lm["captured_value_lakh"], auc=float(roc_auc_score(te["y"], te[pc])),
                         bins=bins)
    gerr, gbins = _calibration(gp["p_model"].to_numpy(), gp["hit"].to_numpy())
    full = te[te["t"] < 33]
    err_full, _ = _calibration(full["p_model"].to_numpy(), full["y"].to_numpy())
    cal_rows = det.rows(CAL_T)
    base_by_t = {int(k): float(v) for k, v in te.groupby("t")["y"].mean().items()}
    pred_by_t = {int(k): float(v) for k, v in te.groupby("t")["p_model"].mean().items()}
    total_xsell = te["yval"].sum() / 1e5 / len(TEST_T)
    info = dict(n_train_rows=det.n_train, n_es_rows=det.n_es, n_cal_rows=det.n_cal, n_test_rows=int(len(te)),
                base_rate_test=float(te["y"].mean()), base_rate_train=det.base_train,
                n_test_gaps=int(len(gp)), solution_hit_all_flagged=float(gp["hit"].mean()),
                gap_calibration_error_pts=gerr, total_xsell_value_lakh_per_snapshot=float(total_xsell),
                best_iteration=det.best_iter, reps_with_lists=int(te.groupby("t")["rep"].nunique().mean()),
                n_tune_gaps=int(len(tg)), calibration_error_complete_labels_pts=err_full,
                base_rate_calibration_window=float(cal_rows["y"].mean()), base_rate_by_test_snapshot=base_by_t,
                mean_pred_by_test_snapshot=pred_by_t)
    return dict(metrics=out, info=info, POP=POP, CONF=CONF, glob=glob, g_iso=g_iso, co_matrix=co_matrix)


# ==========================================================================
# 7. LIVE RUN (today): detectors -> EV -> route -> lists -> simulated workflow
# ==========================================================================
class Facts:
    """Deterministic account facts used by the reason templates."""

    def __init__(self, D, cube):
        tx, sg = D["tx"], D["signals"]
        t12 = tx[tx["month"] >= LIVE_T - 11]
        agg = t12.groupby(["account_idx", "month", "category"], as_index=False).agg(qty=("qty", "sum"),
                                                                                  value=("value", "sum"))
        self.lines = {a: g for a, g in agg.groupby("account_idx")}
        self.sig = {a: g for a, g in sg.groupby("account_idx")}
        self.cube = cube

    def biggest(self, a, cats):
        g = self.lines.get(a)
        if g is None:
            return None
        g = g[g["category"].isin([G.CAT_IDS[c] for c in cats])]
        if g.empty:
            return None
        r = g.sort_values(["qty", "value", "month"], ascending=False).iloc[0]
        return r

    def signals(self, a, types, since_month):
        g = self.sig.get(a)
        if g is None:
            return g
        g = g[g["type"].isin(types) & (g["month"] >= since_month)]
        return g.sort_values(["month", "day"]) if not g.empty else None


def _sig_date(r):
    return fmt_date(mdate(int(r["month"]), int(r["day"])))


def reason_text(group, a, cats, ctx, otype, recipe=None):
    cube, facts, ex = ctx["cube"], ctx["facts"], ctx["ex"]
    t = LIVE_T
    c0 = cats[0]
    cname = G.CAT[G.CAT_IDS[c0]]
    if group == "tender":
        s = facts.signals(a, ["tender"], t - 2)
        if s is None:
            return None
        if recipe is not None:
            m = s[s["recipe"] == G.RECIPE_IDS[recipe]]
            s = m if not m.empty else s
        r = s.iloc[-1]
        return f"{r['text']} ({_sig_date(r)})"
    if group == "quote":
        s = facts.signals(a, ["quote_request"], t - 2)
        if s is None:
            return None
        m = s[s["category"].isin([G.CAT_IDS[c] for c in cats])]
        if not m.empty:
            return f"{m.iloc[-1]['text']} ({_sig_date(m.iloc[-1])})"
        return f"Active buying intent: {s.iloc[-1]['text'][0].lower()}{s.iloc[-1]['text'][1:]} ({_sig_date(s.iloc[-1])})"
    if group == "new_site":
        s = facts.signals(a, ["new_site"], t - 2)
        return None if s is None else f"{s.iloc[-1]['text']} ({_sig_date(s.iloc[-1])})"
    if group == "support":
        s = facts.signals(a, ["support_ticket"], t - 2)
        if s is None:
            return None
        n = len(s)
        return f"{s.iloc[-1]['text']} ({_sig_date(s.iloc[-1])}){'' if n == 1 else f'; {n} ticket signals in 3 months'}"
    if group == "turnover":
        b = int(cube.TB[a, t - 1])
        return f"E-invoice turnover up {G.BAND_TXT[b]} YoY (latest GST filings)" if b >= 2 else None
    if group == "recipe":
        b12 = ex["b12"]
        if otype == "solution":
            roles = ROLES[recipe]
            core = [ro for ro in roles if ro["core"]]
            owned = [ro for ro in core if b12[a, ro["cats"]].any()]
            parts = []
            for ro in owned:
                r = facts.biggest(a, ro["cats"])
                if r is not None:
                    parts.append(f"{G.qlabel(r['category'], r['qty'])} ({G.month_name(int(r['month']))})")
            rn = G.RECIPES[recipe]["name"]
            return f"Already buys {len(owned)} of {len(core)} core {rn} pieces from CNL: " + ", ".join(parts)
        # next product / attach: best recipe containing c with partial coverage
        cov = ex["cov"][a]
        rs = [ri for ri in range(NR) if CR[c0, ri]]
        if not rs:
            return None
        ri = max(rs, key=lambda x: (cov[x], -x))
        rel = [c for c in range(NC) if CR[c, ri] and c != c0]
        r = facts.biggest(a, rel)
        if r is None:
            return None
        return (f"Bought {G.qlabel(r['category'], r['qty'])} in {G.month_name(int(r['month']))}; "
                f"{cname['short']} is part of the same {G.RECIPES[ri]['name']} bundle")
    if group == "install_base":
        ibs = ex["ibs"]
        if c0 == AMC or AMC in cats:
            unc, w3, out = int(ibs["unc"][a]), int(ibs["w3_noamc"][a]), int(ibs["out_noamc"][a])
            if unc <= 0:
                return None
            r = facts.biggest(a, [c for c in range(NC) if AMC_DEVICE[c]])
            big = f", incl. {G.qlabel(r['category'], r['qty'])} bought {G.month_name(int(r['month']))}" if r is not None else ""
            extra = []
            if w3 > 0:
                extra.append(f"{w3} leave warranty in the next 90 days")
            if out > 0:
                extra.append(f"{out} already out of warranty")
            tail = ("; " + ", ".join(extra)) if extra else " (OEM warranty only)"
            return f"No AMC on {unc} CNL-sold devices{big}{tail}"
        if c0 == MON or MON in cats:
            n = int(ibs["cam_nomon"][a])
            return f"{n} IP cameras installed with no monitoring subscription" if n > 0 else None
        n = int(ex["oldc"][a, c0])
        return f"{n} {cname['short']} in the install base are over 3.5 years old" if n > 0 else None
    if group == "spend":
        s = ex["acc12"][a] / 1e5
        k = int((ex["d12"][a] > 0).sum())
        return f"₹{s:,.1f} lakh bought from CNL in the last 12 months across {k} division{'s' if k != 1 else ''}"
    if group == "division" and otype == "solution":
        ds = sorted({int(G.CAT_DIV[c]) for c in cats})
        act = [(G.DIVISIONS[d]["name"], ex["d12"][a, d] / 1e5) for d in ds if ex["d12"][a, d] > 0]
        if not act:
            return None
        return ("Already buys from CNL in " + ", ".join(f"{n} (₹{v:,.1f} lakh)" for n, v in act)
                + " over the last 12 months")
    if group == "division":
        d = G.CAT_DIV[c0]
        v = ex["d12"][a, d] / 1e5
        if v > 0:
            return f"Already an active {G.DIVISIONS[d]['name']} buyer (₹{v:,.1f} lakh in 12 months)"
        last = int(cube.LD[a, d, t - 1])
        return f"Bought from {G.DIVISIONS[d]['name']} before (last in {G.month_name(last)})" if last > 0 else None
    if group == "history":
        last = int(cube.L[a, c0, t - 1])
        return (f"Bought {cname['short']} before (last in {G.month_name(last)}); nothing in the last 12 months"
                if last > 0 else None)
    if group == "peer":
        segi = cube.seg[a]
        pct = 100 * ex["b12"][cube.seg == segi][:, c0].mean()
        return f"{pct:.0f}% of {G.SEG_LABEL[G.SEGMENTS[segi]].lower()}s bought {cname['short']} in the last 12 months"
    return None


PRIOR_GROUPS = {"peer"}          # category / segment / region base rates: treated as part of the prior


def shap_reasons(contrib_rows, a, cats, ctx, otype, recipe=None, k=3):
    """Top-k positive TreeSHAP contributions, summed per driver group over the rows involved
    (one row per missing category for a solution gap), mapped to deterministic fact templates.
    Base-rate groups are folded into the prior (like the SHAP bias term) and only used as a
    fallback when fewer than two account-specific drivers are positive."""
    v = contrib_rows[:, :-1].sum(0)
    gc = {g: float(v[GROUP_COLS[g]].sum()) for g in GROUPS}
    spec = [g for g in GROUPS if g not in PRIOR_GROUPS]
    pos_total = sum(gc[g] for g in spec if gc[g] > 0) or 1.0
    out = []
    for g in sorted(spec, key=lambda x: -gc[x]):
        if gc[g] <= 0 or len(out) >= k:
            break
        txt = reason_text(g, a, cats, ctx, otype, recipe)
        if txt:
            out.append(dict(text=txt, contribution=round(gc[g] / pos_total, 2), driver=g))
    if len(out) < 2:
        txt = reason_text("peer", a, cats, ctx, otype, recipe)
        if txt:
            out.append(dict(text=txt, contribution=0.0, driver="prior"))
    return out


class LazyContrib:
    """TreeSHAP rows computed on demand: only the opportunities reps actually see need reasons, so the nightly
    run does not explain every scored row. Each row's contributions are the same as in a full batch."""

    def __init__(self, det, df):
        self.det, self.df, self.cache = det, df, {}

    def __getitem__(self, rows):
        rows = [int(r) for r in rows]
        need = sorted({r for r in rows if r not in self.cache})
        if need:
            for r, v in zip(need, self.det.contrib(self.df.iloc[need])):
                self.cache[r] = v
        return np.stack([self.cache[r] for r in rows])


LOST_REASONS = ["Price: competitor quoted ~4% lower", "Customer bought OEM-direct", "Project deferred by end customer",
                "Spec mismatch on delivery timeline"]
NOTNOW_REASONS = ["Budget frozen until April (FY27)", "End customer re-tendering", "Waiting for site readiness",
                  "Already in talks with incumbent supplier"]


def live_run(D, cube, det, org, bt, uni):
    acc = D["accounts"]
    A = cube.A
    t = LIVE_T
    df, ex = snapshot(cube, t, label=False)
    raw = det.raw(df)
    p = det.iso.predict(raw)
    contrib = LazyContrib(det, df)
    P = np.zeros((A, NC))
    P[df["a"], df["c"]] = p
    rowid = np.full((A, NC), -1)
    rowid[df["a"], df["c"]] = np.arange(len(df))
    facts = Facts(D, cube)
    ctx = dict(cube=cube, facts=facts, ex=ex)
    ibs = ex["ibs"]
    q12, acc12, d12 = ex["q12"], ex["acc12"], ex["d12"]
    pdiv = org.primary_div(d12)
    g_iso = bt["g_iso"]
    # typical order quantity per segment x category (CNL lines, all history)
    tx = D["tx"]
    seg_of = acc.set_index("idx")["segment"]
    base = tx[tx["kind"] != "renewal"].assign(seg=lambda x: seg_of.reindex(x["account_idx"]).to_numpy())
    med_q = base.groupby(["seg", "category"])["qty"].median()
    med_all = base.groupby("category")["qty"].median()
    seg_med = pd.Series(acc12).groupby(cube.seg).apply(lambda s: np.median(s[s > 0]) if (s > 0).any() else 1.0)
    size_f = np.clip(acc12 / np.maximum(seg_med.reindex(cube.seg).to_numpy(), 1.0), 0.3, 4.0) ** 0.5

    def typical_qty(a, c):
        cid = G.CAT_IDS[c]
        q = med_q.get((G.SEGMENTS[cube.seg[a]], cid), med_all.get(cid, 1.0))
        return max(1, int(round(q * size_f[a])))

    rq = uni["records"]
    review_accts = set(rq.loc[rq["method"] == "review", "true_account_idx"].tolist())
    cands = []

    qmax = cube.Q[:, :, t - 12:t].max(2)
    # ---------------- Detector B: solution gaps ----------------
    for ri, roles in enumerate(ROLES):
        flag = np.nonzero((ex["cov"][:, ri] >= 0.4) & (ex["cov"][:, ri] < 1))[0]
        core = [ro for ro in roles if ro["core"]]
        for a in flag:
            a = int(a)
            covd = [ro for ro in core if q12[a, ro["cats"]].sum() > 0]
            miss = [ro for ro in core if q12[a, ro["cats"]].sum() == 0]
            # project scale k: largest single-month order of each core role already bought (a project-size
            # proxy), divided by the recipe's per-unit quantity; smallest across roles, capped at 20
            ratios = [qmax[a, ro["cats"]].max() / ro["qty"] for ro in covd if ro["qty"] != "devices"]
            k = int(np.clip(np.floor(min(ratios)), 1, 20)) if ratios else 1
            dev_owned = int(sum(q12[a, c] for ro in covd if ro["qty"] != "devices" for c in ro["cats"] if AMC_DEVICE[c]))
            dev_new = int(sum(ro["qty"] * k for ro in roles if ro["qty"] != "devices" and AMC_DEVICE[ro["cats"][0]]))

            def role_line(ro):
                c = ro["cats"][0]
                q = (dev_owned if dev_owned > 0 else dev_new) if ro["qty"] == "devices" else ro["qty"] * k
                return dict(item=G.CAT[G.CAT_IDS[c]]["name"], category=G.CAT_IDS[c], qty=int(q),
                            unit_price=int(UNIT_PRICE[c]), division=G.DIV_IDS[G.CAT_DIV[c]])

            bom = [role_line(ro) for ro in miss]
            addons = [role_line(ro) for ro in roles if not ro["core"] and q12[a, ro["cats"]].sum() == 0]
            p_roles = [max(P[a, c] for c in ro["cats"]) for ro in miss]
            rawp = 1 - float(np.prod([1 - x for x in p_roles]))
            value = sum(b["qty"] * b["unit_price"] for b in bom) / 1e5
            margin = sum(b["qty"] * b["unit_price"] * MARGIN[G.CAT_IDX[b["category"]]] for b in bom) / 1e5
            best_c = [max(ro["cats"], key=lambda c: P[a, c]) for ro in miss]
            cands.append(dict(type="solution", a=a, recipe=ri, cats=best_c, p=float(g_iso.predict([rawp])[0]),
                              p_raw=rawp, p_roles=[round(float(x), 3) for x in p_roles], value=value,
                              margin=margin, bom=bom, addons=addons, k=k, coverage=float(ex["cov"][a, ri])))
    # ---------------- Detector C: renewals / annuity ----------------
    ct = D["contracts"].copy()
    ct["end_date"] = [mdate(int(m), int(d)) for m, d in zip(ct["end_month"], ct["start_day"])]
    hist = ct[(ct["end_month"] >= 13) & (ct["end_month"] <= 35)]
    starts = set(zip(ct["account_idx"], ct["category"], ct["start_month"]))
    hist = hist.assign(renewed=[(a, c, e) in starts for a, c, e in zip(hist["account_idx"], hist["category"], hist["end_month"])])
    renew_rate = hist.groupby("category")["renewed"].mean().to_dict()
    hist_by = {k: g for k, g in hist.groupby(["account_idx", "category"])}
    due = ct[(ct["end_date"] > TODAY) & (ct["end_date"] <= TODAY + pd.Timedelta(days=90)) & (ct["start_month"] <= t)]
    for r in due.itertuples():
        c = G.CAT_IDX[r.category]
        prev = hist_by.get((r.account_idx, r.category), hist.iloc[0:0])
        cands.append(dict(type="renewal", sub="contract", a=int(r.account_idx), recipe=None, cats=[c],
                          p=float(renew_rate.get(r.category, 0.7)), value=r.qty * UNIT_PRICE[c] / 1e5,
                          margin=r.qty * UNIT_PRICE[c] * MARGIN[c] / 1e5, qty=int(r.qty), end_date=r.end_date,
                          prev_renewals=int(prev["renewed"].sum()), prev_n=int(len(prev)),
                          bom=[dict(item=G.CAT[r.category]["name"] + " renewal", category=r.category, qty=int(r.qty),
                                    unit_price=int(UNIT_PRICE[c]), division="sws")]))
    # empirical attach rates (history) for accounts where detector A has no row
    att, mon_att = [], []
    for tt in range(18, 34):
        st = cube.ib_state(tt)
        nxt = W(cube.CQ, tt + 1, tt + 3)
        m1 = st["unc"] >= 10
        m1 = (st["out_noamc"] + st["w3_noamc"]) >= 10
        att.append((nxt[m1, AMC] > 0).mean())
        m2 = st["cam_nomon"] >= 16
        mon_att.append((nxt[m2, MON] > 0).mean() if m2.any() else 0)
    amc_rate, mon_rate = float(np.mean(att)), float(np.mean(mon_att))
    attach_q = ibs["out_noamc"] + ibs["w3_noamc"]     # out of warranty, or leaving it within ~90 days, no AMC
    for a in range(A):
        if attach_q[a] >= 10:
            n = int(attach_q[a])
            pa = P[a, AMC] if rowid[a, AMC] >= 0 else amc_rate
            cands.append(dict(type="renewal", sub="amc_attach", a=a, recipe=None, cats=[AMC], p=float(pa),
                              value=n * UNIT_PRICE[AMC] / 1e5, margin=n * UNIT_PRICE[AMC] * MARGIN[AMC] / 1e5, qty=n,
                              bom=[dict(item=G.CAT["amc"]["name"], category="amc", qty=n,
                                        unit_price=int(UNIT_PRICE[AMC]), division="sws")]))
        if ibs["cam_nomon"][a] >= 16:
            n = int(ibs["cam_nomon"][a])
            pm = P[a, MON] if rowid[a, MON] >= 0 else mon_rate
            cands.append(dict(type="renewal", sub="monitoring_attach", a=a, recipe=None, cats=[MON], p=float(pm),
                              value=n * UNIT_PRICE[MON] / 1e5, margin=n * UNIT_PRICE[MON] * MARGIN[MON] / 1e5, qty=n,
                              bom=[dict(item=G.CAT["monitoring"]["name"], category="monitoring", qty=n,
                                        unit_price=int(UNIT_PRICE[MON]), division="sws")]))
    # ---------------- Detector A: next product ----------------
    elig_rows = np.nonzero(p >= P_MIN)[0]
    for i in elig_rows:
        a, c = int(df["a"].iat[i]), int(df["c"].iat[i])
        q = int(attach_q[a]) if c == AMC and attach_q[a] > 0 else (
            int(ibs["cam_nomon"][a]) if c == MON and ibs["cam_nomon"][a] > 0 else typical_qty(a, c))
        cands.append(dict(type="next_product", a=a, recipe=None, cats=[c], p=float(p[i]), qty=q,
                          value=q * UNIT_PRICE[c] / 1e5, margin=q * UNIT_PRICE[c] * MARGIN[c] / 1e5,
                          bom=[dict(item=G.CAT[G.CAT_IDS[c]]["name"], category=G.CAT_IDS[c], qty=q,
                                    unit_price=int(UNIT_PRICE[c]), division=G.DIV_IDS[G.CAT_DIV[c]])]))

    # ---------------- ids, simulated prior "Not now", fit, EV ----------------
    order = {"solution": 0, "renewal": 1, "next_product": 2}
    cands.sort(key=lambda x: (x["a"], order[x["type"]], x.get("recipe") if x.get("recipe") is not None else -1,
                              x.get("sub", ""), x["cats"]))
    rng = np.random.default_rng([G.SEED, 99])
    for j, cd in enumerate(cands):
        cd["id"] = f"OP-{j + 1:05d}"
        cd["not_now"] = None
        if rng.random() < 0.04 and cd["a"] != 0:
            cd["not_now"] = dict(day=TODAY - pd.Timedelta(days=int(rng.integers(5, 56))),
                                 reason=NOTNOW_REASONS[int(rng.integers(len(NOTNOW_REASONS)))])
        fit = 1.0
        if org.partner[cd["a"]] >= 0:
            fit *= 0.85
        if cd["a"] in review_accts:
            fit *= 0.9
        if cd["not_now"] is not None:
            fit *= 0.3
        cd["fit"] = fit
        cd["ev"] = cd["p"] * cd["margin"] * fit

    # ---------------- overlap handling ----------------
    by_acc = defaultdict(list)
    for cd in cands:
        by_acc[cd["a"]].append(cd)
    final, merges = [], []
    for a in sorted(by_acc):
        cl = by_acc[a]
        sols = sorted([x for x in cl if x["type"] == "solution"], key=lambda x: (-x["ev"], x["id"]))
        kept, used = [], set()
        for s in sols:
            if not kept or not (set(s["cats"]) & used):
                kept.append(s)
                used |= set(s["cats"])
            if len(kept) == 2:
                break
        absorbed = set()
        for s in kept:
            s["merged"] = []
            scats = set(s["cats"])
            for x in cl:
                if x["type"] == "next_product" and x["cats"][0] in scats:
                    s["merged"].append(x)
                    absorbed.add(x["id"])
                elif x["type"] == "renewal" and x.get("sub") in ("amc_attach", "monitoring_attach") and x["cats"][0] in scats:
                    s["merged"].append(x)
                    absorbed.add(x["id"])
        attach_cats = {x["cats"][0] for x in cl if x["type"] == "renewal" and x["id"] not in absorbed}
        for x in cl:
            if x["type"] == "solution":
                if x in kept:
                    final.append(x)
                continue
            if x["id"] in absorbed:
                continue
            if x["type"] == "next_product" and x["cats"][0] in attach_cats:
                continue
            final.append(x)
    final = [x for x in final if x["p"] >= P_MIN and x["ev"] >= EV_MIN]

    # ---------------- routing ----------------
    for x in final:
        a = x["a"]
        if x["type"] == "solution":
            owner = int(org.route[a, pdiv[a]])
            cos = sorted({int(org.route[a, G.CAT_DIV[c]]) for c in x["cats"]} - {owner})
        elif x["type"] == "renewal":
            owner, cos = int(org.route[a, SWS]), []
        else:
            owner, cos = int(org.route[a, G.CAT_DIV[x["cats"][0]]]), []
        x["owner"], x["co"] = owner, cos
    lists = defaultdict(list)
    for x in sorted(final, key=lambda x: (-x["ev"], x["id"])):
        if len(lists[x["owner"]]) < CAP_PER_REP:
            lists[x["owner"]].append(x)
    for x in final:
        if x["type"] == "solution" and x.get("merged"):
            x["merge_ids"] = [m["id"] for m in x["merged"] if m["p"] >= P_MIN]
    return dict(df=df, ex=ex, P=P, rowid=rowid, contrib=contrib, raw=raw, cands=cands, final=final, lists=lists,
                ctx=ctx, renew_rate=renew_rate, amc_rate=amc_rate, mon_rate=mon_rate, pdiv=pdiv)


def build_reasons(x, live):
    a, ctx = x["a"], live["ctx"]
    rowid, contrib = live["rowid"], live["contrib"]
    if x["type"] in ("solution", "next_product") or (x["type"] == "renewal" and x.get("sub") != "contract"
                                                     and rowid[a, x["cats"][0]] >= 0):
        rows = [rowid[a, c] for c in x["cats"] if rowid[a, c] >= 0]
        if rows:
            return shap_reasons(contrib[rows], a, x["cats"], ctx, x["type"], x.get("recipe"))
    c = x["cats"][0]
    cat = G.CAT[G.CAT_IDS[c]]
    out = []
    if x.get("sub") == "contract":
        out.append(dict(text=f"{cat['name']} contract for {x['qty']} {cat['unit'].split('/')[0]} ends "
                             f"{fmt_date(x['end_date'])}", contribution=0.5, driver="contract"))
        if x["prev_n"] > 0:
            out.append(dict(text=f"Renewed {x['prev_renewals']} of {x['prev_n']} earlier {cat['short']} contracts with CNL",
                            contribution=0.3, driver="history"))
        else:
            out.append(dict(text=f"{100 * live['renew_rate'].get(G.CAT_IDS[c], 0.7):.0f}% of CNL {cat['short']} "
                                 f"contracts renew on time", contribution=0.3, driver="peer"))
    else:
        txt = reason_text("install_base", a, [c], ctx, x["type"])
        if txt:
            out.append(dict(text=txt, contribution=0.6, driver="install_base"))
    for g in ("support", "spend"):
        if len(out) >= 3:
            break
        txt = reason_text(g, a, [c], ctx, x["type"])
        if txt:
            out.append(dict(text=txt, contribution=0.2, driver=g))
    return out


def simulate_workflow(live, org, D):
    """Plausible workflow state as of today for every listed opportunity (deterministic)."""
    sg = D["signals"]
    recent = sg[(sg["month"] >= LIVE_T - 1) & sg["type"].isin(["tender", "quote_request", "new_site"])]
    rec_day = {}
    for r in recent.itertuples():
        d = mdate(int(r.month), int(r.day))
        if TODAY - d <= pd.Timedelta(days=10):
            rec_day[r.account_idx] = max(rec_day.get(r.account_idx, d), d)
    rng = np.random.default_rng([G.SEED, 2026])
    listed = sorted({x["id"]: x for lst in live["lists"].values() for x in lst}.values(), key=lambda x: x["id"])
    for x in listed:
        a = x["a"]
        if a in rec_day:
            created = min(TODAY, rec_day[a] + pd.Timedelta(days=1))
        elif x["not_now"] is not None:
            created = x["not_now"]["day"] - pd.Timedelta(days=int(rng.integers(2, 8)))
        else:
            created = TODAY - pd.Timedelta(days=int(min(30, rng.geometric(0.12) - 1)))
        age = (TODAY - created).days
        owner = x["owner"]
        oname = org.rep_names[owner]
        head = org.head_of_region[org.rep_region[owner]]
        h = []
        tlabel = {"solution": "solution gap", "next_product": "next product", "renewal": "renewal/annuity"}[x["type"]]
        h.append(dict(day=str(created.date()), event=f"Raised by SANGAM Detect ({tlabel}; P(win) {x['p']:.0%}, "
                                                     f"EV ₹{x['ev']:.2f} lakh)", by="SANGAM"))
        route_txt = f"Routed to {oname}"
        if x["co"]:
            route_txt += " with co-owner" + ("s " if len(x["co"]) > 1 else " ") + ", ".join(org.rep_names[c] for c in x["co"])
            route_txt += " (credit 60/40)"
        if org.partner[a] >= 0:
            route_txt += f"; partner-served: via {D['accounts'].at[org.partner[a], 'name']}, no direct pitch"
        h.append(dict(day=str(created.date()), event=route_txt, by="SANGAM"))
        for mid in x.get("merge_ids", [])[:2]:
            mm = next(m for m in x["merged"] if m["id"] == mid)
            h.append(dict(day=str(created.date()),
                          event=f"Merged overlapping {mid} ({G.CAT[G.CAT_IDS[mm['cats'][0]]]['short']}, "
                                f"{G.DIV_NAME[G.DIV_IDS[G.CAT_DIV[mm['cats'][0]]]]}) - same account x recipe within 90 days",
                          by="SANGAM"))
        status, sla_state, due = "new", "ok", created + pd.Timedelta(days=2)

        def ev(days, text, by):
            d = min(TODAY, created + pd.Timedelta(days=int(days)))
            h.append(dict(day=str(d.date()), event=text, by=by))
            return d

        if x["not_now"] is not None and x["not_now"]["day"] > created:
            ev(1, "Accepted", oname)
            nd = x["not_now"]["day"]
            revisit = nd + pd.Timedelta(days=60)
            h.append(dict(day=str(nd.date()), event=f"Not now: {x['not_now']['reason']}; revisit {revisit.date()}",
                          by=oname))
            status, due = "not_now", revisit
        elif age <= 0:
            pass
        elif age <= 2:
            if rng.random() < 0.5:
                ev(age, "Accepted", oname)
                status, due = "accepted", TODAY + pd.Timedelta(days=7)
        else:
            u = rng.random()
            if u < 0.18:                                 # nobody acted: clock runs
                ev(2, "Reminder sent: no action in 48h", "SANGAM")
                status, sla_state, due = "new", "reminder", created + pd.Timedelta(days=5)
                if age >= 5:
                    ev(5, f"Escalated to {head} (5 days, no action)", "SANGAM")
                    status, sla_state, due = "escalated", "escalated", created + pd.Timedelta(days=10)
                if age >= 10:
                    new_owner = org.twin[owner]
                    ev(10, f"Reassigned from {oname} to {org.rep_names[new_owner]} (10 days, no action)", "SANGAM")
                    x["reassigned_from"] = oname
                    x["owner"] = new_owner
                    status, sla_state = "reassigned", "reassigned"
                    due = created + pd.Timedelta(days=12)
            else:
                d1 = ev(int(rng.integers(1, 3)), "Accepted", oname)
                status, due = "accepted", d1 + pd.Timedelta(days=7)
                if u >= 0.45 and age >= 4:
                    d2 = ev((d1 - created).days + int(rng.integers(1, 4)),
                            f"Quote sent: ₹{x['value']:,.2f} lakh", oname)
                    status, due = "quoted", d2 + pd.Timedelta(days=10)
                    if u >= 0.80 and age >= 8:
                        d3 = ev((d2 - created).days + int(rng.integers(2, 6)), "", oname)
                        h.pop()
                        if u < 0.88:
                            h.append(dict(day=str(d3.date()), event=f"Won: PO received for ₹{x['value']:,.2f} lakh", by=oname))
                            status, due = "won", None
                        elif u < 0.95:
                            h.append(dict(day=str(d3.date()), event=f"Lost: {LOST_REASONS[int(rng.integers(len(LOST_REASONS)))]}",
                                          by=oname))
                            status, due = "lost", None
                        else:
                            revisit = d3 + pd.Timedelta(days=60)
                            h.append(dict(day=str(d3.date()),
                                          event=f"Not now: {NOTNOW_REASONS[int(rng.integers(len(NOTNOW_REASONS)))]}; "
                                                f"revisit {revisit.date()}", by=oname))
                            status, due = "not_now", revisit
        x["created"], x["age"], x["status"] = created, age, status
        x["sla"] = dict(state=sla_state, due=(str(due.date()) if due is not None else None))
        x["history"] = h
    # rebuild per-owner lists after reassignment; keep the 10-per-rep cap (a reassigned item is kept,
    # the owner's lowest-EV item drops off today's list instead)
    lists = defaultdict(list)
    for x in sorted(listed, key=lambda x: (0 if x.get("reassigned_from") else 1, -x["ev"], x["id"])):
        if len(lists[x["owner"]]) < CAP_PER_REP:
            lists[x["owner"]].append(x)
    for o in lists:
        lists[o].sort(key=lambda x: (-x["ev"], x["id"]))
    live["lists"] = lists
    live["listed"] = sorted([x for lst in lists.values() for x in lst], key=lambda x: x["id"])
    return live
