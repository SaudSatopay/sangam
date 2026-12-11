"""Build the two SANGAM explainer PDFs from HTML.

    python cnl-ps1/finale/docs/build.py

Charts are drawn here from the engine's own numbers (engine/REPORT.md, engine/bench.json) and dropped into the
HTML at <!--@name--> markers. Output: finale/out/SANGAM-Problem-and-Approach.pdf and SANGAM-How-It-Works.pdf.
Pages that overflow their A4 box are reported, so nothing is silently cut off.
"""
import json, math, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"
CHROME = r"C:/Users/USER/AppData/Local/ms-playwright/chromium-1255/chrome-win64/chrome.exe"
BENCH = json.loads((HERE.parent.parent / "engine" / "bench.json").read_text(encoding="utf-8"))

INK, SOFT, MUTE, LINE, GOLD, GOLDT, BASE = "#0C1F2B", "#3F5560", "#6F838B", "#D2D8D2", "#E9B23F", "#9A6B05", "#AEB9BA"
DIV = [("Enterprise IT", "#2F6FDB", "#78A9FF"), ("Networking", "#11907F", "#3FC1B0"), ("Surveillance", "#D2533A", "#F2836B"),
       ("Data centre and power", "#7A55E0", "#B192FF"), ("Software and services", "#4C9A2C", "#9AD26E")]


def f1(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- shared art
def streams(dark=True, w=1000, h=380):
    """Five division streams flowing into one gold line: the Sangam (confluence)."""
    ys = [40, 115, 190, 265, 340]
    mid, cy = 560, 190
    out = [f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">']
    for i, (name, d, l) in enumerate(DIV):
        y = ys[i]
        col = l if dark else d
        out.append(f'<path d="M-10 {y} C {mid*0.45:.0f} {y}, {mid*0.62:.0f} {cy + (y-cy)*0.06:.0f}, {mid} {cy}" '
                   f'fill="none" stroke="{col}" stroke-width="3.2" stroke-linecap="round" opacity=".95"/>')
    out.append(f'<path d="M{mid} {cy} L{w+10} {cy}" stroke="{GOLD}" stroke-width="7" stroke-linecap="round"/>')
    out.append(f'<circle cx="{mid}" cy="{cy}" r="9" fill="{GOLD}"/>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- doc 1 charts
def growth():
    rows = [("FY25", 1774, "Revenue", False), ("FY26", 2700, "Revenue", False), ("FY29", 6000, "Target", True)]
    W, H, x0, base = 300, 190, 8, 160
    bw, gap = 64, 34
    s = (base - 26) / 6000
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="CNL revenue FY25 and FY26, and the FY29 target, in crore rupees">',
         '<defs><pattern id="hat" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<line x1="0" y1="0" x2="0" y2="6" stroke="{GOLD}" stroke-width="2.4"/></pattern></defs>']
    for i, (yr, v, kind, tgt) in enumerate(rows):
        x = x0 + i * (bw + gap)
        hgt = v * s
        y = base - hgt
        if tgt:
            o.append(f'<path d="M{x} {base} V{y+4} Q{x} {y} {x+4} {y} H{x+bw-4} Q{x+bw} {y} {x+bw} {y+4} V{base}" fill="url(#hat)" stroke="{GOLDT}" stroke-width="1.4"/>')
        else:
            o.append(f'<path d="M{x} {base} V{y+4} Q{x} {y} {x+4} {y} H{x+bw-4} Q{x+bw} {y} {x+bw} {y+4} V{base}" fill="{INK if i == 1 else BASE}"/>')
        o.append(f'<text x="{x + bw/2}" y="{y - 7}" text-anchor="middle" style="font:600 12px Fraunces,serif;fill:{INK}">₹{v:,} Cr</text>')
        o.append(f'<text x="{x + bw/2}" y="{base + 15}" text-anchor="middle" class="ax" style="font-size:9px">{yr}{" target" if tgt else ""}</text>')
    o.append(f'<line x1="0" x2="{W}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="1"/>')
    o.append("</svg>")
    return "".join(o)


def ring(have=2, total=5, label="core pieces from CNL"):
    cx, cy, r = 80, 80, 58
    o = [f'<svg viewBox="0 0 160 160" role="img" aria-label="{have} of {total} {label}">']
    seg = 360 / total
    for i in range(total):
        a0, a1 = math.radians(i * seg - 90 + 4), math.radians((i + 1) * seg - 90 - 4)
        x0, y0, x1, y1 = cx + r * math.cos(a0), cy + r * math.sin(a0), cx + r * math.cos(a1), cy + r * math.sin(a1)
        on = i < have
        dash = "" if on else 'stroke-dasharray="2 4"'
        o.append(f'<path d="M{x0:.1f} {y0:.1f} A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}" fill="none" stroke="{INK if on else GOLD}" '
                 f'stroke-width="{14 if on else 10}" stroke-linecap="round" {dash}/>')
    o.append(f'<text x="{cx}" y="{cy+9}" text-anchor="middle" style="font:600 34px Fraunces,serif;fill:{INK}">{have}<tspan style="font-size:17px;fill:{MUTE}">/{total}</tspan></text>')
    o.append(f'<text x="{cx}" y="{cy+26}" text-anchor="middle" class="ax">{label}</text>')
    o.append("</svg>")
    return "".join(o)


def loop():
    W, H = 600, 92
    xs = [40 + i * 130 for i in range(5)]
    y = 34
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="The five-step loop: unify, detect, route, work, prove">']
    o.append(f'<path d="M{xs[0]} {y} H{xs[-1]}" stroke="{GOLD}" stroke-width="4"/>')
    o.append(f'<path d="M{xs[-1]} {y+16} C{xs[-1]} {y+52}, {xs[0]} {y+52}, {xs[0]} {y+16}" fill="none" stroke="{MUTE}" stroke-width="1.4" stroke-dasharray="4 4" marker-end="url(#ar)"/>')
    o.append(f'<defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{MUTE}"/></marker></defs>')
    for i, x in enumerate(xs):
        o.append(f'<circle cx="{x}" cy="{y}" r="15" fill="{GOLD if i == 1 else INK}" stroke="#fff" stroke-width="3"/>')
        o.append(f'<text x="{x}" y="{y+4.5}" text-anchor="middle" style="font:700 12px var(--body);fill:{"#1A1405" if i == 1 else "#fff"}">{i+1}</text>')
    o.append(f'<text x="{(xs[0]+xs[-1])/2}" y="{y+56}" text-anchor="middle" class="ax">won and lost reasons retrain the model every month</text>')
    o.append("</svg>")
    return "".join(o)


def dots():
    """300 accounts with Sangam, 300 matched without."""
    o = ['<svg viewBox="0 0 420 118" role="img" aria-label="300 accounts with Sangam and 300 matched accounts without">']
    for side in range(2):
        x0 = 0 if side == 0 else 222
        for k in range(300):
            r_, c_ = divmod(k, 25)
            x, y = x0 + 4 + c_ * 7.8, 4 + r_ * 7.8
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.7" fill="{GOLD if side == 0 else BASE}"/>')
    o.append(f'<text x="0" y="114" class="lab">300 with Sangam</text><text x="222" y="114" class="lab">300 matched, without</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- doc 2 charts
def precision():
    rows = [("Sangam", "three detectors, ranked", 25.0, True), ("Popularity", "best sellers it lacks", 14.2, False),
            ("Co-purchase rules", "bought together before", 12.9, False)]
    W, rowh, x0, x1 = 330, 34, 112, 292
    o = [f'<svg viewBox="0 0 {W} {rowh*3+8}" role="img" aria-label="Precision of each rep\'s top 10: Sangam 25%, popularity 14%, co-purchase 13%">']
    for i, (n, sub, v, me) in enumerate(rows):
        y = 6 + i * rowh
        w = (x1 - x0) * v / 25.0
        o.append(f'<text x="0" y="{y+11}" style="font:700 10px var(--body);fill:{INK}">{n}</text><text x="0" y="{y+23}" class="ax">{sub}</text>')
        o.append(f'<rect x="{x0}" y="{y+4}" width="{x1-x0}" height="14" rx="4" fill="#F1F3EF"/>')
        o.append(f'<rect x="{x0}" y="{y+4}" width="{w:.1f}" height="14" rx="4" fill="{GOLD if me else BASE}"/>')
        o.append(f'<text x="{W}" y="{y+16}" text-anchor="end" style="font:600 13px Fraunces,serif;fill:{GOLDT if me else INK}">{round(v)}%</text>')
    o.append("</svg>")
    return "".join(o)


CAL = [(0.69, 0.64), (1.08, 0.86), (1.52, 1.36), (1.90, 1.62), (2.67, 2.18), (4.13, 3.04), (5.16, 4.55), (5.35, 4.84),
       (10.36, 8.31), (20.70, 16.27)]


def calibration():
    W, H, x0, y0, top = 236, 206, 30, 8, 25.0
    pw, ph = W - x0 - 8, H - y0 - 34
    X = lambda v: x0 + v / top * pw
    Y = lambda v: y0 + ph - v / top * ph
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Calibration: predicted against observed purchase rate in 10 bins">']
    for t in range(0, 26, 5):
        o.append(f'<line class="gl" x1="{x0}" x2="{x0+pw}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/><text class="ax" x="{x0-5}" y="{Y(t)+3:.1f}" text-anchor="end">{t}%</text>')
        o.append(f'<text class="ax" x="{X(t):.1f}" y="{y0+ph+12}" text-anchor="middle">{t}%</text>')
    o.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(top)}" y2="{Y(top)}" stroke="{MUTE}" stroke-width="1" stroke-dasharray="4 4"/>')
    pts = " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in CAL)
    o.append(f'<polyline points="{pts}" fill="none" stroke="{GOLD}" stroke-width="2"/>')
    for a, b in CAL:
        o.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="3.6" fill="#fff" stroke="{GOLDT}" stroke-width="1.6"/>')
    o.append(f'<text class="ax" x="{x0+pw}" y="{y0+ph+26}" text-anchor="end">predicted chance of purchase</text>')
    o.append(f'<text class="ax" x="{X(14.5):.1f}" y="{Y(17.6):.1f}" transform="rotate(-37 {X(14.5):.1f} {Y(17.6):.1f})">perfect calibration</text>')
    o.append(f'<text class="ax" x="{x0+4}" y="{y0+8}">observed</text>')
    o.append("</svg>")
    return "".join(o)


POWER = {  # lift: (ancova revenue 6m, new category 6m, new category 4m)
    0: (4, 5, 5), 5: (7, 20, 15), 10: (11, 51, 34), 15: (15, 81, 58), 20: (20, 96, 81), 25: (27, 100, 94),
    30: (34, 100, 99), 40: (48, 100, 100), 50: (62, 100, 100)}


def power():
    W, H, x0, y0 = 340, 226, 30, 10
    pw, ph = W - x0 - 78, H - y0 - 36
    X = lambda l: x0 + l / 50 * pw
    Y = lambda p: y0 + ph - p / 100 * ph
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Chance the pilot detects a true lift, by size of lift and metric">']
    for p in range(0, 101, 20):
        st = ' style="stroke:#C9A040;stroke-dasharray:3 3"' if p == 80 else ""
        o.append(f'<line class="gl" x1="{x0}" x2="{x0+pw}" y1="{Y(p):.1f}" y2="{Y(p):.1f}"{st}/>'
                 f'<text class="ax" x="{x0-5}" y="{Y(p)+3:.1f}" text-anchor="end">{p}%</text>')
    for l in range(0, 51, 10):
        o.append(f'<text class="ax" x="{X(l):.1f}" y="{y0+ph+12}" text-anchor="middle">{"+" if l else ""}{l}%</text>')
    o.append(f'<text class="ax" x="{x0+pw}" y="{y0+ph+26}" text-anchor="end">true lift from Sangam</text>')
    series = [(1, GOLD, "", "New category, 6 months"), (2, GOLD, "5 4", "New category, 4 months"), (0, BASE, "", "Rupees per account")]
    for idx, col, dash, name in series:
        pts = " ".join(f"{X(l):.1f},{Y(v[idx]):.1f}" for l, v in POWER.items())
        o.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.2" stroke-dasharray="{dash}" stroke-linejoin="round"/>')
    o.append(f'<circle cx="{X(15):.1f}" cy="{Y(81):.1f}" r="4.5" fill="{GOLD}" stroke="#fff" stroke-width="2"/>')
    o.append(f'<line x1="{X(15)+4:.1f}" y1="{Y(81)+3:.1f}" x2="{X(22)-2:.1f}" y2="{Y(66)-3:.1f}" stroke="{MUTE}" stroke-width="1"/>')
    o.append(f'<text class="lab" x="{X(22):.1f}" y="{Y(66)+3:.1f}">+15% lift: caught 81%</text>')
    # end labels
    o.append(f'<text class="lab" x="{x0+pw+6}" y="{Y(100)+3:.1f}">New category,</text><text class="lab" x="{x0+pw+6}" y="{Y(100)+14:.1f}">6 or 4 months</text>')
    o.append(f'<text class="lab" x="{x0+pw+6}" y="{Y(62)+3:.1f}" style="fill:{SOFT}">Rupees per</text><text class="lab" x="{x0+pw+6}" y="{Y(62)+14:.1f}" style="fill:{SOFT}">account</text>')
    o.append(f'<text class="ax" x="{X(50):.1f}" y="{Y(80)-4:.1f}" text-anchor="end" style="fill:{GOLDT}">80% sure to catch it</text>')
    o.append("</svg>")
    return "".join(o)


def scale():
    runs = sorted(BENCH["runs"], key=lambda r: r["accounts"])
    big = runs[-1]
    W, H, x0, y0 = 340, 196, 30, 14
    pw, ph = W - x0 - 14, H - y0 - 36
    top = 30
    X = lambda a: x0 + a / big["accounts"] * pw
    Y = lambda s: y0 + ph - s / top * ph
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Nightly scoring and routing time against number of accounts">']
    for t in range(0, top + 1, 10):
        o.append(f'<line class="gl" x1="{x0}" x2="{x0+pw}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/><text class="ax" x="{x0-5}" y="{Y(t)+3:.1f}" text-anchor="end">{t} s</text>')
    for k in range(0, 41, 10):
        o.append(f'<text class="ax" x="{X(k*1000):.1f}" y="{y0+ph+12}" text-anchor="middle">{k}k</text>' if k else
                 f'<text class="ax" x="{X(0):.1f}" y="{y0+ph+12}" text-anchor="middle">0</text>')
    o.append(f'<text class="ax" x="{x0+pw}" y="{y0+ph+26}" text-anchor="end">accounts</text>')
    pts = " ".join(f"{X(r['accounts']):.1f},{Y(r['seconds']['nightly_score_route']):.1f}" for r in runs)
    o.append(f'<polyline points="{pts}" fill="none" stroke="{GOLD}" stroke-width="2.4"/>')
    for r in runs:
        s = r["seconds"]["nightly_score_route"]
        lab = f"{s:.1f} s" if s < 10 else f"{round(s)} s"
        o.append(f'<circle cx="{X(r["accounts"]):.1f}" cy="{Y(s):.1f}" r="4.2" fill="{GOLD}" stroke="#fff" stroke-width="2"/>')
        o.append(f'<text class="lab" x="{X(r["accounts"]):.1f}" y="{Y(s)-9:.1f}" text-anchor="middle">{lab}</text>')
    o.append("</svg>")
    return "".join(o)


def scale_table():
    rows = []
    for r in sorted(BENCH["runs"], key=lambda r: r["accounts"]):
        s = r["seconds"]
        fmt = lambda v: (f"{v/60:.1f} min" if v >= 90 else (f"{v:.1f} s" if v < 10 else f"{round(v)} s"))
        rows.append(f'<tr><td><b>{r["accounts"]:,}</b></td><td class="r">{r["invoice_lines"]/1e5:.1f} lakh</td><td class="r">{fmt(s["unify"])}</td>'
                    f'<td class="r">{fmt(s["features"])}</td><td class="r">{fmt(s["train_validate"])}</td><td class="r"><b>{fmt(s["nightly_score_route"])}</b></td>'
                    f'<td class="r">{fmt(r["pipeline_seconds"])}</td><td class="r">{r["peak_memory_gb"]:.1f} GB</td></tr>')
    return "".join(rows)


MARKERS = dict(streams_dark=lambda: streams(True), streams_light=lambda: streams(False, h=380), growth=growth, ring=ring,
               loop=loop, dots=dots, precision=precision, calibration=calibration, power=power, scale=scale,
               scale_table=scale_table)


def fill(html):
    html = re.sub(r"<!--@(\w+)-->", lambda m: MARKERS[m.group(1)](), html)
    html = re.sub(r"(?<=[A-Za-z])'(?=[A-Za-z])", "\u2019", html)   # typographic apostrophes
    return re.sub(r"(?<=s)'(?=[\s,.;:)])", "\u2019", html)


def build(name, out_name, title):
    src = (HERE / name).read_text(encoding="utf-8")
    html = fill(src)
    tmp = HERE / ("_" + name)
    tmp.write_text(html, encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME)
        pg = b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(tmp.as_uri())
        pg.wait_for_load_state("networkidle")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(600)
        over = pg.evaluate("""[...document.querySelectorAll('.page')].map((p,i)=>{ if(p.classList.contains('cover')) return null;
            const box=p.getBoundingClientRect(); const lim=box.bottom - 18*96/25.4; let worst=0, who='';
            p.querySelectorAll('*').forEach(e=>{ if(e.closest('.foot')||e.closest('.art')) return; const r=e.getBoundingClientRect();
              if(r.height>0 && r.bottom>lim+1 && r.bottom-lim>worst){worst=r.bottom-lim; who=(e.className||e.tagName)+': '+(e.textContent||'').trim().slice(0,40)} });
            return worst>0?`page ${i+1}: ${worst.toFixed(0)}px past the footer line (${who})`:null}).filter(Boolean)""")
        n = pg.evaluate("document.querySelectorAll('.page').length")
        pdf = OUT / out_name
        pg.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True)
        b.close()
    tmp.unlink()
    print(f"{out_name}: {n} pages, {pdf.stat().st_size/1024:.0f} KB", "| errors:", errs or "none")
    for o in over:
        print("  OVERFLOW", o)
    try:
        import fitz
        d = fitz.open(str(pdf)); d.set_metadata({"title": title, "author": "Team ALL STARS", "subject": "SANGAM, CNL x E-Cell IIT Bombay, problem statement 1"})
        d.saveIncr(); d.close()
    except Exception as e:
        print("  metadata not set:", e)


if __name__ == "__main__":
    which = sys.argv[1:] or ["1", "2"]
    if "1" in which:
        build("problem-and-approach.html", "SANGAM-Problem-and-Approach.pdf", "Sangam: the problem, and how we solve it")
    if "2" in which:
        build("how-it-works.html", "SANGAM-How-It-Works.pdf", "Sangam: how it works")
