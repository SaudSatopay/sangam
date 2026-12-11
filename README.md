# Sangam

An account-intelligence engine for Creative Newtech (CNL). Built for the CNL × E-Cell IIT Bombay hackathon, problem statement 1: wallet share and solution selling. Finalist, jury round 12 December 2026.

Sangam merges every CNL division's view of a customer into one account, finds products and half-bought solutions the customer is likely to need next, gives each opportunity one owner and a clock, and measures the result with a controlled pilot.

**Live prototype:** https://sangam-prototype-omega.vercel.app (synthetic data)

## What's here

| Folder | What it is |
|---|---|
| `app/` | The working prototype, offline: views for the salesperson, sales head, account, region, engine and partners, plus a one-click narrated story (`story.js`, press `P`). Open `app/index.html` in a browser; no server needed. |
| `engine/` | The Python engine: synthetic world generator, record matching, three detectors, recipe miner, what-if re-scoring, pilot sizing and scale benchmark. Writes `app/data/sangam-data.js` and `engine/REPORT.md`. |
| `finale/` | Finale deck (`sangam-finale.html`, exported to `finale/out/`), explainer PDFs (`finale/docs/`), pitch script, run sheet and Q&A preparation. |
| `deck/` | Round 1 deck. |
| `tools/` | `build_deck.py`: HTML deck to PDF and PPTX with speaker notes. |

## Run it

```bash
# rebuild every engine number (about 20 seconds, seed 42, byte-identical output)
pip install numpy pandas scikit-learn lightgbm
python engine/run.py

# scale benchmark (2,000 to 40,000 accounts)
python engine/bench.py 1 2.5 5 10 20

# finale deck to PDF and PPTX (needs Chrome, PyMuPDF, Pillow, python-pptx)
python tools/build_deck.py finale/sangam-finale.html --name SANGAM-Finale-Deck --title "SANGAM, Creative Newtech finale, Team ALL STARS" --what all

# explainer PDFs (needs Playwright with Chromium)
python finale/docs/build.py
```

## About the numbers

All model numbers come from a synthetic world: 2,000 accounts, 36 months, 5 divisions. They show that the pipeline and the measurement run end to end; they are not evidence of accuracy on CNL's customers. Business figures are sourced from CNL's public filings and cited on the last slide of the deck. Every number in the deck and documents is labelled Sourced, Simulated, Target or Illustrative.

## Team ALL STARS

Saud Satopay, Harsh Mishra, Parva Panchal
