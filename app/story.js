/* Sangam story mode: a one-click, narrated walk through the problem and the solution,
   on the simulated hero account. Every number is read from window.SANGAM. */
"use strict";
(() => {
if (!D || !HERO || !ACC[HERO.account_id]) return;

const SW = 1280, SH = 720;
const A = ACC[HERO.account_id];
const short = n => String(n || "").replace(/\s+(Pvt\.?\s*Ltd\.?|Private Limited|Ltd\.?|Limited)$/i, "");
const pct = (x, d = 0) => `${inr(x * 100, d)}%`;
const L2 = v => v >= 100 ? L(v) : `₹${inr(v, 2)} L`;
const capF = s => String(s || "").replace(/^./, c => c.toUpperCase());
const low = n => String(WORDS[n] || n).toLowerCase();
const first = REP_NAME.split(" ")[0];

/* ---------- the data behind the story ---------- */
const U = D.unify || {};
const ex = (U.examples || []).find(e => e.account_id === A.id);
const recs = ex?.variants || [];
const sig = D.demo?.signal_event || {};
const sm = /^Won an? (.+?) tender for (.+)$/i.exec(sig.text || "") || [];
const issuer = sm[1] || "", what = sm[2] || sig.text || "";
const labs = /\((\d+) labs?\)/.exec(HERO.title || "")?.[1] || "";
const schools = /(\d+)\s+(?:government\s+)?schools/i.exec(what)?.[1] || labs;
const cov = (A.recipes || []).find(r => r.recipe === HERO.recipe);
const core = roleRows(HERO.recipe, cov?.owned).filter(r => r.core);
const have = core.filter(r => r.has).length;
const pr = HERO.p_roles || {};
const miss = HERO.categories || [];
const raw = 1 - miss.reduce((m, c) => m * (1 - (pr[c] || 0)), 1);
const nGaps = /fitted on ([\d,]+)/.exec([].concat(D.backtest?.notes || []).join(" "))?.[1] || "";
const rname = recipeName(HERO.recipe);
const spend = A.division_spend_lakh || {};
const spendTot = Object.values(spend).reduce((a, b) => a + b, 0);
const nDiv = Object.keys(spend).filter(k => spend[k] > 0).length;
const by = {};
(A.timeline || []).forEach(e => { const d = did(e.division), x = (by[d] = by[d] || {}), c = (x[e.category] = x[e.category] || {q: 0, v: 0}); c.q += e.qty || 0; c.v += e.value_lakh || 0; });
const SAYS = {laptop: q => `${inr(q)} laptops`, desktop: q => `${inr(q)} desktops`, cabling: q => `Cabling, ${inr(q)} sites`, m365: q => `${inr(q)} licences`};
const silos = DIVS.map(d => {
  const top = Object.entries(by[d] || {}).sort((x, y) => y[1].v - x[1].v)[0];
  return {d, none: !top, v: spend[d] || 0, say: top ? (SAYS[top[0]] ? SAYS[top[0]](top[1].q) : catName(top[0])) : "Nothing"};
});
const bom = HERO.bom || [];
const COULD = {ifp: q => `${inr(q)} interactive panels`, wifi_ap: q => `${inr(q)} Wi-Fi access points`, amc: q => `AMC on ${inr(q)} devices`};
const could = b => COULD[b.category] ? COULD[b.category](b.qty) : `${inr(b.qty)} ${catName(b.category)}`;
const bomOf = c => bom.find(b => b.category === c);
const dc = D.demo?.decoy_case || {};
const dcR = [...String(dc.why || "").matchAll(/₹([\d,]+)/g)].map(m => +m[1].replace(/,/g, ""));
const dcEv = dcR[0] || 0, dcFloor = dcR[1] || 2000;
const dcCity = /\(([^)]+)\)/.exec(dc.signal || "")?.[1] || "";
const dcWhat = /tender for (.+?)(?: at | in |$)/i.exec(dc.signal || "")?.[1] || "a";
const plist = allOpps().filter(o => repName(o.owner) === REP_NAME && !["lost", "not_now", "won"].includes(o.status)).sort((a, b) => b.ev_lakh - a.ev_lakh).slice(0, 10);
const evMax = plist[0]?.ev_lakh || 1;
const team = [HERO.owner, ...(HERO.co_owners || [])].map((n, i) => {
  const r = REPS[repName(n)] || {}, cs = HERO.credit_split || {};
  return {n: repName(n), d: r.division, role: i ? "Co-owner" : "Owner", cr: cs[n] ?? cs[repName(n)] ?? 0};
});
const merges = (HERO.history || []).map(h => /Merged overlapping (OP-\d+) \(([^,]+), ([^)]+)\)/.exec(h.event || "")).filter(Boolean).map(m => ({id: m[1], what: m[2], div: m[3]}));
const RSN = {tender: () => `Tender for labs in ${schools} schools`, division: () => `Already buys from ${low(nDiv)} CNL divisions`, recipe: () => `Owns ${have} of ${core.length} core pieces`};
const reasons = (HERO.reasons || []).map(r => ({t: RSN[r.driver] ? RSN[r.driver]() : r.text, c: r.contribution || 0}));
const P = D.pilot || {};
const arm = P.design?.arm || 300, pool = P.m6?.pool || P.m4?.pool || 0, sims = P.design?.sims || 0;
const pw15 = (P.m6?.rows || []).find(r => Math.abs(r.lift - .15) < 1e-6)?.power_new_category || 0;
const regions = (P.design?.regions || []).join(" and ");
const runs = D.scale?.runs || [], big = runs[runs.length - 1] || {};
const nightly = Math.round(big.seconds?.nightly_score_route || 0), bigAcc = big.accounts || 0, bigReps = big.reps || 0;
const rcpt = fnv(`${HERO.id}|accepted|${REP_NAME}|${D.meta?.today || ""}`);

/* ---------- scenes ---------- */
const SC = [
  {tab: "Problem", kick: "The problem", dur: 8500,
   say: `${short(A.name)} buys from ${low(nDiv)} of CNL's five divisions. Each sales team sees only its own slice.`,
   sub: "A simulated account. Every number in this story comes from the prototype's synthetic data."},
  {tab: "Signal", kick: "The problem", dur: 8500,
   say: `Then it wins a tender for labs in ${schools} schools. ${capF(low(bom.length))} teams could each sell a piece. Nobody sees the whole job.`,
   sub: `Tender won ${isoDay(sig.day)}. Source: ${sig.source || "public tender portal"}.`},
  {tab: "Unify", kick: "Brief point 1: model the data", dur: 9000,
   say: `Step 1, Unify. ${capF(low(recs.length))} division records, matched on GSTIN, name and city, become one account.`,
   sub: `Across all accounts, ${inr(U.raw_records)} records became ${inr(U.unified_accounts)} accounts, with ${U.precision}% of merges correct.`},
  {tab: "Detect", kick: "Brief point 2: detect the opportunity", dur: 10000,
   say: `Step 2, Detect. A ${rname.toLowerCase()} needs ${low(core.length)} core pieces. CNL sold ${low(have)}. The model scores the ${low(miss.length)} that are missing.`,
   sub: "Every chance is calibrated: of gaps scored at 30%, about 30% go on to buy."},
  {tab: "Rank", kick: "Brief point 2: detect the opportunity", dur: 9500,
   say: `Ranked by expected margin, it goes straight to the top of ${first}'s list. A decoy tender falls below the floor and is never raised.`,
   sub: `Nothing is raised below a 5% chance or ₹${inr(dcFloor)} of expected margin. Ten opportunities per rep, at most.`},
  {tab: "Route", kick: "Brief point 3: capture and route", dur: 9500,
   say: `Step 3, Route. One owner, ${low(team.length - 1)} co-owners and an agreed credit split. A 48-hour clock starts.`,
   sub: `${capF(low(merges.length))} overlapping suggestions from other divisions were merged into this one. If the clock runs out, the sales head sees it.`},
  {tab: "Work", kick: "Brief point 4: a working tool for the salesperson", dur: 9500,
   say: `Step 4, Work. ${first} gets it at 9 a.m. with the reasons. One tap accepts it and drafts the bill of materials.`,
   sub: "The WhatsApp digest is a mock. Every action leaves a receipt with its data and its rule."},
  {tab: "Prove", kick: "Brief point 5: prove it works", dur: 9500,
   say: `Step 5, Prove. ${arm} accounts with Sangam against ${arm} matched accounts without, for six months. The stop rule is written first.`,
   sub: `Simulated: a real +15% lift is caught in ${pct(pw15)} of ${inr(sims)} simulated pilots by month 6.`},
  {tab: "Scale", kick: "Brief point 4: scales without headcount", dur: 9000,
   say: `And it runs every night, for every account: ${inr(bigAcc)} accounts scored and routed in ${nightly} seconds, with the same ${bigReps} reps.`,
   sub: "Measured on synthetic data, on one desktop."},
];

/* data-in / data-out: the scenes an element is shown in; data-dl: its delay (ms) in its first scene */
const F = (i, dl, out) => ` data-in="${i}" data-dl="${dl}"${out != null ? ` data-out="${out}"` : ""}`;
const CN = (to, from, fmt, s, dl, dur) => ` data-cnt="${to}" data-c0="${from}" data-fmt="${fmt}" data-cs="${s}" data-cdl="${dl}" data-cdur="${dur}"`;

/* ---------- layer A: the problem, the signal, unify ---------- */
function layerA(){
  const cx = i => 176 + 232 * i;
  const SY = {eit: 150, net: 225, sur: 300, dcp: 375, sws: 450};
  const thr = silos.map((s, i) => `<path class="a-th${s.none ? " nil fx o" : " dr"}" pathLength="1" d="M640 440C640 420 ${cx(i)} 428 ${cx(i)} 398" style="--c:${HEX[s.d]}"${F(0, 900 + i * 110, 2)}/>`).join("");
  const sgl = silos.map((s, i) => bom.some(b => did(b.division) === s.d) ? `<path class="a-sg fx o" d="M640 440C640 420 ${cx(i)} 428 ${cx(i)} 398"${F(1, 1100 + i * 140, 2)}/>` : "").join("");
  const walls = [0, 1, 2, 3].map(j => `<path class="a-wl fx o" d="M${292 + 232 * j} 132V392"${F(0, 1700 + j * 90, 2)}/>`).join("");
  const streams = DIVS.map((d, i) => `<path class="a-st dr${recs.some(r => did(r.division) === d) ? "" : " dim"}" pathLength="1" d="M40 ${SY[d]}C300 ${SY[d]} 330 300 500 300" style="--c:${HEX[d]}"${F(2, 300 + i * 90)}/>`).join("");
  const silo = silos.map((s, i) => {
    const b = bom.find(x => did(x.division) === s.d);
    return `<div class="a-si fx${s.none ? " nil" : ""}" style="left:${cx(i) - 102}px;--c:${HEX[s.d]}"${F(0, 200 + i * 120, 2)}>
      <span class="a-dv"><i></i>${esc(dname(s.d))}</span><span class="a-ss">sees</span><span class="a-sb">${esc(s.say)}</span><span class="a-se">${s.none ? "No purchases in 12 months" : `${L(s.v)} in 12 months`}</span>
      ${b ? `<div class="a-gh fx"${F(1, 1600 + i * 160, 2)}>Could sell<b>${esc(could(b))}</b></div>` : ""}</div>`;
  }).join("");
  const rec = recs.map((r, i) => {
    const y = SY[did(r.division)] ?? 150 + i * 75;
    return `<div class="a-rc fx l" style="top:${y - 25}px"${F(2, 900 + i * 150, 3)}><div class="a-ri ab" style="--c:${HEX[did(r.division)]};--ax:translate(${500 - 210}px,${300 - y}px) scale(.55)"${F(2, 2500 + i * 130)}>
      <b>${esc(r.name)}</b><small>${esc(dname(did(r.division)))}, matched on ${r.method === "gstin" ? "GSTIN" : "name and city"}</small></div></div>`;
  }).join("");
  const dots = DIVS.filter(d => spend[d] > 0).map(d => `<span style="--c:${HEX[d]}"><i></i>${esc(dname(d))}</span>`).join("");
  return `<div class="sy-L" data-l="A">
    <svg class="sy-svg" viewBox="0 0 ${SW} ${SH}" aria-hidden="true">
      ${walls}${thr}${sgl}
      <path class="a-bk fx o" d="M74 124V112H1206V124"${F(1, 4300, 2)}/>
      ${streams}
      <path class="a-gd dr" pathLength="1" d="M500 300H606"${F(2, 3000)}/>
      <circle class="a-mp fx s" cx="500" cy="300" r="7"${F(2, 2900)}/>
    </svg>
    <div class="a-bt fx"${F(1, 4500, 2)}>The whole job: smart labs for ${schools} schools. No single team sees it.</div>
    ${silo}
    <div class="a-cu fx"${F(0, 600, 2)}><span class="a-ic">?</span><div><b>${esc(short(A.name))}, ${esc(A.city || "")}</b><small>One customer</small></div></div>
    <div class="a-td fx r"${F(1, 300, 2)}><small>Tender won, ${esc(isoDay(sig.day))}</small><b>${esc(capF(what))}</b><em>${esc(issuer)}</em></div>
    ${rec}
    <div class="a-ac fx s"${F(2, 3000)}><small>One account</small><b>${esc(ex?.golden_name || A.name)}</b><span>GSTIN ${esc(A.gstin || "")}, ${esc(A.city || "")}</span><div class="a-dd">${dots}</div><em>${L(spendTot)} bought from CNL in 12 months</em></div>
    <div class="a-sx fx r"${F(2, 3700)}>
      <div><b${CN(U.raw_records, 0, "int", 2, 3900, 1000)}>${inr(U.raw_records)}</b><span>division records</span></div>
      <i aria-hidden="true"></i>
      <div><b class="g"${CN(U.unified_accounts, U.raw_records, "int", 2, 4700, 1300)}>${inr(U.unified_accounts)}</b><span>accounts after matching</span></div>
      <p>${U.precision}% of merges correct</p>
    </div>
  </div>`;
}

/* ---------- layer B: detect, rank ---------- */
function layerB(){
  const n = core.length, seg = 360 / n;
  const sg = core.map((r, j) => {
    const a0 = j * seg - seg / 2 + 4, a1 = j * seg + seg / 2 - 4, d = arc(118, a0, a1), c = HEX[did(catDiv(r.cat))] || "#6E848D";
    return r.has ? `<path class="b-sg dr" pathLength="1" d="${d}" style="--c:${c}"${F(3, 300 + j * 160)}/>`
      : `<path class="b-sg miss fx o" d="${d}" style="--c:${c}"${F(3, 800 + j * 90)}/><path class="b-sg gold dr" pathLength="1" d="${d}"${F(3, 5700 + j * 160)}/>`;
  }).join("");
  let k = 0;
  const lab = core.map((r, j) => {
    const [x, y] = P2(178, j * seg), p = pr[r.cat];
    const em = r.has ? `<em>from CNL</em>` : `<em class="fx o"${F(3, 2300 + (k++) * 380, 4)}>${pct(p || 0, 1)}</em>`;
    return `<div class="b-lb fx${r.has ? "" : " miss"}" style="left:${180 + x}px;top:${180 + y}px"${F(3, 700 + j * 120, 4)}>${esc(catName(r.cat))}${em}</div>`;
  }).join("");
  const rows = miss.map((c, j) => {
    const b = bomOf(c);
    return `<div class="b-rw fx"${F(3, 1900 + j * 380, 4)}><b>${esc(catName(c))}</b><span>${b ? `${inr(b.qty)} at ₹${inr(b.unit_price)}` : ""}</span>
      <div class="b-tr"><i class="gw" style="--v:${pr[c] || 0};--c:${HEX[did(catDiv(c))]}"${F(3, 2200 + j * 380, 4)}></i></div><em>${pct(pr[c] || 0, 1)}</em></div>`;
  }).join("");
  const fm = miss.map(c => `(1 − ${(pr[c] || 0).toFixed(3)})`).join(" × ");
  const list = plist.map((o, j) => {
    const hero = o.id === HERO.id, ac = ACC[o.account_id];
    return `<div class="b-rk fx${hero ? " hero dw" : ""}"${F(4, hero ? 3700 : 2000 + (plist.length - 1 - j) * 110)}><span>${j + 1}</span><b>${esc(short(ac?.name || o.account_id))}</b>
      <div class="b-tr"><i class="gw" style="--v:${o.ev_lakh / evMax};--c:${hero ? "var(--gold)" : "var(--g4)"}"${F(4, (hero ? 3900 : 2150 + (plist.length - 1 - j) * 110))}></i></div><em>${L2(o.ev_lakh)}</em></div>`;
  }).join("");
  const scale = dcFloor * 1.5;
  return `<div class="sy-L" data-l="B">
    <div class="b-ti fx"${F(3, 100, 4)}>${esc(rname)}, ${labs} labs</div>
    <div class="b-rg">
      <svg viewBox="-180 -180 360 360" aria-hidden="true"><circle class="b-tk fx o" r="118"${F(3, 0)}/>${sg}</svg>
      ${lab}
      <div class="b-c fx s"${F(3, 1000, 4)}><b${CN(have, 0, "int", 3, 1100, 900)}>${have}</b><i>/${n}</i><span>core pieces from CNL</span></div>
      <div class="b-c b-c2 fx s"${F(4, 600)}><b>${pct(HERO.p_win)}</b><span>chance to win</span></div>
    </div>
    <div class="b-pn">
      <small class="fx"${F(3, 1700, 4)}>Missing core pieces, and the chance each is bought within 90 days</small>
      ${rows}
      <div class="b-fm fx"${F(3, 3700, 4)}>Together: 1 − ${fm} = <b>${raw.toFixed(2)}</b></div>
      <div class="b-cl fx"${F(3, 4700, 4)}><small>Calibrated${nGaps ? ` on ${nGaps} past gaps` : ""}</small><b${CN(Math.round(HERO.p_win * 100), Math.round(raw * 100), "pct", 3, 4900, 1100)}>${pct(HERO.p_win)}</b><span>chance it buys the missing pieces within 90 days</span></div>
    </div>
    <div class="b-eq">
      <div class="fx"${F(4, 500)}><b>${pct(HERO.p_win)}</b><span>chance to win</span></div><i class="fx o"${F(4, 800)}>×</i>
      <div class="fx"${F(4, 900)}><b>${L2(HERO.margin_lakh)}</b><span>margin on the deal</span></div><i class="fx o"${F(4, 1200)}>=</i>
      <div class="fx g"${F(4, 1300)}><b>${L2(HERO.ev_lakh)}</b><span>expected margin</span></div>
    </div>
    <div class="b-ls"><small class="fx"${F(4, 1800)}>${esc(first)}'s list tonight, ranked by expected margin</small>${list}</div>
    <div class="b-dc fx"${F(4, 5000)}>
      <small>Also seen overnight</small><b>${esc(capF(dcWhat))} tender, ${esc(dcCity)}, ${esc(isoDay(dc.day))}</b>
      <div class="b-mc"><i class="gw" style="--v:${dcEv / scale};--c:var(--soft)"${F(4, 5600)}></i><span class="b-fl" style="left:${(dcFloor / scale * 100).toFixed(1)}%"><em>Floor ₹${inr(dcFloor)}</em></span></div>
      <em>Expected margin ₹${inr(dcEv)}</em>
      <span class="b-nr fx s"${F(4, 6700)}>Not raised</span>
    </div>
  </div>`;
}

/* ---------- layer C: route, work ---------- */
function layerC(){
  const yc = [170, 298, 404];
  const own = team.map((t, j) => {
    const c = j ? HEX[t.d] : "var(--gold)", h = j ? 44 : 54;
    return `<div class="c-ow fx r${j ? "" : " own"}" style="top:${yc[j] - h / 2}px"${F(5, 2100 + j * 500, 6)}><span class="c-av" style="--c:${c}">${esc(initials(t.n))}</span>
      <div><b>${esc(t.n)}</b><span>${t.role}, ${esc(dname(t.d))}</span></div><em class="fx o"${F(5, 3100 + j * 150, 6)}>${t.cr}% credit</em></div>`;
  }).join("");
  const cn = team.map((t, j) => `<path class="c-cn dr" pathLength="1" d="M482 292C650 292 690 ${yc[j]} 842 ${yc[j]}" style="--c:${j ? HEX[t.d] : "var(--gold)"}"${F(5, 1600 + j * 500, 6)}/>`).join("");
  const mg = merges.map((m, j) => `<div class="c-mg kf" style="top:${360 + j * 48}px"${F(5, 3900 + j * 320, 6)}>Merged ${esc(m.id)}: ${esc(m.what)}, ${esc(m.div)}</div>`).join("");
  const rs = reasons.map((r, j) => `<div class="c-rs"><span>${esc(r.t)}</span><div class="b-tr"><i class="gw" style="--v:${r.c}"${F(5, 900 + j * 220)}></i></div><em>${pct(r.c)}</em></div>`).join("");
  const stops = [["Raised", 0], ["48 h: reminder", 1], ["5 days: sales head", 2], ["10 days: new owner", 3]].map(([t, j]) => `<span style="left:${j * 33.333}%"><i></i>${t}</span>`).join("");
  const bm = bom.map((b, j) => `<div class="c-br fx"${F(6, 3700 + j * 200)}><div><b>${esc(b.item)}</b><span>${inr(b.qty)} at ₹${inr(b.unit_price)}</span></div><em>${L2(b.qty * b.unit_price / 1e5)}</em></div>`).join("");
  const top3 = plist.slice(0, 3).map((o, j) => {
    const ac = ACC[o.account_id];
    if (o.id === HERO.id) return `<p><b>${j + 1}. ${esc(short(ac.name))}</b>: complete the ${esc(rname.toLowerCase())} for ${labs} labs. ${L(o.value_lakh)}, ${pct(o.p_win)} chance. Why now: tender for labs in ${schools} schools.</p>`;
    return `<p><b>${j + 1}. ${esc(short(ac?.name || o.account_id))}</b>: ${esc((TYPE[o.type] || o.type).toLowerCase())}, ${L(o.value_lakh)}, ${pct(o.p_win)} chance.</p>`;
  }).join("");
  return `<div class="sy-L" data-l="C">
    <svg class="sy-svg" viewBox="0 0 ${SW} ${SH}" aria-hidden="true">${cn}</svg>
    <div class="c-cd fx l"${F(5, 200)}>
      <div class="c-tg"><span>${esc(TYPE[HERO.type] || "Solution")}</span><span>${esc(rname)}</span></div>
      <h3>${esc(String(HERO.title || "").split(":")[0])}</h3><p class="c-ac">${esc(A.name)}, ${esc(A.city || "")}</p>
      <div class="c-kp"><div><b>${L(HERO.value_lakh)}</b><span>deal value</span></div><div><b>${pct(HERO.p_win)}</b><span>chance to win</span></div><div><b>${L2(HERO.ev_lakh)}</b><span>expected margin</span></div></div>
      <small>Why now</small>${rs}
      <p class="c-mn fx o"${F(5, 5500)}>${capF(low(merges.length))} overlapping suggestions merged in</p>
      <span class="c-sp fx s"${F(6, 3300)}>Accepted by ${esc(REP_NAME)}</span>
    </div>
    ${mg}${own}
    <div class="c-ck fx"${F(5, 4700, 6)}><i class="c-ln"></i>${stops}<i class="c-dt mvx" style="--to:213px"${F(5, 5500)}></i></div>
    <div class="c-bm fx"${F(6, 3400)}><small>Draft bill of materials</small>${bm}<div class="c-br c-tt fx"${F(6, 4500)}><div><b>Total</b></div><em>${L2(HERO.value_lakh)}</em></div></div>
    <div class="c-rc fx"${F(6, 5300)}><b>Receipt ${rcpt}</b> Accepted by ${esc(REP_NAME)}, ${esc(dayLabel(0))}. Logged with the data and the rule behind it.</div>
    <div class="c-ph fx r"${F(6, 300)}><div class="c-sc">
      <div class="c-sb"><span>9:00</span><span>Mock</span></div>
      <div class="c-hd"><span>S</span><div><b>Sangam</b><small>Morning digest</small></div></div>
      <div class="c-ch">
        <div class="c-bb fx"${F(6, 1000)}><p>Good morning, ${esc(first)}. Your top 3 today:</p>${top3}<time>9:00</time></div>
        <div class="c-qr fx"${F(6, 1800)}><span>Accept<b class="c-a2 fx o"${F(6, 3000)}>Accepted</b><i class="c-tp kf"${F(6, 2600)}></i></span><span>Quote</span><span>Not now</span></div>
      </div>
    </div></div>
  </div>`;
}

/* ---------- layer D: prove ---------- */
function layerD(){
  const rules = [["Scale", "ok", "New-category lift proven at month 6, and reps work the list"], ["Iterate", "gold", "Positive but not yet proven: fix the data or recipes, three more months"], ["Stop", "crit", "No lift by month 4, or reps ignore the list"]];
  return `<div class="sy-L" data-l="D">
    <canvas class="sy-cv" data-cv="prove"></canvas>
    <div class="d-hd fx"${F(7, 200)}>From ${inr(pool)} eligible accounts in ${esc(regions)}</div>
    <div class="d-ga fx"${F(7, 3000)}>With Sangam</div><div class="d-gb fx"${F(7, 3100)}>Without</div>
    <div class="d-na fx o"${F(7, 3300)}>${arm} accounts</div><div class="d-nb fx o"${F(7, 3350)}>${arm} accounts</div>
    <div class="d-ft fx o"${F(7, 3600)}>Accounts are paired on segment and past revenue before the split.</div>
    <div class="d-pn">
      <small class="fx"${F(7, 3900)}>The go-or-stop metric</small>
      <b class="d-mt fx"${F(7, 4000)}>Accounts buying a category they never bought from CNL</b>
      <div class="d-pw fx"${F(7, 4500)}><div class="b-tr"><i class="gw" style="--v:${pw15}"${F(7, 4700)}></i></div>
        <div class="d-pl"><b${CN(Math.round(pw15 * 100), 0, "pct", 7, 4700, 1300)}>${pct(pw15)}</b><span>chance a real +15% lift is caught by month 6</span></div>
        <span class="d-sm"><i></i>Simulated, ${inr(sims)} pilots</span></div>
      <small class="fx"${F(7, 5700)}>The written rule</small>
      ${rules.map(([n, c, t], j) => `<div class="d-rl fx" style="--c:var(--${c})"${F(7, 5900 + j * 260)}><b>${n}</b><span>${t}</span></div>`).join("")}
    </div>
  </div>`;
}

/* ---------- layer E: scale, end card ---------- */
function layerE(){
  return `<div class="sy-L" data-l="E">
    <canvas class="sy-cv" data-cv="scale"></canvas>
    <div class="e-l1 fx"${F(8, 300)}><b${CN(bigAcc, 0, "int", 8, 500, 1900)}>${inr(bigAcc)}</b><span>accounts, every night</span></div>
    <div class="e-eg fx s"${F(8, 200)}><b>Sangam</b></div>
    <div class="e-l2 fx"${F(8, 1500)}><b>${nightly} s</b><span>to score, rank and route</span></div>
    <div class="e-l3 fx"${F(8, 1100)}><b>${bigReps}</b><span>reps, the same team</span></div>
    <div class="e-dm fx o"${F(8, 5600)}></div>
    <div class="e-en fx s"${F(8, 5800)}>
      <div class="e-wm"><b>Sangam</b><span lang="hi">संगम</span></div>
      <p>One account. One owner. Proof before scale.</p>
      <div class="e-bt"><button data-sy="live" class="gold">Open the live prototype</button><button data-sy="replay">Replay the story</button></div>
    </div>
  </div>`;
}

/* ---------- canvases: drawn from scene time only, so pause and jump stay exact ---------- */
function rng(seed){ return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const cl = x => Math.max(0, Math.min(1, x));
const eo = k => 1 - Math.pow(1 - k, 3);
const eio = k => k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
const mix = (a, b, k) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",")})`;
const SOFT = [169, 185, 191], GOLD = [240, 181, 61], SLATE = [110, 132, 141];
const PD = (() => {
  const r = rng(7), n = pool || 1082, pts = [];
  for (let i = 0; i < n; i++) { let x, y; do { x = r() * 2 - 1; y = r() * 2 - 1; } while (x * x + y * y > 1); pts.push({x: 360 + x * 290, y: 322 + y * 160, s: r(), g: -1}); }
  const ix = pts.map((_, i) => i);
  for (let i = ix.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [ix[i], ix[j]] = [ix[j], ix[i]]; }
  ix.slice(0, arm * 2).forEach((p, q) => { const g = q % 2, c = Math.floor(q / 2); pts[p].g = g; pts[p].tx = (g ? 420 : 100) + (c % 20) * 11; pts[p].ty = 232 + Math.floor(c / 20) * 11; });
  return pts;
})();
function drawProve(cx, t){
  if (CALM) t = 1e5;
  for (const p of PD) {
    const a = eo(cl((t - 150 - p.s * 450) / 700));
    if (p.g < 0) { const al = a * .5 * (1 - cl((t - 1300) / 900)); if (al <= .01) continue; cx.globalAlpha = al; cx.fillStyle = "rgb(110,132,141)"; cx.beginPath(); cx.arc(p.x, p.y, 2.3, 0, 6.2832); cx.fill(); continue; }
    const k = eio(cl((t - 1300 - p.s * 550) / 1400));
    cx.globalAlpha = .35 + .6 * a * (.6 + .4 * k);
    cx.fillStyle = p.g ? mix(SOFT, SLATE, k * .4) : mix(SOFT, GOLD, k);
    cx.beginPath(); cx.arc(p.x + (p.tx - p.x) * k, p.y + (p.ty - p.y) * k, 2.3 + .5 * k, 0, 6.2832); cx.fill();
  }
  cx.globalAlpha = 1;
}
const SF = (() => {
  const r = rng(11), cloud = [], reps = [], parts = [];
  for (let i = 0; i < 1300; i++) { let x, y; do { x = r() * 2 - 1; y = r() * 2 - 1; } while (x * x + y * y > 1); cloud.push({x: 240 + x * 165, y: 330 + y * 180, s: r()}); }
  const rl = (D.reps || []).filter(x => x.role !== "head");
  for (let j = 0; j < 40; j++) { const a = (-50 + j * 100 / 39) * Math.PI / 180; reps.push({x: 905 + 245 * Math.cos(a), y: 330 + 245 * Math.sin(a), c: HEX[rl[j % (rl.length || 1)]?.division] || "#A9B9BF"}); }
  for (let i = 0; i < 950; i++) parts.push({c: cloud[Math.floor(r() * cloud.length)], rp: reps[Math.floor(r() * reps.length)], ph: r(), sp: .8 + r() * .5});
  return {cloud, reps, parts};
})();
const qb = (a, c, b, k) => [(1 - k) * (1 - k) * a[0] + 2 * (1 - k) * k * c[0] + k * k * b[0], (1 - k) * (1 - k) * a[1] + 2 * (1 - k) * k * c[1] + k * k * b[1]];
function drawScale(cx, t){
  const a0 = eo(cl(t / 700));
  cx.fillStyle = "rgb(110,132,141)";
  for (const p of SF.cloud) { cx.globalAlpha = a0 * (.22 + .25 * p.s); cx.fillRect(p.x - 1.1, p.y - 1.1, 2.2, 2.2); }
  const ra = eo(cl((t - 900) / 700));
  for (const q of SF.reps) { cx.globalAlpha = ra; cx.fillStyle = q.c; cx.beginPath(); cx.arc(q.x, q.y, 4.5, 0, 6.2832); cx.fill(); }
  const fa = cl((t - 700) / 1000), tt = CALM ? 2600 : t, E = [640, 330];
  if (fa <= 0 && !CALM) { cx.globalAlpha = 1; return; }
  for (const p of SF.parts) {
    const u = (p.ph + Math.max(0, tt - 700) / (5200 / p.sp)) % 1;
    const inbound = u < .5;
    const xy = inbound ? qb([p.c.x, p.c.y], [470, p.c.y], E, eio(u / .5)) : qb(E, [800, p.rp.y], [p.rp.x, p.rp.y], eio((u - .5) / .5));
    cx.globalAlpha = (CALM ? 1 : fa) * (inbound ? .5 : .85);
    cx.fillStyle = inbound ? "rgb(169,185,191)" : "rgb(240,181,61)";
    cx.fillRect(xy[0] - 1.2, xy[1] - 1.2, 2.4, 2.4);
  }
  cx.globalAlpha = 1;
}

/* ---------- engine ---------- */
const S = {on: false, i: 0, t: 0, last: 0, raf: 0, paused: false, el: null, ret: null, k: 1, cv: {}, lay: []};
const LAY = [["A", [0, 1, 2]], ["B", [3, 4]], ["C", [5, 6]], ["D", [7]], ["E", [8]]];

function build(){
  const el = document.createElement("div");
  el.className = "story" + (CALM ? " calm" : "");
  el.id = "story"; el.hidden = true;
  el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", "The Sangam story, on a simulated account");
  el.innerHTML = `<div class="sy-bg"></div><div class="sy-fit" id="syFit">
    <header class="sy-top"><span class="sy-tag"><i></i>Simulated example</span>
      <nav class="sy-pg" aria-label="Scenes">${SC.map((c, j) => `<button data-sy="jump" data-j="${j}" aria-label="Scene ${j + 1}: ${c.tab}"><i><b></b></i><span>${c.tab}</span></button>`).join("")}</nav>
      <button class="sy-x" data-sy="close">Close<kbd>Esc</kbd></button></header>
    <div class="sy-stage">${layerA()}${layerB()}${layerC()}${layerD()}${layerE()}</div>
    <footer class="sy-cap"><div class="sy-txt" aria-live="polite"><span class="sy-kick" id="syKick"></span><p class="sy-say" id="sySay"></p><p class="sy-sub" id="sySub"></p></div>
      <div class="sy-ctl"><button data-sy="prev" aria-label="Previous scene">Back<kbd>←</kbd></button><button data-sy="pause" id="syPause">Pause<kbd>Space</kbd></button><button data-sy="next" class="nx" aria-label="Next scene">Next<kbd>→</kbd></button></div></footer>
  </div>`;
  document.body.appendChild(el);
  S.el = el; S.fit = el.querySelector("#syFit");
  S.lay = LAY.map(([id, on]) => ({id, on, el: el.querySelector(`.sy-L[data-l="${id}"]`)}));
  el.querySelectorAll("canvas[data-cv]").forEach(c => S.cv[c.dataset.cv] = c);
  S.pg = [...el.querySelectorAll(".sy-pg button")];
  S.cnt = [...el.querySelectorAll("[data-cnt]")];
  el.addEventListener("click", e => {
    const b = e.target.closest("[data-sy]"); if (!b) return;
    const a = b.dataset.sy;
    if (a === "close") closeStory();
    else if (a === "next") next();
    else if (a === "prev") setScene(S.i - 1);
    else if (a === "pause") setPause(!S.paused);
    else if (a === "jump") setScene(+b.dataset.j);
    else if (a === "replay") setScene(0, true);
    else if (a === "live") closeStory(() => go("rep"));
  });
  addEventListener("resize", () => S.on && fit());
}
function fit(){
  const k = Math.min(innerWidth / SW, innerHeight / SH), dpr = Math.min(2, devicePixelRatio || 1);
  S.k = k; S.fit.style.setProperty("--k", k);
  Object.values(S.cv).forEach(c => { c.width = Math.round(SW * k * dpr); c.height = Math.round(SH * k * dpr); c.getContext("2d").setTransform(k * dpr, 0, 0, k * dpr, 0, 0); });
}
function words(s){ let w = 0; return esc(s).split(" ").map(x => `<span class="w" style="--w:${w++}">${x}</span>`).join(" "); }
function caption(){
  const c = SC[S.i], say = S.el.querySelector("#sySay"), sub = S.el.querySelector("#sySub");
  S.el.querySelector("#syKick").textContent = c.kick;
  say.classList.remove("in"); sub.classList.remove("in");
  say.innerHTML = words(c.say); sub.textContent = c.sub;
  void say.offsetWidth; say.classList.add("in"); sub.classList.add("in");
}
function resetLayer(L){
  L.el.classList.add("rs");
  L.el.querySelectorAll(".vis").forEach(x => x.classList.remove("vis"));
  L.el.dataset.ls = "";
  void L.el.offsetWidth;
  L.el.classList.remove("rs");
}
function setScene(i, fresh){
  i = Math.max(0, Math.min(SC.length - 1, i));
  if (S.paused) setPause(false);
  S.i = i; S.t = 0;
  S.el.dataset.s = i;
  let q = 0;
  S.lay.forEach(L => {
    const on = L.on.includes(i);
    if (!on) { L.el.classList.remove("on"); return; }
    if (!L.el.classList.contains("on") || fresh) resetLayer(L);
    L.el.classList.add("on"); L.el.dataset.ls = i;
    L.el.querySelectorAll("[data-in]").forEach(x => {
      const a = +x.dataset.in, b = x.dataset.out ? +x.dataset.out : 99, vis = a <= i && i < b;
      if (vis && !x.classList.contains("vis")) { x.style.setProperty("--d", (a === i ? +x.dataset.dl : 60 + (q++ % 14) * 35) + "ms"); x.classList.add("vis"); }
      else if (!vis) x.classList.remove("vis");
    });
  });
  S.pg.forEach((b, j) => { b.classList.toggle("cur", j === i); b.classList.toggle("past", j < i); b.firstElementChild.firstElementChild.style.transform = `scaleX(${j < i ? 1 : 0})`; if (j === i) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
  caption();
}
function next(){
  if (S.i < SC.length - 1) return setScene(S.i + 1);
  S.t = SC[S.i].dur;
  S.el.getAnimations({subtree: true}).forEach(a => { try { a.finish(); } catch (e) {} });
}
function setPause(p){
  S.paused = p;
  S.el.classList.toggle("paused", p);
  S.el.getAnimations({subtree: true}).forEach(a => { try { p ? a.pause() : a.play(); } catch (e) {} });
  const b = S.el.querySelector("#syPause"); b.firstChild.nodeValue = p ? "Play" : "Pause";
}
function fmt(v, f){ return f === "pct" ? `${Math.round(v)}%` : inr(Math.round(v)); }
function tick(now){
  if (!S.on) return;
  const dt = Math.min(64, now - S.last); S.last = now;
  if (!S.paused) S.t += dt;
  const c = SC[S.i];
  if (!S.paused && S.t >= c.dur) { if (S.i < SC.length - 1) setScene(S.i + 1); else S.t = c.dur; }
  draw();
  S.raf = requestAnimationFrame(tick);
}
function draw(){
  const c = SC[S.i];
  const bar = S.pg[S.i]?.firstElementChild.firstElementChild; if (bar) bar.style.transform = `scaleX(${cl(S.t / c.dur)})`;
  for (const e of S.cnt) {
    const cs = +e.dataset.cs, L = e.closest(".sy-L"); if (!L.classList.contains("on")) continue;
    const to = +e.dataset.cnt, fr = +e.dataset.c0;
    const v = S.i < cs ? fr : S.i > cs || CALM ? to : fr + (to - fr) * eo(cl((S.t - +e.dataset.cdl) / +e.dataset.cdur));
    const s = fmt(v, e.dataset.fmt); if (e.textContent !== s) e.textContent = s;
  }
  const dl = S.lay[3], el = S.lay[4];
  if (dl.el.classList.contains("on")) paint(S.cv.prove, drawProve, S.t);
  if (el.el.classList.contains("on")) paint(S.cv.scale, drawScale, S.t);
}
function paint(c, fn, t){ const cx = c.getContext("2d"); cx.clearRect(0, 0, SW, SH); fn(cx, t); }
function openStory(){
  if (!S.el) build();
  if (S.on) return;
  S.on = true; S.ret = document.activeElement;
  document.documentElement.classList.add("sy-lock");
  S.el.hidden = false; fit(); void S.el.offsetWidth; S.el.classList.add("open");
  setScene(0, true);
  S.last = performance.now(); cancelAnimationFrame(S.raf); S.raf = requestAnimationFrame(tick);
  S.el.querySelector(".nx").focus({preventScroll: true});
}
function closeStory(then){
  if (!S.on) return;
  if (S.paused) setPause(false);
  S.on = false; cancelAnimationFrame(S.raf);
  S.el.classList.remove("open");
  document.documentElement.classList.remove("sy-lock");
  setTimeout(() => { if (!S.on) S.el.hidden = true; }, 460);
  if (then) then(); else if (S.ret && S.ret.focus) S.ret.focus({preventScroll: true});
}
window.SANGAM_STORY = {open: openStory, close: closeStory, scene: i => { openStory(); setScene(i, true); }, pause: setPause,
  peek: (i, t) => { openStory(); setScene(i, true); setPause(true); S.t = t ?? SC[i].dur; S.el.getAnimations({subtree: true}).forEach(a => { try { a.finish(); } catch (e) {} }); draw(); }, get state(){ return {on: S.on, i: S.i, t: S.t, paused: S.paused}; }};

document.addEventListener("keydown", e => {
  const k = e.key;
  if (!S.on) {
    if ((k === "p" || k === "P") && !e.ctrlKey && !e.metaKey && !e.altKey && !PAL.open && !SIG && !$("#modal")?.classList.contains("on") && !e.target.matches("input,textarea,select")) { e.preventDefault(); e.stopImmediatePropagation(); openStory(); }
    return;
  }
  e.stopImmediatePropagation();
  if (k === "Escape") { e.preventDefault(); closeStory(); }
  else if (k === "ArrowRight" || k === "PageDown") { e.preventDefault(); next(); }
  else if (k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); setScene(S.i - 1); }
  else if (k === " ") { e.preventDefault(); setPause(!S.paused); }
  else if (k === "Home") { e.preventDefault(); setScene(0, true); }
}, true);
document.addEventListener("click", e => { if (e.target.closest("[data-story]")) { e.preventDefault(); openStory(); } });
if (!STILL && (Q.get("story") || location.hash === "#story")) setTimeout(openStory, document.querySelector(".booting") ? 1900 : 300);
})();
