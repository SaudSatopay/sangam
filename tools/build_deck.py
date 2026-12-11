"""Build a deck: HTML -> PDF (headless Chrome) -> PNG QA renders + contact sheet -> image-per-slide PPTX with notes.

Usage:
    python tools/build_deck.py firstcheq-agla/deck/agla-deck.html --name AGLA-Pitch-Deck --title "AGLA · Build It With AI" [pdf|pptx|all]

Reads <deck>/notes.json (a JSON array, one string per slide) for speaker notes.
Needs: Chrome or Edge, PyMuPDF (fitz), Pillow, python-pptx.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

import fitz
from PIL import Image

CHROME = [
    os.environ.get("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def chrome():
    for c in CHROME:
        if c and Path(c).exists():
            return c
    sys.exit("Chrome or Edge not found; set CHROME_PATH")


def render_pdf(html, pdf):
    pdf.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="dk"))
    out = tmp / "deck.pdf"
    cmd = [chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
           "--run-all-compositor-stages-before-draw", "--virtual-time-budget=30000",
           f"--user-data-dir={tmp / 'profile'}", f"--print-to-pdf={out}", html.as_uri()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
    shutil.copyfile(out, pdf)
    shutil.rmtree(tmp, ignore_errors=True)
    doc = fitz.open(pdf)
    n = doc.page_count
    fonts = sorted({f[3] for p in doc for f in p.get_fonts()})
    doc.close()
    print(f"PDF  {pdf.name} · {n} pages · {pdf.stat().st_size / 1e6:.2f} MB")
    print("     fonts:", ", ".join(fonts))
    return n


def qa_pngs(pdf, qa, width=1600):
    qa.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf)
    ims = []
    for i, p in enumerate(doc):
        z = width / p.rect.width
        pix = p.get_pixmap(matrix=fitz.Matrix(z, z))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        im.save(qa / f"p{i + 1:02d}.png")
        ims.append(im.resize((420, int(420 * im.height / im.width))))
    cols = 3
    rows = (len(ims) + cols - 1) // cols
    h = ims[0].height
    sheet = Image.new("RGB", (cols * 420 + (cols + 1) * 10, rows * h + (rows + 1) * 10), (90, 90, 96))
    for k, im in enumerate(ims):
        sheet.paste(im, (10 + (k % cols) * 430, 10 + (k // cols) * (h + 10)))
    sheet.save(qa / "sheet.jpg", quality=88)
    print(f"QA   {qa} · sheet.jpg + {len(ims)} page PNGs")


def build_pptx(pdf, pptx, notes_file, title, width=2560):
    from pptx import Presentation
    from pptx.util import Emu
    notes = json.loads(notes_file.read_text(encoding="utf-8")) if notes_file.exists() else []
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)  # 13.333 x 7.5 in
    blank = prs.slide_layouts[6]
    doc = fitz.open(pdf)
    tmp = Path(tempfile.mkdtemp(prefix="dkp"))
    for i, p in enumerate(doc):
        z = width / p.rect.width
        pix = p.get_pixmap(matrix=fitz.Matrix(z, z))
        img = tmp / f"s{i + 1:02d}.jpg"
        Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(img, quality=90, optimize=True)
        s = prs.slides.add_slide(blank)
        pic = s.shapes.add_picture(str(img), 0, 0, prs.slide_width, prs.slide_height)
        text = p.get_text().strip().split("\n")
        alt = " ".join(t.strip() for t in text[:14] if t.strip())[:240]
        pic._element.nvPicPr.cNvPr.set("descr", alt)
        pic._element.nvPicPr.cNvPr.set("name", f"Slide {i + 1}")
        if i < len(notes) and notes[i]:
            s.notes_slide.notes_text_frame.text = notes[i]
    cp = prs.core_properties
    cp.title = title
    cp.author = "Team ALL STARS"
    cp.last_modified_by = "Team ALL STARS"
    prs.save(pptx)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"PPTX {pptx.name} · {len(prs.slides)} slides · {pptx.stat().st_size / 1e6:.2f} MB · notes on {sum(1 for n in notes if n)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--name", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--what", default="all", choices=["all", "pdf", "pptx"])
    a = ap.parse_args()
    html = Path(a.html).resolve()
    deck = html.parent
    pdf = deck / "out" / f"{a.name}.pdf"
    if a.what in ("all", "pdf"):
        n = render_pdf(html, pdf)
        qa_pngs(pdf, deck / "qa")
    if a.what in ("all", "pptx"):
        build_pptx(pdf, deck / "out" / f"{a.name}.pptx", deck / "notes.json", a.title)
