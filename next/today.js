// Today: one screen that reads the open orders, the print plan and the shelf, and says what needs a person.
// READ-ONLY. It calls no save function. Orders and shelf counts come from the copy Bin View already loaded
// (orders.js `store`); the print plan is read with read_app_state, the same read Print Plan uses.
// A "Needs you" row opens in place and lists what is behind it; the only other thing a button here does is switch to another tab.
import * as db from "../supabase.js";
import { esc, plural, isoDay, addDays, NO_DATE, fmtDay, cleanText, store, onChange, eff, lineKind, readyBy, isExpress, BOLT, obPick, NSTAT, platColor, invRowOf, pressing, afterPress, toast } from "../orders.js";

const KEY = "printplan2/main";
const PRINTERS = [1, 2, 3, 4, 5, 6];
const LIVE = new Set(["queued", "printing"]);
const openNeeds = new Set(); // which "Needs you" rows are open; kept across redraws
let host = null, panel = null, plan = null, planVersion = null, planErr = "", planAt = 0, reading = false;

const sum = (a, f) => a.reduce((t, x) => t + f(x), 0);
const fmtHours = (h) => { const m = Math.round(h * 60); const s = (m >= 60 ? Math.floor(m / 60) + "h " : "") + (m % 60 ? (m % 60) + "m" : ""); return s.trim() || "0m"; };
const longDay = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
const shortDay = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(undefined, { weekday: "short" });
const visible = () => !!panel && !panel.hidden;

/* ---------- the print plan: read only ---------- */
async function readPlan() {
  if (reading) return; reading = true;
  try {
    const rows = await db.readAppState([KEY], planVersion == null ? {} : { [KEY]: planVersion });
    const row = Array.isArray(rows) ? rows.find((r) => r.key === KEY) : null;
    if (row && !row.same) { plan = row.value || null; planVersion = row.version; }
    else if (!row && planVersion == null) { plan = null; planVersion = 0; }
    planErr = ""; planAt = Date.now();
  } catch (e) { planErr = db.errText(e); }
  reading = false; render();
}
const lanes = () => PRINTERS.map((p) => ({ printer: p, batches: ((plan && plan.lanes && plan.lanes[p]) || []).filter((b) => b && b.state !== "done") }));
const batchHours = (b) => (b.hoursOverride != null ? Number(b.hoursOverride) : sum(b.items || [], (i) => Number(i.hours) || 0));
function batchLabel(b) {
  const names = new Map(); for (const it of b.items || []) { const n = (it.spec && it.spec.name) || "Piece"; names.set(n, (names.get(n) || 0) + 1); }
  const list = [...names.entries()]; if (!list.length) return b.name || "Empty batch";
  return list.slice(0, 2).map(([n, c]) => n + " ×" + c).join(", ") + (list.length > 2 ? ", +" + (list.length - 2) + " more" : "");
}

/* ---------- orders: the same rules Bin View uses (orders.js eff) ---------- */
function orderSum(o) {
  const L = (o.lines || []).filter((l) => lineKind(l) !== "enc");
  const s = { total: L.length, ready: 0, toPrint: 0, printing: 0, out: 0, packed: 0, conflicts: 0, unmatched: 0 };
  for (const l of o.lines || []) { if (l.conflict) s.conflicts++; if (l.match === "unmatched") s.unmatched++; }
  for (const l of L) {
    const st = eff(l).st;
    if (l.packed) s.packed++;
    if (l.packed || ["printed", "shelf", "out", "none"].includes(st)) s.ready++; // same test as Bin View's "Ready to Pack" hint
    else if (st === "print") s.toPrint++; else if (st === "printing") s.printing++;
    if (!l.packed && st === "out") s.out++;
  }
  s.isReady = s.total > 0 && s.ready === s.total;
  return s;
}
// pieces still to print, and how many of them are already on a printer's queue
function pieceCounts() {
  const queued = new Map(); // line uid -> pieces sitting in a queued or printing batch
  for (const ln of lanes()) for (const b of ln.batches) if (LIVE.has(b.state)) for (const it of b.items || []) { const uid = String(it.pieceId || "").split("#")[0]; if (uid) queued.set(uid, (queued.get(uid) || 0) + 1); }
  let toPrint = 0, printing = 0, notQueued = 0; const waiting = new Map(); // item name -> { n, who }
  for (const o of store.open) for (const l of o.lines || []) {
    if (l.packed || lineKind(l) !== "print") continue;
    const e = eff(l), qty = Math.max(1, Number(l.qty) || 1);
    if (e.st === "printing") printing += qty;
    if (e.st === "print") { const n = Math.max(0, qty - (e.part ? e.a : 0)); toPrint += n; const w = Math.max(0, n - (queued.get(l.uid) || 0)); notQueued += w;
      if (w) { const r = invRowOf(l), name = (r && (r.name || r.item)) || cleanText(l.text); const x = waiting.get(name) || { name, n: 0, who: new Set() }; x.n += w; x.who.add(o.customer); waiting.set(name, x); } }
  }
  return { toPrint, printing, notQueued, waiting: [...waiting.values()].sort((a, b) => b.n - a.n || a.name.localeCompare(b.name)) };
}
function mostNeeded() {
  const inQueue = new Map();
  for (const ln of lanes()) for (const b of ln.batches) if (LIVE.has(b.state)) for (const it of b.items || []) { const id = it.spec && it.spec.inv; if (id) inQueue.set(id, (inQueue.get(id) || 0) + 1); }
  return store.inv.filter((r) => r.in_stock != null && Number(r.owed) > Number(r.in_stock)).map((r) => ({ r, need: Number(r.owed), have: Number(r.in_stock), queued: inQueue.get(r.id) || 0 }))
    .sort((a, b) => (b.need - b.have) - (a.need - a.have) || String(a.r.name).localeCompare(String(b.r.name)));
}

/* ---------- what needs a person ---------- */
// what a line is called: the catalog's name when it is matched, else what the order said
const lineLabel = (l) => { const r = invRowOf(l), q = Number(l.qty) || 1; return (q > 1 ? q + " × " : "") + ((r && (r.name || r.item)) || cleanText(l.text)); };
// each need carries the rows behind it: { name, sub, arg (an order id: the name opens that card in Bin View) }
function needs(sums, pc) {
  const out = [], t = isoDay();
  const add = (key, title, detail, rows, label, go, red) => out.push({ key, title, detail, rows: rows || [], label: label || "", go: go || "", red: !!red });
  const ord = (o, sub) => ({ name: o.customer, sub, arg: o.id });
  const byDay = (a, b) => readyBy(a).localeCompare(readyBy(b));
  if (store.err) add("orders-err", "Orders could not be read", store.err, null, "", "", true);
  if (planErr) add("plan-err", "The print plan could not be read", planErr, null, "", "", true);
  const late = store.open.filter((o) => readyBy(o) < t).sort(byDay);
  if (late.length) add("late", plural(late.length, "order is", "orders are") + " overdue", late.slice(0, 3).map((o) => o.customer).join(", ") + (late.length > 3 ? " and " + (late.length - 3) + " more" : ""),
    late.map((o) => { const s = sums.get(o.id); return ord(o, "Ready by " + fmtDay(readyBy(o)) + " · " + (s.isReady ? "ready to pack" : s.ready + " of " + s.total + " ready")); }), "", "", true);
  const src = store.sources || [];
  if (src.length) add("sales", plural(src.length, "sale") + " not entered yet", "Read in from a shop, waiting to become an order",
    src.map((x) => ({ name: x.buyer || "Sale", sub: [x.platform ? x.platform + (x.number ? " #" + x.number : "") : "", plural((x.items || []).length, "item")].filter(Boolean).join(" · ") })), "Bin View", "bins");
  const review = store.open.filter((o) => o.review === "pending").sort(byDay);
  if (review.length) add("review", plural(review.length, "order") + " to review", "Read in from a shop. Check it came through right", review.map((o) => ord(o, [(o.platform || []).join(", "), "ready by " + fmtDay(readyBy(o))].filter(Boolean).join(" · "))));
  const conf = store.open.filter((o) => sums.get(o.id).conflicts).sort(byDay);
  if (conf.length) add("conflict", plural(sum(conf, (o) => sums.get(o.id).conflicts), "line disagrees", "lines disagree") + " with what the order said", conf.slice(0, 3).map((o) => o.customer).join(", "),
    conf.flatMap((o) => (o.lines || []).filter((l) => l.conflict).map((l) => ord(o, lineLabel(l) + " · " + l.conflict))));
  const unm = store.open.filter((o) => sums.get(o.id).unmatched).sort(byDay);
  if (unm.length) add("unmatched", plural(sum(unm, (o) => sums.get(o.id).unmatched), "line is", "lines are") + " not matched to an item", unm.slice(0, 3).map((o) => o.customer).join(", "),
    unm.flatMap((o) => (o.lines || []).filter((l) => l.match === "unmatched").map((l) => ord(o, cleanText(l.text)))));
  for (const ln of lanes()) { const rv = ln.batches.filter((b) => b.state === "review"); if (rv.length) add("review-p" + ln.printer, "Printer " + ln.printer + " has " + plural(rv.length, "batch", "batches") + " printed, waiting to finalize", rv.map(batchLabel).join("; "),
    rv.flatMap((b) => { const names = new Map(); for (const it of b.items || []) { const n = (it.spec && it.spec.name) || "Piece"; names.set(n, (names.get(n) || 0) + 1); } return [...names.entries()].map(([n, c]) => ({ name: n + " ×" + c, sub: rv.length > 1 ? b.name || "" : "" })); }), "Open plan", "print"); }
  if (plan && pc.notQueued) add("unqueued", plural(pc.notQueued, "piece is", "pieces are") + " not on a printer yet", "Out of " + pc.toPrint + " still to print",
    pc.waiting.map((w) => ({ name: w.name + " ×" + w.n, sub: [...w.who].join(", ") })), "Open plan", "print");
  const outNames = new Map();
  for (const o of store.open) for (const l of o.lines || []) if (!l.packed && lineKind(l) !== "enc" && eff(l).st === "out") { const r = invRowOf(l); const n = (r && r.name) || "Stock item"; const x = outNames.get(n) || { n: 0, who: new Set() }; x.n += Number(l.qty) || 1; x.who.add(o.customer); outNames.set(n, x); }
  if (outNames.size) add("out", "The shelf is out of " + plural(outNames.size, "stock item") + " that open orders need", [...outNames.entries()].slice(0, 3).map(([n, x]) => n + " ×" + x.n).join(", ") + (outNames.size > 3 ? " and " + (outNames.size - 3) + " more" : ""),
    [...outNames.entries()].map(([n, x]) => ({ name: n + " ×" + x.n, sub: [...x.who].join(", ") })), "Inventory", "inventory");
  return out;
}
function needHtml(n) {
  const head = `<i></i><div><b>${esc(n.title)}</b><span class="sub">${esc(n.detail)}</span></div>`;
  if (!n.rows.length) return `<div class="tneed${n.red ? " red" : ""}"><div class="tnh">${head}</div></div>`;
  const open = openNeeds.has(n.key);
  return `<div class="tneed${n.red ? " red" : ""}"><button type="button" class="tnh" data-need="${esc(n.key)}" aria-expanded="${open}">${head}</button>${open ? `<div class="tnl">${n.rows.map((r) => `<div class="tnr">${r.arg ? `<button type="button" class="tname" data-go="bins" data-arg="${esc(r.arg)}">${esc(r.name)}</button>` : `<b>${esc(r.name)}</b>`}<span class="sub">${esc(r.sub || "")}</span></div>`).join("")}${n.go ? `<div class="tnr tnf"><button type="button" class="btn ghost mini" data-go="${n.go}">${esc(n.label)}</button></div>` : ""}</div>` : ""}</div>`;
}

/* ---------- draw ---------- */
function shipRow(o, s, t) {
  const cur = obPick(o.status), late = readyBy(o) < t;
  const state = s.isReady ? "Ready to pack" : [s.toPrint ? s.toPrint + " to print" : "", s.printing ? s.printing + " printing" : ""].filter(Boolean).join(", ") || "Not ready";
  return `<div class="tship"><button type="button" class="tname" data-go="bins" data-arg="${esc(o.id)}">${esc(o.customer)}</button>
    <span class="tplat">${(o.platform || []).map((p) => `<span class="np np-${platColor(p)}">${esc(p)}</span>`).join("")}${isExpress(o) ? '<span class="np np-red">' + BOLT + 'Express</span>' : ""}${late ? '<span class="np np-red">Overdue</span>' : ""}</span>
    <span class="tprog"><span class="tbar"><i style="width:${s.total ? Math.round((s.ready / s.total) * 100) : 0}%"></i></span><span class="sub">${s.ready} of ${s.total}</span></span>
    <span class="tstat"><span class="np np-${NSTAT[cur] || "gray"}"><i></i>${esc(cur)}</span><span class="sub${s.isReady ? " tok" : ""}">${esc(state)}</span></span></div>`;
}
function printerCard(ln) {
  const printing = ln.batches.filter((b) => b.state === "printing"), queued = ln.batches.filter((b) => b.state === "queued"), review = ln.batches.filter((b) => b.state === "review");
  const qPieces = sum(queued, (b) => (b.items || []).length), qHours = sum(queued, batchHours);
  const head = printing[0];
  return `<div class="tprinter${review.length ? " act" : ""}"><div class="tprow"><span class="tpn" style="background:var(--p${ln.printer})">${ln.printer}</span>
    <b>${head ? esc(batchLabel(head)) : review.length ? "Printed, waiting to finalize" : "No batch running"}</b><span style="flex:1"></span>${head ? `<span class="np np-blue"><i></i>Printing</span>` : ""}</div>
    <div class="sub">${head ? plural((head.items || []).length, "piece") + ", " + fmtHours(batchHours(head)) + " print" + (printing.length > 1 ? ", +" + (printing.length - 1) + " more printing" : "") + ". " : ""}${queued.length ? plural(queued.length, "batch", "batches") + " waiting, " + plural(qPieces, "piece") + ", " + fmtHours(qHours) : "Nothing waiting"}</div></div>`;
}
let waiting = false, lastHtml = "";
function render() {
  if (!host || !visible()) return;
  if (pressing()) { if (!waiting) { waiting = true; afterPress(() => { waiting = false; render(); }); } return; }
  if (!store.loadedAt && !store.err) { host.innerHTML = '<div class="card"><div class="empty">Reading orders…</div></div>'; return; }
  const t = isoDay(), open = store.open, sums = new Map(open.map((o) => [o.id, orderSum(o)])), pc = pieceCounts(), nd = needs(sums, pc);
  const due = open.filter((o) => readyBy(o) <= t), dated = open.filter((o) => readyBy(o) > t && readyBy(o) !== NO_DATE);
  const nextDay = dated.length ? dated.map(readyBy).sort()[0] : null;
  const shipList = due.length ? due : nextDay ? open.filter((o) => readyBy(o) === nextDay) : [];
  const readyN = shipList.filter((o) => sums.get(o.id).isReady).length;
  const ls = lanes(), printingN = ls.filter((l) => l.batches.some((b) => b.state === "printing")).length, waitingN = sum(ls, (l) => l.batches.filter((b) => b.state === "queued").length);
  const days = []; for (let i = 0; i < 7; i++) { const d = addDays(t, i); days.push({ label: i ? shortDay(d) : "Today", n: open.filter((o) => readyBy(o) === d).length, now: !i }); }
  const overdue = open.filter((o) => readyBy(o) < t).length; if (overdue) days.unshift({ label: "Overdue", n: overdue, bad: true });
  const later = open.filter((o) => readyBy(o) > addDays(t, 6)).length; if (later) days.push({ label: "Later", n: later });
  const dmax = Math.max(1, ...days.map((d) => d.n));
  const need = mostNeeded();
  const kpi = (label, value, note, act) => `<div class="kpi"><span>${label}</span><b${act ? ' class="tact"' : ""}>${value}</b><small>${note}</small></div>`;
  const html = `
    <div class="kpis">
      ${kpi("Due today", due.length, due.length ? `${readyN} ready to pack${overdue ? ", " + overdue + " overdue" : ""}` : nextDay ? `Next: ${esc(longDay(nextDay))}, ${plural(open.filter((o) => readyBy(o) === nextDay).length, "order")}` : "No open orders with a date")}
      ${kpi("Needs a person", nd.length, nd.length ? esc(nd[0].title) : "All clear", nd.length)}
      ${kpi("Printing now", plan ? `${printingN} of ${PRINTERS.length}` : "…", plan ? (waitingN ? plural(waitingN, "batch", "batches") + " waiting" : "No batch is waiting") : planErr ? "Plan not read" : "Reading the plan…")}
      ${kpi("Pieces to print", pc.toPrint, (pc.printing ? pc.printing + " printing now. " : "") + (!plan ? "" : pc.notQueued ? pc.notQueued + " not on a printer yet" : pc.toPrint ? "All on a printer's queue" : "Nothing to print"))}
    </div>
    <div class="tcols"><div class="tmain">
      <div class="card"><div class="row"><h2>Needs you</h2>${nd.length ? `<span class="chip watch">${nd.length}</span>` : ""}</div>
        ${nd.length ? nd.map(needHtml).join("") : '<div class="empty">Nothing is waiting on you.</div>'}</div>
      <div class="card"><div class="row"><h2>${due.length ? "Due today" : nextDay ? "Due next: " + esc(longDay(nextDay)) : "Due"}</h2><span class="sub">${shipList.length ? `${readyN} of ${plural(shipList.length, "order")} ready to pack` : ""}</span></div>
        ${shipList.length ? `<div class="tscroll">${shipList.map((o) => shipRow(o, sums.get(o.id), t)).join("")}</div>` : '<div class="empty">No open orders.</div>'}</div>
      <div class="card"><div class="row"><h2>Orders due</h2><span class="sub">${plural(open.length, "open order")}</span></div>
        <div class="tbars" style="grid-template-columns:repeat(${days.length},minmax(0,1fr))">${days.map((d) => `<div><b>${d.n}</b><i class="${d.bad ? "bad" : d.now ? "now" : ""}" style="height:${Math.max(4, Math.round((d.n / dmax) * 96))}px"></i><span class="sub">${esc(d.label)}</span></div>`).join("")}</div></div>
    </div><div class="tside">
      <div class="card"><div class="row"><h2>Printers</h2><button type="button" class="btn ghost mini" data-go="print">Open plan</button></div>
        ${plan ? ls.map(printerCard).join("") : `<div class="empty">${planErr ? "⚠ " + esc(planErr) : "Reading the plan…"}</div>`}</div>
      <div class="card"><div class="row"><h2>Most needed</h2><span class="sub">${need.length ? plural(need.length, "item") + " short" : ""}</span></div>
        ${need.length ? need.slice(0, 8).map((x) => `<div class="tli"><div><b>${esc(x.r.name)}</b><span class="sub">${x.need} needed, ${x.have} on the shelf</span></div><span class="sub tq">${x.queued ? x.queued + " queued" : ""}</span></div>`).join("") + (need.length > 8 ? `<div class="sub">and ${need.length - 8} more</div>` : "") : '<div class="empty">The shelf covers every open order.</div>'}</div>
    </div></div>
    <div class="sub">Today only reads. It changes nothing. Orders and shelf as of ${store.loadedAt ? esc(store.loadedAt.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })) : "…"}${planAt ? ", plan as of " + esc(new Date(planAt).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })) : ""}.</div>`;
  if (html === lastHtml) return; lastHtml = html;
  // an open list keeps its place when the screen redraws
  const at = new Map([...host.querySelectorAll(".tneed")].map((d) => [(d.querySelector("[data-need]") || {}).dataset?.need, (d.querySelector(".tnl") || {}).scrollTop || 0]));
  host.innerHTML = html;
  for (const d of host.querySelectorAll(".tneed")) { const k = (d.querySelector("[data-need]") || {}).dataset?.need, l = d.querySelector(".tnl"); if (l && at.get(k)) l.scrollTop = at.get(k); }
}

/* ---------- moving to another tab ---------- */
function go(tab, arg) {
  if (tab === "print") { document.dispatchEvent(new CustomEvent("spood:printqueue")); return; }
  const b = document.querySelector(`nav.tabs button[data-tab="${tab}"]`); if (!b) return;
  b.click();
  if (tab === "bins" && arg) {
    const find = () => document.querySelector(`.ncard[data-ob="${CSS.escape(arg)}"]`);
    const show = (c) => { c.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" }); c.classList.add("flash"); setTimeout(() => c.classList.remove("flash"), 1600); };
    setTimeout(() => {
      let c = find(); if (c) return show(c);
      const all = document.querySelector('#binDays [data-day="all"]'); if (all && all.getAttribute("aria-pressed") !== "true") all.click();
      const s = document.getElementById("binSearch"); if (s && s.value) { s.value = ""; s.dispatchEvent(new Event("input", { bubbles: true })); }
      setTimeout(() => { c = find(); if (c) show(c); else toast("That order is not on the board", true); }, 200);
    }, 80);
  }
}

export function init() {
  panel = document.getElementById("tab-today"); host = document.getElementById("todayHost"); if (!host) return;
  host.addEventListener("click", (e) => {
    const n = e.target.closest("[data-need]"); if (n) { const k = n.dataset.need; if (openNeeds.has(k)) openNeeds.delete(k); else openNeeds.add(k); return render(); }
    const b = e.target.closest("[data-go]"); if (b) go(b.dataset.go, b.dataset.arg);
  });
  const refresh = () => { if (!visible()) return; render(); if (Date.now() - planAt > 1500) readPlan(); };
  onChange(refresh);
  const tab = document.querySelector('nav.tabs button[data-tab="today"]'); if (tab) tab.addEventListener("click", () => setTimeout(() => { planAt = 0; refresh(); }, 0));
  refresh();
}
