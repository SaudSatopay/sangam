# RUNSHEET · SANGAM live demo · driver: Harsh · narrator: Parva

**Setup:** demo laptop, Chrome, `cnl-ps1/app/index.html`, full screen (F11), zoom 100%. No internet needed.
**Backup:** the hosted copy at https://sangam-prototype-omega.vercel.app (needs internet; same app, fresh state per browser), then deck slides 10 and 11 (screenshots of these screens), then the recorded video on the laptop desktop and Parva's phone.
**Keys:** `P` play the story (below) · `0` Why Sangam (problem and fix board, for Q&A; `←`/`→` there flips Today and With Sangam) · `1` My day · `2` Account · `3` Region · `4` Engine (backtest, recipe book, scale, pilot sizing) · `5` Partners (partner edition) · `W` Priya's phone (WhatsApp digest) · `L` receipts drawer · `S` play the signal · `D` +1 day · `R` twice reset (second press within 3 s) · `←`/`→` switch the detail-panel tabs (Recipe, Why now, Quote, Team) · `↑`/`↓` move through the list · `Esc` skip the signal, close the quote, the phone or the receipts · `Ctrl K` or `/` search (Q&A only). The same controls sit in the floating dock at the bottom: date, Play the story, +1 day, Play today's signal, Phone, Receipts, Search, Reset. Changing view plays a one-second colour sweep; let it finish before the next key.
**Before the slot:** press `R` twice. My day reads a big gold **8** with "opportunities, ranked for Priya.", no Shree Infotech row, a dashed "A signal came in overnight" hint under the list, and the gold, pulsing "Play today's signal" button in the dock.

Never type on stage. Every beat is a key or a click on a named row.

## The one-click story (`P`)

A full-screen, narrated walk through the problem and the solution on the simulated Shree Infotech account: nine scenes, about 83 seconds if left to play. Open it with `P`, the "Play the story" button in the dock, or the gold button on Why Sangam. A link that opens it directly: `index.html?story=1`.

| Scene | Shows | Brief point |
|---|---|---|
| Problem | Five division silos; three sell to Shree Infotech, each sees only its slice | |
| Signal | The tender for 12 school labs; three teams could each sell a piece; nobody sees the whole job | |
| Unify | Three records stream into one account by GSTIN; 8,113 records become 2,033 accounts | 1 |
| Detect | Smart lab ring, 2 of 5; three missing pieces scored 24.9%, 29.7%, 24.9%; combined 0.60, calibrated 69% | 2 |
| Rank | 69% × ₹4.71 L = ₹3.24 L; tops Priya's list; the Hyderabad CCTV decoy (₹1,388) falls below the ₹2,000 floor | 2 |
| Route | Priya owns it, Divya and Ishita co-own (60/20/20); two overlapping suggestions merge in; the 48 h clock | 3 |
| Work | WhatsApp digest (mock); Accept; the draft bill of materials, ₹32.88 L; a receipt | 4 |
| Prove | 1,082 accounts split into 300 with and 300 without; 81% power for +15%; Scale / Iterate / Stop | 5 |
| Scale | 40,000 accounts flow through the engine to the same 40 reps in 24 s; end card | 4 |

Controls inside the story: `→` or `PageDown` next scene (a presenter clicker works), `←` back, `Space` pause and resume, `Esc` close, click a scene name to jump. On the end card, "Open the live prototype" goes to My day (then `S` plays the signal as in beat 2).

**Where it fits:** either open the demo with it (Parva narrates over it or lets the captions carry it, then Harsh goes to beat 2), or keep it as the first fallback if the live demo misbehaves: it runs offline from the same file. It costs about 80 seconds, so if it goes in, cut the same time elsewhere; it covers the ground of beats 2 to 4.

| # | Do | Screen shows | Say |
|---|---|---|---|
| 1 | Already on **My day** | Big gold **8**, "opportunities, ranked for Priya." Ranked rows, each with a five-thread division glyph, value, chance to win and a clock chip; the selected row's detail panel on the right, open on its Recipe tab | "This is Priya's morning in Pune. Her list, ranked, across every division's products, not just hers." |
| 2 | Press **S** | Full-screen signal: the tender card, then five coloured division streams flow into one account (Unify), the Smart lab ring shows 2 of 5 with 69% and ₹32.9 L (Detect), the route to Priya 60%, Divya 20%, Ishita 20% (Route), a 48-hour clock (Clock); a gold comet lands on rank 1 and the big number rolls from 8 to 9 | "A signal lands. Matched by GSTIN. The Smart lab recipe, roles missing. An owner, a clock. Now it's on her list." One line per step; the whole thing runs about 6 seconds. If time is short, `Esc` jumps to the end. |
| 3 | Row is selected; point at the panel, then press **→** once to **Why now**. Click the switch beside the tender reason, wait 2 seconds, click it again | Recipe tab: the ring, 2 of 5 core pieces from CNL. **→** Why now: a gold box "69% chance to win" above the reasons, each with its source and a switch. Tender off: the reason strikes through, the number rolls to **26%**, the bar shrinks, "−43 points without the tender". Back on: 69% | "What CNL already sold, what's missing. Why it's here. Switch off the tender and the model scores it again: 26%. Switch it back. Every reason is real and checkable." Leave every switch on before beat 4. |
| 4 | Press **W**. Tap **Accept** under Shree Infotech. Press **L**. Then **Esc** | A phone slides up: "Sangam, CNL sales" WhatsApp chat, the morning message, Shree Infotech tagged "New overnight" with Accept / Not now / Open. Accept: Priya's green bubble, then "Done. Divya B. and Ishita P. notified, credit split recorded"; the row becomes Accepted. **L**: the receipts drawer slides in from the right, "0 messages sent to customers", the newest receipt "Accepted on WhatsApp" on top, the engine's Raised / Routed / Merged receipts below, each with Data used, Rule, Sent outside CNL: Nothing, and a hash that seals the previous one | "Priya doesn't need a new app. This is her WhatsApp digest. One tap accepts it; co-owners are told, the credit split is recorded. And every action leaves a receipt: who, which data, which rule. Sent to customers: nothing." |
| 5 | Press **3**, then **D** three times (pause 1 second between), then click **Reassign** on the top row | Region West: the clock dial, one ring per rep. With each D a gold hand sweeps the dial, the dots slide clockwise and change colour (amber reminder, red with the sales head, ringed red reassigned); the date in the dock flips to 11 Dec | "The sales head's screen. Every clock in one place. When nobody acts, it escalates by itself. One click reassigns with a fresh clock." |
| 6 | Press **5** | Partners: "Recipes are shared. Customers never are." A paper-coloured partner portal for Aarav Electronics Traders, Bengaluru: a dark strip "You see your own customers only", its customer Mangal Polymers with four gaps (Campus Wi-Fi 50% bought, AMC, desktops), each with "Ask CNL to quote"; the flywheel; the earnings calculator (assumptions) | "The same engine as a paid tool for CNL's partners. This partner sees gaps in its own customers and asks CNL to quote. It never sees another partner's accounts, prices or margins. Recipes are shared; customers never are." Optional: click one "Ask CNL to quote". Hand back to Harsh. |
| 7 | Optional, Q&A only: press **4** and scroll | 1.8× backtest, then the recipe book (constellation lights each found bundle in turn; hover a bundle), measured scale chart with world-size buttons, pilot power curves with a lift slider | Use for "how did it find recipes", "does it scale", "can the pilot detect anything". |
| 8 | Optional, Q&A only: press **2**, click **Mangal Polymers Ltd** | Verdict "Partner first.": routed through the partner, no direct pitch | "Here's where it stays quiet. A partner serves this customer, so SANGAM routes through the partner." |
| end | Press **R** twice after the pitch, before Q&A | Reset; toast confirms | |

**Latency lines:** the signal runs about 6 seconds; Parva says one line per step as each label lights up. `Esc`, `Space` or the Skip button jumps to the end. Changing view takes about one second (the colour sweep, then the headline stretches in); the region dots take about one second to slide. Numbers roll for about a second when they first appear.

## Judge five-beat (if a judge says "show me it's real")

| Beat | Do | Point |
|---|---|---|
| J1 · an unfamiliar case | Press `Ctrl K` and type what the judge says (an account name or a city), or use the dropdown at top right of the Account tab. Or click any row on My day (`↑`/`↓` also move through the list) | Every row has reasons and a bill of materials, not just the rehearsed one |
| J2 · it stays quiet | Account tab buttons: Mangal Polymers Ltd (partner-served) or Ishan Infra Pvt Ltd (signal, no opportunity: only 25% of the surveillance recipe comes from CNL, below the 40% rule, and the expected value is below the floor) | It doesn't cry wolf |
| J3 · it asks instead of guessing | Engine tab, Unify line: 21 records sent to a person | Ambiguous matches are never auto-merged |
| J6 · a reason that doesn't matter | Why now on the hero: switch off "recipe progress" only | "No change": the calibrated score is flat there. We show it rather than hide it |
| J4 · what a keyword system misses | Shree Infotech: laptops + cabling + a tender = a lab, though no one ordered a lab | Recipes see the solution across divisions |
| J5 · one loop on a second screen | Open a second Chrome window on the same file, Region tab. In the first, Accept a row | The second window updates by itself (shared local state). Check this once at T-15 on the demo laptop |

## If things break

- Wrong state: `R` twice, then the beat's key.
- A live beat misbehaves and there's no time to recover: press `P` and let the story tell it, then `Esc`.
- A key does nothing: a dialog may be open. Press `Esc`, then the key.
- App won't open: if the venue Wi-Fi works, open https://sangam-prototype-omega.vercel.app (it starts fresh, so press `S` to begin from beat 2). Otherwise deck slides 10 and 11: "Same screens, captured from the prototype this morning."
- Judges want to try it later: give them the link https://sangam-prototype-omega.vercel.app. Each browser gets its own demo; nothing they click touches the stage laptop.
- Never click twice while a step runs. Never bluff a broken step.
