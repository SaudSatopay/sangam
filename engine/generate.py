# -*- coding: utf-8 -*-
"""
SANGAM synthetic data generator.   *** ALL DATA PRODUCED HERE IS SYNTHETIC ***

A latent-process world for a fictitious Indian B2B IT distributor:

  accounts (segment, size, latent solution needs, per-division relationships)
    -> project intents (rate rises with a latent growth state)
         -> noisy business signals 0-2 months ahead (tender won, quote request,
            new site / hiring, e-invoice turnover bump)  [some projects silent]
         -> component purchases spread over 1-4 months; each component is bought
            from CNL or leaks to a competitor (the wallet-share gap)
    + baseline replenishment, exploratory one-offs, refresh of old install base
    + warranty expiry -> AMC attach (sometimes) and support tickets
    + annual renewal of recurring lines (AMC, monitoring SaaS, licences, endpoint)
    + decoy signals that have no project behind them.

Company and person names are assembled from word lists and are fictitious.
GSTINs/PANs are format-valid (incl. the GSTIN check character) but synthetic.
The generator was set once for realism; it is not tuned to flatter metrics.
"""
from __future__ import annotations

import calendar
import os
from collections import defaultdict

import numpy as np
import pandas as pd

SEED = 42
N_MONTHS = 36                 # month 1 = Jan 2024 ... month 36 = Dec 2026
TODAY = "2026-12-08"
TODAY_MONTH = 36
TODAY_DAY = 8                 # month 36 only contains events up to 8 Dec 2026

MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def month_year(m):
    return 2024 + (m - 1) // 12, (m - 1) % 12 + 1


def month_str(m):
    y, mo = month_year(m)
    return f"{y}-{mo:02d}"


def month_name(m):
    y, mo = month_year(m)
    return f"{MONTH_ABBR[mo - 1]} {y}"


def days_in_month(m):
    y, mo = month_year(m)
    return calendar.monthrange(y, mo)[1]


def date_str(m, d):
    y, mo = month_year(m)
    d = max(1, min(int(d), calendar.monthrange(y, mo)[1]))
    return f"{y}-{mo:02d}-{d:02d}"


# --------------------------------------------------------------------------
# Catalogue
# --------------------------------------------------------------------------
DIVISIONS = [
    {"id": "eit", "name": "Enterprise IT"},
    {"id": "net", "name": "Networking"},
    {"id": "sur", "name": "Surveillance"},
    {"id": "dcp", "name": "Data Centre & Power"},
    {"id": "sws", "name": "Software & Services"},
]
DIV_IDS = [d["id"] for d in DIVISIONS]
DIV_IDX = {d: i for i, d in enumerate(DIV_IDS)}
DIV_NAME = {d["id"]: d["name"] for d in DIVISIONS}
ND = len(DIV_IDS)


def _cat(id_, name, div, margin, unit_price, unit="units", kind="hw", warranty=0,
         amc_device=False, recurring=False, short=None, qlabel=None):
    return dict(id=id_, name=name, division=div, margin_pct=margin, unit_price=unit_price,
                unit=unit, kind=kind, warranty=warranty, amc_device=amc_device,
                recurring=recurring, short=short or name.lower(),
                qlabel=qlabel or ("{q} " + (short or name.lower())))


CATEGORIES = [
    _cat("laptop", "Laptops", "eit", 5.0, 55000, warranty=12, amc_device=True, short="laptops"),
    _cat("desktop", "Desktops", "eit", 5.0, 42000, warranty=12, amc_device=True, short="desktops"),
    _cat("monitor", "Monitors", "eit", 4.5, 11000, warranty=36, short="monitors"),
    _cat("ifp", "Interactive flat panels", "eit", 7.5, 140000, warranty=36, amc_device=True,
         short="interactive panels"),
    _cat("printer", "Printers", "eit", 6.0, 26000, warranty=12, amc_device=True, short="printers"),
    _cat("switch", "Network switches", "net", 7.0, 60000, warranty=36, amc_device=True, short="switches"),
    _cat("wifi_ap", "Wi-Fi access points", "net", 8.0, 22000, warranty=12, amc_device=True,
         short="Wi-Fi APs", qlabel="{q} Wi-Fi access points"),
    _cat("cabling", "Structured cabling", "net", 8.0, 180000, unit="sites", short="cabling",
         qlabel="Cat6 structured cabling for {q} sites"),
    _cat("rack", "Racks & enclosures", "net", 6.0, 35000, short="racks"),
    _cat("firewall", "Firewalls", "net", 7.5, 140000, warranty=12, amc_device=True, short="firewalls"),
    _cat("ip_camera", "IP cameras", "sur", 7.0, 9500, warranty=24, amc_device=True, short="IP cameras"),
    _cat("nvr", "Network video recorders", "sur", 6.0, 48000, warranty=24, amc_device=True, short="NVRs"),
    _cat("vms", "Video management software", "sur", 12.0, 45000, unit="licences", kind="sw",
         short="VMS licences"),
    _cat("server", "Servers", "dcp", 5.0, 450000, warranty=36, amc_device=True, short="servers"),
    _cat("storage", "Storage arrays", "dcp", 6.0, 600000, warranty=36, amc_device=True,
         short="storage arrays"),
    _cat("ups", "UPS systems", "dcp", 7.0, 85000, warranty=24, amc_device=True, short="UPS units"),
    _cat("m365", "Microsoft 365 / licences", "sws", 11.0, 9000, unit="users/yr", kind="sw",
         recurring=True, short="Microsoft 365", qlabel="{q} Microsoft 365 seats"),
    _cat("amc", "AMC / extended warranty", "sws", 28.0, 4500, unit="devices/yr", kind="svc",
         recurring=True, short="AMC", qlabel="AMC on {q} devices"),
    _cat("monitoring", "Managed monitoring SaaS", "sws", 30.0, 2400, unit="devices/yr", kind="svc",
         recurring=True, short="monitoring SaaS", qlabel="managed monitoring for {q} devices"),
    _cat("endpoint", "Endpoint security", "sws", 14.0, 1800, unit="seats/yr", kind="sw",
         recurring=True, short="endpoint security", qlabel="{q} endpoint security seats"),
]
CAT_IDS = [c["id"] for c in CATEGORIES]
CAT_IDX = {c: i for i, c in enumerate(CAT_IDS)}
CAT = {c["id"]: c for c in CATEGORIES}
NC = len(CAT_IDS)
CAT_DIV = np.array([DIV_IDX[c["division"]] for c in CATEGORIES])


def qlabel(cat, q):
    return CAT[cat]["qlabel"].format(q=int(q))


# Solution recipes. qty = per recipe unit (lab/site/office/...); "devices" = one per
# AMC-able device in the bundle. alt = acceptable substitute category for the role.
RECIPES = [
    {"id": "smart_lab", "name": "Smart lab", "unit": "lab", "base_k": 2.0, "roles": [
        {"category": "ifp", "core": True, "qty": 1},
        {"category": "desktop", "alt": ["laptop"], "core": True, "qty": 20},
        {"category": "wifi_ap", "core": True, "qty": 2},
        {"category": "cabling", "core": True, "qty": 1},
        {"category": "ip_camera", "core": False, "qty": 2},
        {"category": "amc", "core": True, "qty": "devices"},
        {"category": "monitoring", "core": False, "qty": "devices"},
    ]},
    {"id": "surveillance_site", "name": "Surveillance site", "unit": "site", "base_k": 2.0, "roles": [
        {"category": "ip_camera", "core": True, "qty": 16},
        {"category": "nvr", "core": True, "qty": 1},
        {"category": "vms", "core": True, "qty": 1},
        {"category": "switch", "core": True, "qty": 2},
        {"category": "cabling", "core": False, "qty": 1},
        {"category": "ups", "core": False, "qty": 1},
        {"category": "monitoring", "core": False, "qty": "devices"},
        {"category": "amc", "core": False, "qty": "devices"},
    ]},
    {"id": "hybrid_office", "name": "Hybrid office", "unit": "office", "base_k": 1.5, "roles": [
        {"category": "laptop", "core": True, "qty": 25},
        {"category": "m365", "core": True, "qty": 25},
        {"category": "wifi_ap", "core": True, "qty": 3},
        {"category": "firewall", "core": True, "qty": 1},
        {"category": "endpoint", "core": True, "qty": 25},
        {"category": "switch", "core": False, "qty": 1},
        {"category": "printer", "core": False, "qty": 2},
        {"category": "monitor", "core": False, "qty": 10},
    ]},
    {"id": "server_room", "name": "Server room", "unit": "room", "base_k": 1.0, "roles": [
        {"category": "server", "core": True, "qty": 3},
        {"category": "storage", "core": True, "qty": 1},
        {"category": "ups", "core": True, "qty": 2},
        {"category": "rack", "core": True, "qty": 2},
        {"category": "switch", "core": True, "qty": 2},
        {"category": "firewall", "core": False, "qty": 1},
        {"category": "amc", "core": False, "qty": "devices"},
        {"category": "monitoring", "core": False, "qty": "devices"},
    ]},
    {"id": "retail_store", "name": "Retail store", "unit": "store", "base_k": 2.5, "roles": [
        {"category": "desktop", "alt": ["laptop"], "core": True, "qty": 3},
        {"category": "printer", "core": True, "qty": 2},
        {"category": "ip_camera", "core": True, "qty": 6},
        {"category": "wifi_ap", "core": True, "qty": 1},
        {"category": "ups", "core": True, "qty": 1},
        {"category": "firewall", "core": False, "qty": 1},
        {"category": "endpoint", "core": False, "qty": 3},
        {"category": "nvr", "core": False, "qty": 1},
    ]},
    {"id": "campus_wifi", "name": "Campus Wi-Fi", "unit": "campus", "base_k": 1.0, "roles": [
        {"category": "wifi_ap", "core": True, "qty": 30},
        {"category": "switch", "core": True, "qty": 4},
        {"category": "cabling", "core": True, "qty": 3},
        {"category": "firewall", "core": True, "qty": 1},
        {"category": "monitoring", "core": False, "qty": "devices"},
        {"category": "rack", "core": False, "qty": 1},
        {"category": "amc", "core": False, "qty": "devices"},
    ]},
]
RECIPE_IDS = [r["id"] for r in RECIPES]
RECIPE_IDX = {r: i for i, r in enumerate(RECIPE_IDS)}
RECIPE = {r["id"]: r for r in RECIPES}
TENDER_RECIPES = ["smart_lab", "surveillance_site", "campus_wifi", "server_room"]
NEWSITE_RECIPES = ["hybrid_office", "retail_store", "server_room"]

# --------------------------------------------------------------------------
# Segments and geography
# --------------------------------------------------------------------------
SEGMENTS = ["sub_distributor", "reseller", "system_integrator", "enterprise"]
SEG_LABEL = {"sub_distributor": "Sub-distributor", "reseller": "Reseller",
             "system_integrator": "System integrator", "enterprise": "Enterprise"}
# SANGAM_SCALE multiplies the account count (scale benchmark only; the demo always runs at 1).
SCALE = float(os.environ.get("SANGAM_SCALE", "1"))
SEG_N = {k: int(round(v * SCALE)) for k, v in
         {"sub_distributor": 200, "reseller": 800, "system_integrator": 600, "enterprise": 400}.items()}

# rel = P(active CNL relationship per division at start) in DIV_IDS order
# recipe_w in RECIPE_IDS order; regular = (category, monthly prob, qty scale at size 1)
SEG_CFG = {
    "sub_distributor": dict(size_med=1.8, proj_rate=0.7, rel=[.9, .6, .5, .35, .5],
                            recipe_w=[.5, 1.0, 1.0, .6, 1.0, .4],
                            regular=[("laptop", .55, 10), ("desktop", .5, 8), ("monitor", .5, 12),
                                     ("printer", .4, 4), ("switch", .35, 3), ("wifi_ap", .3, 5),
                                     ("ip_camera", .35, 15), ("ups", .25, 2), ("m365", .15, 20),
                                     ("endpoint", .15, 20)]),
    "reseller": dict(size_med=0.45, proj_rate=0.9, rel=[.9, .35, .3, .15, .45],
                     recipe_w=[.4, .8, 1.2, .4, 1.2, .3],
                     regular=[("laptop", .4, 4), ("desktop", .35, 4), ("monitor", .3, 5),
                              ("printer", .25, 2), ("m365", .1, 10), ("endpoint", .08, 10),
                              ("ip_camera", .1, 6), ("switch", .08, 1)]),
    "system_integrator": dict(size_med=1.0, proj_rate=1.8, rel=[.6, .75, .5, .45, .35],
                              recipe_w=[1.2, 1.2, .6, .8, .4, 1.0],
                              regular=[("cabling", .22, 1), ("switch", .28, 3), ("rack", .15, 1),
                                       ("laptop", .18, 5), ("ip_camera", .15, 8), ("wifi_ap", .15, 4),
                                       ("ups", .1, 1)]),
    "enterprise": dict(size_med=0.9, proj_rate=1.0, rel=[.85, .4, .25, .4, .55],
                       recipe_w=[.3, .7, 1.3, 1.0, .6, .6],
                       regular=[("laptop", .22, 8), ("desktop", .12, 6), ("monitor", .12, 6),
                                ("printer", .08, 2), ("switch", .05, 1)]),
}
SECOND_REG_P = {"sub_distributor": 0.30, "reseller": 0.05, "system_integrator": 0.12, "enterprise": 0.30}

REGIONS = ["West", "North", "South", "East"]
REGION_P = [0.30, 0.27, 0.28, 0.15]
CITIES = {  # city, state, GST state code, weight
    "West": [("Mumbai", "Maharashtra", "27", .30), ("Pune", "Maharashtra", "27", .22),
             ("Ahmedabad", "Gujarat", "24", .16), ("Surat", "Gujarat", "24", .08),
             ("Nagpur", "Maharashtra", "27", .08), ("Indore", "Madhya Pradesh", "23", .10),
             ("Panaji", "Goa", "30", .06)],
    "North": [("New Delhi", "Delhi", "07", .30), ("Gurugram", "Haryana", "06", .16),
              ("Noida", "Uttar Pradesh", "09", .14), ("Lucknow", "Uttar Pradesh", "09", .12),
              ("Jaipur", "Rajasthan", "08", .12), ("Chandigarh", "Chandigarh", "04", .08),
              ("Ludhiana", "Punjab", "03", .08)],
    "South": [("Bengaluru", "Karnataka", "29", .30), ("Chennai", "Tamil Nadu", "33", .22),
              ("Hyderabad", "Telangana", "36", .22), ("Kochi", "Kerala", "32", .10),
              ("Coimbatore", "Tamil Nadu", "33", .08), ("Visakhapatnam", "Andhra Pradesh", "37", .08)],
    "East": [("Kolkata", "West Bengal", "19", .45), ("Bhubaneswar", "Odisha", "21", .18),
             ("Patna", "Bihar", "10", .14), ("Guwahati", "Assam", "18", .13),
             ("Ranchi", "Jharkhand", "20", .10)],
}
CITY_INFO = {c[0]: (reg, c[1], c[2]) for reg, lst in CITIES.items() for c in lst}
# sales territories: two city groups per region
TERR_GROUP = {"Pune": 0, "Nagpur": 0, "Panaji": 0, "Indore": 0, "Mumbai": 1, "Ahmedabad": 1, "Surat": 1,
              "New Delhi": 0, "Chandigarh": 0, "Ludhiana": 0, "Gurugram": 1, "Noida": 1, "Lucknow": 1,
              "Jaipur": 1, "Bengaluru": 0, "Kochi": 0, "Coimbatore": 0, "Chennai": 1, "Hyderabad": 1,
              "Visakhapatnam": 1, "Kolkata": 0, "Bhubaneswar": 1, "Patna": 1, "Guwahati": 1, "Ranchi": 1}
GROUP_HOME = {("West", 0): "Pune", ("West", 1): "Mumbai", ("North", 0): "New Delhi",
              ("North", 1): "Gurugram", ("South", 0): "Bengaluru", ("South", 1): "Hyderabad",
              ("East", 0): "Kolkata", ("East", 1): "Bhubaneswar"}

# --------------------------------------------------------------------------
# Fictitious name parts
# --------------------------------------------------------------------------
PREFIX = ["Shree", "Sai", "Om", "Ganesh", "Laxmi", "Navya", "Akshar", "Trimurti", "Sanjivani", "Kaveri",
          "Narmada", "Vindhya", "Aravali", "Utkal", "Nilgiri", "Saraswati", "Yamuna", "Himgiri", "Konark",
          "Tapti", "Shivam", "Siddhi", "Riddhi", "Pragati", "Unnati", "Samarth", "Vishwa", "Chandra",
          "Megh", "Prithvi", "Akash", "Varun", "Mangal", "Shubh", "Anant", "Param", "Dhruv", "Kriti",
          "Nakshatra", "Swastik", "Vaibhav", "Yash", "Kirti", "Tejas", "Aarav", "Ojas", "Mitra",
          "Sankalp", "Pushpak", "Sarthak", "Amrit", "Neel", "Ishan", "Rudra", "Tanvi", "Vasudha",
          "Charu", "Sneh", "Udaan", "Vihaan"]
TECH_WORDS = ["Infotech", "Systems", "Technologies", "Computers", "Infosolutions", "Networks", "Digital",
              "Datacom", "Netcom", "IT Services", "Microsystems", "Infra", "Electronics", "Solutions",
              "Teleinfra", "Compusoft", "Infoway", "Technet", "Securetech", "Data Systems"]
LEGAL = [("Pvt Ltd", .55, "C"), ("LLP", .12, "F"), ("Enterprises", .13, "P"), ("& Co", .06, "F"),
         ("Traders", .06, "P"), ("Ltd", .08, "C")]
ENT_WORDS = ["Pharma", "Textiles", "Logistics", "Foods", "Auto Components", "Engineering",
             "Education Trust", "Retail", "Finserv", "Polymers", "Healthcare", "Infra Projects",
             "Hotels", "Schools", "Packaging", "Cables", "Agritech", "Realty", "Ceramics", "Garments"]
ENT_LEGAL = [("Ltd", .55, "C"), ("Pvt Ltd", .45, "C")]
REP_FIRST = ["Rahul", "Amit", "Sneha", "Vikram", "Anjali", "Karthik", "Neha", "Rohan", "Pooja", "Sandeep",
             "Divya", "Manish", "Kavya", "Suresh", "Ritu", "Aditya", "Meera", "Nikhil", "Swati", "Gaurav",
             "Lakshmi", "Harsh", "Nandini", "Varun", "Deepa", "Sameer", "Ishita", "Arvind", "Shreya",
             "Tarun", "Bhavna", "Mohit", "Revathi", "Kunal", "Asha", "Siddharth", "Farah", "Pranav", "Geeta"]
HEADS = [("West", "Arjun Mehta", "Mumbai"), ("North", "Rohit Malhotra", "New Delhi"),
         ("South", "Kavita Iyer", "Bengaluru"), ("East", "Sourav Das", "Kolkata")]
TENDER_BUYERS = ["Zilla Parishad", "Municipal Corporation", "State Education Department", "Smart City SPV",
                 "District Health Society", "State University", "Police Commissionerate",
                 "Public Works Department"]
BAND_TXT = ["down", "0-10%", "10-20%", "20-35%", "over 35%"]

HERO_NAME = "Shree Infotech Pvt Ltd"
HERO_NO_CNL = {"ifp", "wifi_ap", "ip_camera", "nvr", "vms"}   # hero buys these elsewhere / not at all
HERO_TENDER = "Won a Zilla Parishad (Pune) tender for computer labs in 12 government schools"
HERO_COMPETITOR = {27: [("ip_camera", 96, 9800, 14), ("nvr", 6, 47000, 14)], 28: [("desktop", 120, 44000, 9)],
                   30: [("wifi_ap", 40, 21500, 21)]}

_EXPLORE_W = np.array([0.5 if c in ("server", "storage", "ifp") else 1.0 for c in CAT_IDS])
EXPLORE_P = _EXPLORE_W / _EXPLORE_W.sum()

GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check(s14):
    total = 0
    for i, ch in enumerate(s14):
        p = GST_CHARS.index(ch) * (2 if i % 2 else 1)
        total += p // 36 + p % 36
    return GST_CHARS[(36 - total % 36) % 36]


def make_gstin(state_code, pan, entity="1"):
    s14 = f"{state_code}{pan}{entity}Z"
    return s14 + gstin_check(s14)


def _pan(rng, pan_type, initial, used):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    while True:
        p = ("".join(letters[i] for i in rng.integers(0, 26, 3)) + pan_type + initial.upper()
             + f"{int(rng.integers(0, 10000)):04d}" + letters[int(rng.integers(0, 26))])
        if p not in used:
            used.add(p)
            return p


def _pick(rng, items):
    w = np.array([x[1] for x in items])
    return items[int(rng.choice(len(items), p=w / w.sum()))]


def _company_name(rng, seg):
    p = PREFIX[int(rng.integers(len(PREFIX)))]
    if seg == "enterprise":
        w = ENT_WORDS[int(rng.integers(len(ENT_WORDS)))]
        if w in ("Education Trust", "Schools"):
            return f"{p} {w}", f"{p} {w}", "T", p[0]
        legal, _, t = _pick(rng, ENT_LEGAL)
    else:
        w = TECH_WORDS[int(rng.integers(len(TECH_WORDS)))]
        legal, _, t = _pick(rng, LEGAL)
    return f"{p} {w} {legal}", f"{p} {w}", t, p[0]


def _choose_city(rng, region, exclude_state=None):
    lst = [c for c in CITIES[region] if c[1] != exclude_state]
    if not lst:
        return None
    w = np.array([c[3] for c in lst])
    return lst[int(rng.choice(len(lst), p=w / w.sum()))]


# --------------------------------------------------------------------------
# Accounts, reps
# --------------------------------------------------------------------------
def build_accounts(rng):
    segs = (["system_integrator"] * (SEG_N["system_integrator"] - 1) + ["sub_distributor"] * SEG_N["sub_distributor"]
            + ["reseller"] * SEG_N["reseller"] + ["enterprise"] * SEG_N["enterprise"])
    segs = list(np.array(segs)[rng.permutation(len(segs))])
    segs = ["system_integrator"] + [str(s) for s in segs]
    used_names, used_core, used_pans = {HERO_NAME}, {("Shree Infotech", "Pune")}, set()
    rows = []
    for i, seg in enumerate(segs):
        cfg = SEG_CFG[seg]
        if i == 0:
            region, (city, state, code) = "West", ("Pune", "Maharashtra", "27")
            name, ptype, initial = HERO_NAME, "C", "S"
        else:
            region = REGIONS[int(rng.choice(4, p=REGION_P))]
            city, state, code, _ = _choose_city(rng, region)
            tries = 0
            while True:
                name, core, ptype, initial = _company_name(rng, seg)
                tries += 1
                if SCALE > 1 and tries > 40:   # scale benchmark only: the name pool runs out past ~5,000 accounts
                    extra = PREFIX[int(rng.integers(len(PREFIX)))]
                    name, core = f"{extra} {name}", f"{extra} {core}"
                if name not in used_names and (core, city) not in used_core and core != "Shree Infotech":
                    break
            used_names.add(name)
            used_core.add((core, city))
        pan = _pan(rng, ptype, initial, used_pans)
        gstin = make_gstin(code, pan, "1")
        gstin2 = city2 = state2 = None
        if i > 0 and rng.random() < SECOND_REG_P[seg]:
            c2 = _choose_city(rng, region, exclude_state=state)
            if c2 is not None:
                city2, state2, code2, _ = c2
                gstin2 = make_gstin(code2, pan, "1")
        if i == 0:
            size, leak_base = 3.0, 0.30
            rel = [True, True, False, False, True]
            regular = [("switch", .25, 4, 1.0), ("rack", .15, 2, 1.0), ("printer", .2, 3, 1.0), ("m365", .2, 20, 1.0)]
        else:
            size = float(rng.lognormal(np.log(cfg["size_med"]), 0.75))
            leak_base = float(rng.beta(2.0, 3.5))
            rel = [bool(rng.random() < p) for p in cfg["rel"]]
            if not any(rel):
                rel[0] = True
            regular = [(c, p, q, float(rng.gamma(2.0, 0.5))) for (c, p, q) in cfg["regular"] if rng.random() < 0.7]
        need = np.array(cfg["recipe_w"]) * rng.gamma(1.0, 1.0, len(RECIPES))
        need = need / need.sum()
        rows.append(dict(idx=i, id=f"A-{i + 1:04d}", name=name, segment=seg, region=region, city=city,
                         state=state, state_code=code, pan=pan, gstin=gstin, gstin2=gstin2, city2=city2,
                         state2=state2, size=size, leak_base=leak_base, rel=rel, regular=regular,
                         need=need, partner_idx=-1))
    # ~15% of enterprise accounts are served through a reseller / SI partner
    ent = [r["idx"] for r in rows if r["segment"] == "enterprise"]
    chosen = sorted(int(x) for x in rng.choice(ent, size=int(round(0.15 * len(ent))), replace=False))
    for e in chosen:
        reg = rows[e]["region"]
        cands = [r["idx"] for r in rows if r["region"] == reg and r["idx"] != 0
                 and r["segment"] in ("reseller", "system_integrator")]
        rows[e]["partner_idx"] = int(cands[int(rng.integers(len(cands)))])
    return rows


def build_reps(rng):
    firsts = list(np.array(REP_FIRST)[rng.permutation(len(REP_FIRST))])
    initials = "ABDGJKMNPRSTV"
    reps, k = [], 0
    for d in DIV_IDS:
        for reg in REGIONS:
            for grp in (0, 1):
                if d == "eit" and reg == "West" and grp == 0:
                    name = "Priya R."
                else:
                    name = f"{firsts[k]} {initials[int(rng.integers(len(initials)))]}."
                    k += 1
                reps.append(dict(id=f"R-{len(reps) + 1:02d}", name=name, division=d, region=reg,
                                 group=grp, city=GROUP_HOME[(reg, grp)], role="rep"))
    for j, (reg, name, city) in enumerate(HEADS):
        reps.append(dict(id=f"H-{j + 1:02d}", name=name, division="all", region=reg, group=-1,
                         city=city, role="head"))
    return pd.DataFrame(reps)


# --------------------------------------------------------------------------
# Per-account latent simulation
# --------------------------------------------------------------------------
def _tender_text(r, k, city, rng):
    buyer = TENDER_BUYERS[int(rng.integers(len(TENDER_BUYERS)))]
    s = "s" if k > 1 else ""
    scope = {"smart_lab": f"computer labs in {k} government schools",
             "surveillance_site": f"CCTV surveillance at {k} sites",
             "campus_wifi": f"campus Wi-Fi at {k} college{s}",
             "server_room": f"a data-centre upgrade ({k} server room{s})"}[r]
    return f"Won a {buyer} ({city}) tender for {scope}"


def _newsite_text(acc, k, rng):
    j = int(rng.integers(4))
    if j == 0:
        c = _choose_city(rng, acc["region"])
        return f"Opening a new branch in {c[0]}"
    if j == 1:
        return f"Hiring {20 * k + int(rng.integers(5, 40))} staff (job-portal postings)"
    if j == 2:
        return f"Leased a new {k * int(rng.integers(3, 9)) * 1000:,} sq ft office"
    return f"Opening {k + int(rng.integers(0, 3))} new outlets"


def _simulate_account(acc, rng):
    idx, seg, size = acc["idx"], acc["segment"], acc["size"]
    cfg = SEG_CFG[seg]
    hero = idx == 0
    rel = list(acc["rel"])
    lb = acc["leak_base"]
    sws = DIV_IDX["sws"]
    tx, lk, sg, ib, ct, pj = [], [], [], [], [], []
    tb = np.zeros(N_MONTHS + 1, dtype=np.int8)
    pending = defaultdict(list)
    bump = np.zeros(N_MONTHS + 8)
    tickets = []

    def leak_p(div):
        return lb if rel[DIV_IDX[div]] else min(0.95, 0.55 + 0.4 * lb)

    def draw_day(m):
        d = int(rng.integers(1, days_in_month(m) + 1))
        if m == TODAY_MONTH and d > TODAY_DAY:
            return None            # would fall after "today": has not happened yet
        return d

    def emit(m, typ, text, category=None, recipe=None, decoy=False, pid=-1, day=None):
        if m < 1 or m > N_MONTHS:
            return False
        if day is None:
            day = draw_day(m)
            if day is None:
                return False
        sg.append((idx, m, day, typ, text, category, recipe, decoy, pid))
        return True

    def buy(m, cat, qty, kind, pid=-1, force_cnl=None, day=None, price=None, warranty=None):
        if m < 1 or m > N_MONTHS or qty <= 0:
            return None
        if day is None:
            day = draw_day(m)
            if day is None:
                return None
        elif m == TODAY_MONTH and day > TODAY_DAY:
            return None
        c = CAT[cat]
        if hero and force_cnl is None:
            if cat in ("amc", "monitoring"):
                return None
            if m >= 25 and cat in ("laptop", "desktop", "cabling"):
                return None
            if cat in HERO_NO_CNL:
                force_cnl = False
        unit = price if price is not None else c["unit_price"] * rng.uniform(0.92, 1.08)
        val = float(qty) * unit
        cnl = force_cnl if force_cnl is not None else bool(rng.random() > leak_p(c["division"]))
        rec = (idx, m, day, cat, int(qty), val, kind, pid)
        if not cnl:
            lk.append(rec)
            return False
        tx.append(rec)
        di = DIV_IDX[c["division"]]
        if not rel[di] and rng.random() < 0.5:
            rel[di] = True
        if c["amc_device"]:
            w = warranty if warranty is not None else c["warranty"]
            if warranty is None and cat in ("laptop", "desktop") and rng.random() < 0.35:
                w = 36
            ib.append([cat, m, int(qty), m + w, 0])
        if c["recurring"]:
            ct.append([cat, int(qty), m, day, m + 12, 0])
        if cat == "ip_camera" and qty >= 8 and rng.random() < 0.12:
            pending[m + int(rng.integers(1, 4))].append(("monitoring", int(qty), -1, "attach"))
        return True

    def new_project(m):
        ri = int(rng.choice(len(RECIPES), p=acc["need"]))
        rec = RECIPES[ri]
        r = rec["id"]
        lead = int(rng.choice(3, p=[0.3, 0.4, 0.3]))
        m0 = m + lead
        dur = int(rng.integers(1, 5))
        k = max(1, int(round(rng.lognormal(np.log(max(0.3, size * rec["base_k"])), 0.5))))
        pid = idx * 1000 + len(pj)
        comps, devices = [], 0
        for role in rec["roles"]:
            if role["qty"] == "devices":
                continue
            if rng.random() < (0.92 if role["core"] else 0.35):
                cat = role["category"]
                if role.get("alt") and rng.random() < (0.5 if seg in ("system_integrator", "enterprise") else 0.3):
                    cat = role["alt"][0]
                q = max(1, int(round(role["qty"] * k * rng.uniform(0.8, 1.2))))
                comps.append((cat, q))
                if CAT[cat]["amc_device"]:
                    devices += q
        for role in rec["roles"]:
            if role["qty"] == "devices" and devices > 0 and rng.random() < (0.85 if role["core"] else 0.3):
                comps.append((role["category"], devices))
        for cat, q in comps:
            if CAT[cat]["kind"] == "svc":
                mm = m0 + dur - 1 + int(rng.integers(0, 2))
            else:
                mm = m0 + int(rng.integers(0, dur))
            pending[mm].append((cat, q, pid, "project"))
        signalled = False
        if seg in ("system_integrator", "enterprise") and r in TENDER_RECIPES and rng.random() < 0.5:
            signalled |= emit(int(rng.integers(m, m0 + 1)), "tender", _tender_text(r, k, acc["city"], rng),
                              recipe=r, pid=pid)
        if comps and rng.random() < 0.45:
            for j in rng.choice(len(comps), size=min(len(comps), int(rng.integers(1, 3))), replace=False):
                cat, q = comps[int(j)]
                signalled |= emit(int(rng.integers(m, m0 + 1)), "quote_request",
                                  f"Requested a quote for {qlabel(cat, q)}", category=cat, pid=pid)
        if r in NEWSITE_RECIPES and rng.random() < 0.45:
            signalled |= emit(int(rng.integers(m, m0 + 1)), "new_site", _newsite_text(acc, k, rng),
                              recipe=r, pid=pid)
        bump[m:m0 + 1] += 0.8
        pj.append((pid, idx, r, m, m0, k, bool(signalled), len(comps)))

    # ---- legacy (pre-Jan-2024) CNL install base and contracts -----------------
    for (cat, p, qs, mult) in acc["regular"]:
        c = CAT[cat]
        if c["amc_device"] and rel[DIV_IDX[c["division"]]]:
            for _ in range(int(rng.poisson(0.9))):
                bm = int(rng.integers(-44, 1))
                q = 1 + int(rng.poisson(qs * size * 2.0))
                w = c["warranty"]
                if cat in ("laptop", "desktop") and rng.random() < 0.35:
                    w = 36
                ib.append([cat, bm, q, bm + w, 0])
    if rel[sws]:
        if rng.random() < 0.35:
            e = int(rng.integers(1, 13))
            ct.append(["m365", max(5, int(rng.poisson(size * 20))), e - 12, int(rng.integers(1, 29)), e, 0])
        if rng.random() < 0.20:
            e = int(rng.integers(1, 13))
            ct.append(["endpoint", max(5, int(rng.poisson(size * 20))), e - 12, int(rng.integers(1, 29)), e, 0])
    legacy_units = sum(b[2] for b in ib)
    if legacy_units >= 10 and not hero and rng.random() < 0.25:
        e = int(rng.integers(1, 13))
        ct.append(["amc", max(5, int(legacy_units * rng.uniform(0.4, 0.9))), e - 12, int(rng.integers(1, 29)), e, 0])

    g = rng.normal(0, 0.5)
    hero_pid = 999
    for m in range(1, N_MONTHS + 1):
        g = 0.85 * g + rng.normal(0, 0.35)
        # 1) latent project intents
        lam = cfg["proj_rate"] / 12.0 * size ** 0.25 * np.exp(0.35 * g)
        if hero and m >= 25:
            lam = 0.0
        if rng.random() < lam:
            new_project(m)
        if hero and m == 32:   # the hero's (forced) school-lab programme
            pj.append((hero_pid, idx, "smart_lab", 32, 33, 12, True, 5))
        # 2) e-invoice turnover growth band (noisy view of growth + project intent)
        band = int(np.digitize(g + bump[m] + rng.normal(0, 0.6), [-0.8, 0.0, 0.8, 1.6]))
        tb[m] = band
        if band >= 3 and tb[m - 1] < 3 and not (hero and m >= 30):
            emit(m, "turnover_growth", f"E-invoice turnover up {BAND_TXT[band]} YoY")
        # 3) decoy signals (no project behind them)
        if not (hero and m >= 30):
            if seg in ("system_integrator", "enterprise") and rng.random() < 0.012:
                r = TENDER_RECIPES[int(rng.integers(4))]
                emit(m, "tender", _tender_text(r, int(rng.integers(2, 15)), acc["city"], rng), recipe=r, decoy=True)
            if rng.random() < 0.012:
                cat = CAT_IDS[int(rng.choice(NC, p=EXPLORE_P))]
                q = 1 + int(rng.poisson(4 * size))
                emit(m, "quote_request", f"Requested a quote for {qlabel(cat, q)}", category=cat, decoy=True)
            if rng.random() < 0.007:
                emit(m, "new_site", _newsite_text(acc, int(rng.integers(1, 4)), rng), decoy=True)
            if rng.random() < 0.012:
                emit(m, "support_ticket", f"{int(rng.integers(2, 6))} support tickets raised on the CNL helpdesk",
                     decoy=True)
        # 4) forced hero history
        if hero and m == 33:
            buy(33, "cabling", 12, "project", pid=hero_pid, force_cnl=True, day=12, price=180000)
        if hero and m == 34:
            buy(34, "laptop", 240, "project", pid=hero_pid, force_cnl=True, day=18, price=55000, warranty=12)
        if hero and m == 36:
            emit(36, "tender", HERO_TENDER, recipe="smart_lab", pid=hero_pid, day=7)
        if hero and m in HERO_COMPETITOR:   # bought elsewhere: hidden wallet only, invisible to CNL
            for (cat, q, unit, d) in HERO_COMPETITOR[m]:
                lk.append((idx, m, d, cat, q, float(q * unit), "competitor", -1))
        # 5) project component purchases due this month
        for (cat, q, pid, kind) in pending.pop(m, []):
            buy(m, cat, q, kind, pid)
        # 6) baseline replenishment
        for (cat, p, qs, mult) in acc["regular"]:
            if rng.random() < p * mult:
                buy(m, cat, 1 + int(rng.poisson(qs * size * rng.uniform(0.5, 1.5))), "replenish")
        # 7) exploratory one-offs (unpredictable noise)
        if not hero and rng.random() < 0.035 * size ** 0.3:
            cat = CAT_IDS[int(rng.choice(NC, p=EXPLORE_P))]
            q = 1 + int(rng.poisson(2 * size))
            if CAT[cat]["recurring"]:
                q *= 5
            buy(m, cat, q, "explore")
        # 8) install base: warranty expiry -> AMC attach / support tickets; refresh of old kit
        amc_act = sum(c[1] for c in ct if c[0] == "amc" and c[2] <= m < c[4])
        alive = [b for b in ib if b[1] <= m and m - b[1] < 60]
        out_units = sum(b[2] for b in alive if b[3] <= m)
        uncovered = out_units - amc_act
        for b in alive:
            if b[3] == m and uncovered > 0 and b[2] >= 3:
                if rng.random() < (0.20 if rel[sws] else 0.07):
                    pending[m + int(rng.integers(0, 2))].append(("amc", b[2], -1, "attach"))
            if b[3] <= m and uncovered > 0 and b[2] >= 8 and rng.random() < 0.05:
                if emit(m, "support_ticket",
                        f"{int(rng.integers(2, 7))} support tickets on out-of-warranty {CAT[b[0]]['short']}",
                        category=b[0]):
                    tickets.append(m)
            if m - b[1] >= 42 and not b[4] and rng.random() < 0.035:
                b[4] = 1
                buy(m, b[0], max(1, int(b[2] * rng.uniform(0.6, 1.1))), "refresh")
        if uncovered >= 5 and tickets and m - tickets[-1] <= 2 and rng.random() < 0.08:
            pending[m + 1].append(("amc", int(uncovered), -1, "attach"))
        # 9) annual renewals of recurring lines
        for c in list(ct):
            if c[4] == m and not c[5]:
                if m == TODAY_MONTH and c[3] > TODAY_DAY:
                    continue
                c[5] = 1
                if rng.random() < (0.80 if rel[sws] else 0.62):
                    q = max(1, int(round(c[1] * rng.uniform(0.9, 1.25))))
                    buy(m, c[0], q, "renewal", force_cnl=True, day=c[3])
                else:
                    lk.append((idx, m, c[3], c[0], c[1], c[1] * CAT[c[0]]["unit_price"], "lost_renewal", -1))

    ib_rows = [(idx, b[0], b[1], b[2], b[3]) for b in ib]
    ct_rows = [(idx, c[0], c[1], c[2], c[3], c[4]) for c in ct]
    return tx, lk, sg, ib_rows, ct_rows, pj, tb


# --------------------------------------------------------------------------
# Messy per-division customer masters (for Unify)
# --------------------------------------------------------------------------
_EXPAND = {"Pvt Ltd": "Private Limited", "Ltd": "Limited", "LLP": "L.L.P.", "& Co": "and Company"}
_PUNCT = {"Pvt Ltd": "Pvt. Ltd.", "Ltd": "Ltd.", "LLP": "LLP.", "& Co": "& Co."}
_TYPO_DICT = {"Shree": "Shri", "Infotech": "Infotek", "Technologies": "Technology", "Systems": "System",
              "Computers": "Computer", "Solutions": "Solution", "Networks": "Network",
              "Electronics": "Electronic", "Infosolutions": "Info Solutions", "Datacom": "Data Com",
              "Netcom": "Net Com", "Microsystems": "Micro Systems", "Laxmi": "Lakshmi", "Saraswati": "Sarswati"}


def _split_legal(name):
    for suf in ("Pvt Ltd", "LLP", "& Co", "Ltd"):
        if name.endswith(" " + suf):
            return name[: -len(suf) - 1], suf
    return name, ""


def _typo(base, rng):
    words = base.split()
    j = int(rng.integers(len(words)))
    w = words[j]
    if w in _TYPO_DICT and rng.random() < 0.6:
        words[j] = _TYPO_DICT[w]
    elif len(w) > 3:
        k = int(rng.integers(1, len(w) - 1))
        op = int(rng.integers(3))
        if op == 0:
            w = w[:k] + w[k + 1] + w[k] + w[k + 2:]
        elif op == 1:
            w = w[:k] + w[k + 1:]
        else:
            w = w[:k] + w[k] + w[k:]
        words[j] = w
    return " ".join(words)


def _name_variant(name, city, rng, branch):
    base, legal = _split_legal(name)
    r = rng.random()
    if r < 0.33:
        v = name
    elif r < 0.43:
        v = name.upper()
    elif r < 0.56:
        v = f"{base} {_EXPAND.get(legal, legal)}".strip()
    elif r < 0.66:
        v = f"{base} {_PUNCT.get(legal, legal)}".strip()
    elif r < 0.74:
        v = f"M/s {name}"
    elif r < 0.86:
        v = f"{_typo(base, rng)} {legal}".strip()
    elif r < 0.93:
        v = base
    else:
        v = name.replace(" ", "  ", 1) + "."
    if branch and rng.random() < 0.6:
        v = f"{v} - {city}"
    return v


def build_masters(accounts, tx, rng):
    divs_by_acc = defaultdict(set)
    for a, c in zip(tx["account_idx"].to_numpy(), tx["category"].to_numpy()):
        divs_by_acc[int(a)].add(CAT[c]["division"])
    seq = {d: 0 for d in DIV_IDS}
    recs = []

    def add(d, name, gstin, city, idx):
        seq[d] += 1
        recs.append(dict(record_id=f"{d.upper()}-C{seq[d]:05d}", division=d, name=name, gstin=gstin,
                         city=city, state=CITY_INFO[city][1], true_account_idx=idx))

    for a in accounts:
        idx = a["idx"]
        divs = [d for d in DIV_IDS if d in divs_by_acc.get(idx, set())] or ["eit"]
        if idx == 0:
            add("eit", "Shree Infotech Pvt Ltd", a["gstin"], "Pune", 0)
            add("net", "SHREE INFOTECH PRIVATE LIMITED", None, "Pune", 0)
            add("sws", "Shree Infotech Pvt. Ltd. - Pune", a["gstin"], "Pune", 0)
            continue
        for d in divs:
            nrec = 2 if (a["gstin2"] and rng.random() < 0.25) else 1
            for j in range(nrec):
                branch = j == 1 or (a["gstin2"] is not None and rng.random() < 0.3)
                gst = a["gstin2"] if branch else a["gstin"]
                city = a["city2"] if branch else a["city"]
                nm = _name_variant(a["name"], city, rng, branch)
                if rng.random() < 0.15:
                    gst = None
                add(d, nm, gst, city, idx)
    return pd.DataFrame(recs)


# --------------------------------------------------------------------------
def generate(seed=SEED):
    rng = np.random.default_rng(seed)
    accounts = build_accounts(rng)
    reps = build_reps(rng)
    TX, LK, SG, IB, CT, PJ = [], [], [], [], [], []
    TB = np.zeros((len(accounts), N_MONTHS + 1), dtype=np.int8)
    for acc in accounts:
        arng = np.random.default_rng([seed, 7, acc["idx"]])
        tx, lk, sg, ib, ct, pj, tb = _simulate_account(acc, arng)
        TX += tx; LK += lk; SG += sg; IB += ib; CT += ct; PJ += pj
        TB[acc["idx"]] = tb
    txcols = ["account_idx", "month", "day", "category", "qty", "value", "kind", "project_id"]
    tx = pd.DataFrame(TX, columns=txcols).sort_values(["account_idx", "month", "day", "category"]).reset_index(drop=True)
    leaks = pd.DataFrame(LK, columns=txcols)
    signals = pd.DataFrame(SG, columns=["account_idx", "month", "day", "type", "text", "category", "recipe",
                                        "decoy", "project_id"]).sort_values(["account_idx", "month", "day"]).reset_index(drop=True)
    install_base = pd.DataFrame(IB, columns=["account_idx", "category", "buy_month", "units", "warranty_end"])
    contracts = pd.DataFrame(CT, columns=["account_idx", "category", "qty", "start_month", "start_day", "end_month"])
    projects = pd.DataFrame(PJ, columns=["project_id", "account_idx", "recipe", "intent_month", "start_month",
                                         "k", "signalled", "n_components"])
    acc_df = pd.DataFrame([{k: v for k, v in a.items() if k not in ("rel", "regular", "need")} for a in accounts])
    # estimated total IT wallet (last 12 months): true CNL + competitor spend, seen through a
    # noisy proxy (synthetic e-invoice turnover x IT intensity)
    A = len(accounts)
    w_cnl = np.bincount(tx.loc[tx.month >= 25, "account_idx"], weights=tx.loc[tx.month >= 25, "value"], minlength=A)
    lk25 = leaks[leaks.month >= 25]
    w_leak = np.bincount(lk25["account_idx"], weights=lk25["value"], minlength=A)
    noise = rng.lognormal(0.0, 0.15, A)
    acc_df["true_wallet_12m"] = w_cnl + w_leak
    acc_df["est_wallet_12m"] = np.maximum(w_cnl * 1.02, (w_cnl + w_leak) * noise)
    masters = build_masters(accounts, tx, rng)
    return dict(accounts=acc_df, reps=reps, tx=tx, leaks=leaks, signals=signals, tb=TB,
                install_base=install_base, contracts=contracts, projects=projects, masters=masters)


if __name__ == "__main__":
    import sys
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    D = generate()
    tx = D["tx"]
    print(f"generated in {time.time() - t0:.1f}s; tx={len(tx):,} leaks={len(D['leaks']):,} "
          f"signals={len(D['signals']):,} projects={len(D['projects']):,} masters={len(D['masters']):,}")
    for y in (2024, 2025, 2026):
        ms = range((y - 2024) * 12 + 1, (y - 2024) * 12 + 13)
        v = tx[tx.month.isin(ms)].value.sum() / 1e7
        print(f"  CNL revenue {y}: â‚¹{v:,.0f} Cr")
    print(tx.groupby(D["accounts"].set_index("idx").segment.reindex(tx.account_idx).values).value.sum().div(1e7).round(1))
