//@@NEEDS@@
function viewNeeds(covered) {
  const horizon = addDays(isoDay(), ui.ahead); const upcoming = upcomingByGroup(horizon, covered); const gaps = shortfalls(covered); const shelf = shelfPlan(covered).shelfIds; const t = qTokens();
  const orders = ORDERS.map((o) => ({ ...o, open: o.pieces.filter((p) => !covered.has(p.id) && (!t.length || matchesQ(pieceHay(p), t)) && !(ui.hideShelf && shelf.has(p.id)) && dueOk(p)) }))
    .map((o) => ({ ...o, prn: o.pieces.filter((p) => covered.has(p.id) && pieceRun(p) && (!t.length || matchesQ(pieceHay(p), t)) && dueOk(p)) })).filter((o) => o.open.length || o.prn.length);
  if (!orders.length && t.length) return noMatch();
  if (!orders.length) return '<div class="empty" style="grid-column:1/-1">Nothing left to add.</div>';
  const perDay = {}; orders.forEach((o) => { (perDay[o.readyBy] ||= { n: 0, pcs: 0 }); perDay[o.readyBy].n++; perDay[o.readyBy].pcs += o.open.filter((p) => !shelf.has(p.id)).length; });
  let lastDay = null;
  return orders.map((o) => {
    const due = dueLabel(o.readyBy); let dayHead = "";
    if (o.readyBy !== lastDay) { lastDay = o.readyBy; const d = perDay[o.readyBy]; const dt = o.readyBy < NO_DATE ? new Date(o.readyBy + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" }) : "No ship date"; dayHead = `<div class="dayhead"><b>${esc(dt)}</b>${/overdue|today|tomorrow/i.test(due.text) ? `<span class="pchip ${due.tone}">${esc(due.text.replace(/^due /, ""))}</span>` : ""}<span class="sub">${plural(d.n, "order")} · ${d.pcs} to print</span></div>`; }
    const toPrint = o.open.filter((p) => !shelf.has(p.id)); const allShelf = !toPrint.length && o.open.length > 0;
    return dayHead + `<article class="order${allShelf ? " allshelf" : ""}"><div class="ohead"><div><h3>${esc(o.customer)}</h3><div class="chips"><span class="pchip">${esc(o.platform)}</span>${o.express ? '<span class="pchip express">Express</span>' : ""}${toPrint.length ? `<span class="sub mono">${fmtHours(sum(toPrint, (p) => p.hours))}</span>` : ""}</div></div>${toPrint.length > 1 ? addBtn(toPrint, { all: true, label: "all of " + o.customer + "'s pieces" }) : ""}</div>
      ${!o.open.length ? '<div class="shelfall">Everything left is printing.</div>' : allShelf ? '<div class="shelfall">All on the shelf.</div>' : ""}
      <div class="items">${o.open.map((p) => {
        if (shelf.has(p.id)) return `<div class="item onshelf"><span class="nm">${esc(p.name)}</span><span class="meta"><span>${esc(specText(p))}</span><span class="pnotes"><span class="shelfnote">On the shelf</span></span></span>${addBtn([p], { shelf: true, label: p.name })}</div>`;
        return `<div class="item"><span class="nm">${esc(p.name)}</span><span class="meta"><span>${[specText(p) ? esc(specText(p)) : "", `<span class="mono">${p.est ? "~" : ""}${fmtHours(p.hours)}</span>`].filter(Boolean).join(" · ")}</span><span class="pnotes">${pieceNotes(p, gaps.get(groupKey(p)), upcoming[groupKey(p)])}</span></span>${addBtn([p], { label: p.name })}</div>`; }).join("")}
      ${o.prn.map((p) => { const r = pieceRun(p); return `<div class="item printing"><span class="nm">${esc(p.name)}</span><span class="meta"><span>${esc(specText(p))}</span></span>${r.printer ? `<span class="runtag">Printing on Printer ${r.printer}</span>` : `<span class="runtag">Printing · not on a printer <button type="button" class="pq-btn mini ghost" data-act="unprint" data-line="${esc(p.line)}">Not printing</button></span>`}</div>`; }).join("")}</div></article>`;
  }).join("");
}
//@@BATCH@@
// nav: where the batch sits among the printer's unfinished batches (pos in the waiting line, and which moves make sense). A finalized batch has no moves.
function viewBatch(printer, slot, nav = {}) {
  const { batch: b, hours, start, end } = slot; const live = LIVE.has(b.state);
  const stateLabel = { queued: nav.pos ? `#${nav.pos} in line` : "queued", printing: "printing", review: "printed", done: "done" }[b.state];
  const when = b.state === B.DONE ? "finalized" : b.state === B.REVIEW ? "printed, waiting to finalize" : `${clock(start)} → ${clock(end)}`;
  const body = b.state === B.REVIEW ? viewReview(b) : b.state === B.DONE ? viewDoneItems(b) : viewLiveItems(b);
  const primary = { queued: `<button type="button" class="pq-btn mini accent" data-act="startBatch" data-batch="${b.id}">Printing</button>`, printing: `<button type="button" class="pq-btn mini ghost" data-act="finishPrinting" data-batch="${b.id}">Done printing</button>`, review: `<button type="button" class="pq-btn ghost mini" data-act="backToPrinting" data-batch="${b.id}">Back to printing</button><button type="button" class="pq-btn mini accent" data-act="finalize" data-batch="${b.id}">Finalize job</button>`, done: `<button type="button" class="pq-btn mini ghost" data-act="reopen" data-batch="${b.id}">Reopen</button>` }[b.state];
  const moves = b.state === B.DONE ? "" : `<button type="button" class="pq-btn ghost mini" data-act="moveBatch" data-batch="${b.id}" data-dir="-1" ${nav.up ? "" : "disabled"} aria-label="Move up">↑</button><button type="button" class="pq-btn ghost mini" data-act="moveBatch" data-batch="${b.id}" data-dir="1" ${nav.down ? "" : "disabled"} aria-label="Move down">↓</button>${nav.stack ? `<button type="button" class="pq-btn ghost mini" data-act="stackBatch" data-batch="${b.id}" title="Combine with the batch below">Stack ↓</button>` : ""}<select data-act="sendBatch" data-batch="${b.id}" aria-label="Move batch to printer">${printerOptions(null, { blank: "Move to…", exclude: printer })}</select>`;
  return `<div class="batch ${b.state}"><div class="bt"><input value="${esc(b.name)}" data-act="renameBatch" data-batch="${b.id}" aria-label="Batch name"><span class="state ${b.state}">${stateLabel}</span></div>
    <div class="when mono">${when} · ${fmtHours(hours)}${b.hoursOverride != null ? ' <span title="Typed-in time, estimate was ' + fmtHours(estimatedHours(b)) + '">edited</span>' : ""}</div>
    ${ui.editTimeFor === b.id ? `<form class="sform" data-act="setBatchHours" data-batch="${b.id}"><div class="srow"><label>Print time in hours (from your slicer)<input name="hours" type="number" min="0.25" max="200" step="0.25" value="${batchHours(b)}" required></label></div><div class="srow"><button type="submit" class="pq-btn mini accent">Save time</button>${b.hoursOverride != null ? `<button type="button" class="pq-btn ghost mini" data-act="useEstimate" data-batch="${b.id}">Use estimate (${fmtHours(estimatedHours(b))})</button>` : ""}<button type="button" class="pq-btn ghost mini" data-act="editTime" data-batch="${b.id}">Cancel</button></div></form>` : ""}
    ${body}
    <div class="bctl">${moves}${live ? `<button type="button" class="pq-btn ghost mini" data-act="armBatch" data-batch="${b.id}">+ Add</button><button type="button" class="pq-btn ghost mini" data-act="editTime" data-batch="${b.id}">Edit time</button>` : ""}<span class="sp"></span>${primary}</div></div>`;
}
//@@QUEUES@@
// A lane shows what is on the printer and what waits. Finalized batches are history, behind a button, and are stepped over by the move buttons.
function viewQueues() { return PRINTERS.map((p) => { const slots = laneSchedule(p); const live = slots.filter((s) => LIVE.has(s.batch.state)); const now = slots.filter((s) => s.batch.state !== B.DONE); const past = slots.filter((s) => s.batch.state === B.DONE); const open = String(ui.hist) === String(p); const hours = sum(live, (s) => s.hours); let pos = 0;
  const card = (s, i) => { const b = s.batch; const prev = now[i - 1], next = now[i + 1]; return viewBatch(p, s, { pos: b.state === B.QUEUED ? ++pos : 0, up: !!prev && !(b.state !== B.PRINTING && prev.batch.state === B.PRINTING), down: !!next, stack: LIVE.has(b.state) && !!next && next.batch.state === B.QUEUED }); };
  return `<section class="lane" data-lane="${p}" style="--pc:${printerColor(p)}"><div class="lhead"><h2>Printer ${p}</h2><span class="sub mono">${now.length ? `${plural(now.length, "batch", "batches")} · ${fmtHours(hours)}` : "idle"}</span></div>${hours ? `<div class="bar">${live.map((s) => `<i style="flex:${s.hours}" title="${esc(s.batch.name)} · ${fmtHours(s.hours)}"></i>`).join("")}</div><div class="sub">Clear by <b class="mono">${clock(startMinutes() + Math.round(hours * 60))}</b></div>` : ""}${now.map(card).join("")}<button type="button" class="pq-btn ghost mini newstock" data-act="arm" data-printer="${p}" data-keep="1">+ Add pieces</button>${past.length ? `<button type="button" class="pq-btn ghost mini lanehist" data-act="toggleHist" data-printer="${p}" aria-expanded="${open}">History <b class="mono">${past.length}</b></button>${open ? past.map((s) => viewBatch(p, s)).join("") : ""}` : ""}</section>`; }).join(""); }
//@@STATS@@
function viewStats(covered) {
  const k = summary(covered); const review = allBatches().filter(({ batch }) => batch.state === B.REVIEW).length;
  const done = k.doneBy ? (daysFromToday(k.doneBy) === 0 ? "today" : daysFromToday(k.doneBy) === 1 ? "tomorrow" : new Date(k.doneBy + "T12:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })) : "";
  return [`<span><b>${k.toPrint}</b> to print</span>`, `<span><b>${k.orders}</b> ${k.orders === 1 ? "order" : "orders"}</span>`, `<span title="${PRINTERS.length} printers, ${state.hoursPerDay} h a day each"><b>${Math.round(k.hours)} h</b>${done ? " · done by " + esc(done) : ""}</span>`, `<span><b>${k.printing}</b> printing</span>`, review ? `<span class="warn"><b>${review}</b> to finalize</span>` : "", k.fromShelf ? `<span><b>${k.fromShelf}</b> from shelf</span>` : ""].join("");
}
//@@DOCK@@
/* The dock: pick a printer, add pieces, press Printing. It keeps one height while pieces are added, and what it opens (the plate's pieces, the item search)
   grows upward above the printer row, so a second tap never lands on a different control. */
function viewDockPrinters(t) { return laneSummary().map((s) => `<button type="button" class="dp${s.printing ? " run" : ""}" data-act="arm" data-printer="${s.printer}" style="--pc:${printerColor(s.printer)}" aria-pressed="${!!t && t.printer === s.printer}" aria-label="Printer ${s.printer}${s.printing ? ", printing" : ""}"><b><span class="w">Printer </span>${s.printer}</b>${s.printing ? "<i>printing</i>" : s.queued ? `<i>${s.queued} waiting</i>` : ""}</button>`).join(""); }
function viewDockHead(t) {
  if (!t) return '<span class="dsum off">Pick a printer</span><button type="button" class="pq-btn accent" disabled>Printing</button>';
  const b = t.batch; const n = b ? b.items.length : 0; const run = !!b && b.state === B.PRINTING;
  return `<button type="button" class="dsum" data-act="dockToggle" aria-expanded="${!!ui.dockOpen}"><b>Printer ${t.printer}</b><span class="dname">${b ? esc(b.name) : "New plate"}${run ? " · printing" : ""}</span><span class="mono">${n ? `${n}<span class="w"> ${n === 1 ? "piece" : "pieces"}</span> · ${fmtHours(batchHours(b))}` : ""}</span><i>${ui.dockOpen ? "▾" : "▴"}</i></button>${n && !run ? '<button type="button" class="pq-btn ghost mini" data-act="newPlate">New plate</button>' : ""}${run ? '<button type="button" class="pq-btn accent" data-act="disarm">Done</button>' : `<button type="button" class="pq-btn accent" data-act="plateStart" ${n ? "" : "disabled"}>Printing</button>`}`;
}
function viewDockItems(t) {
  const b = t.batch; if (!b || !b.items.length) return "";
  const groups = new Map(); for (const it of b.items) { const k = plateKey(it.spec); if (!groups.has(k)) groups.set(k, { key: k, spec: it.spec, items: [] }); groups.get(k).items.push(it); }
  return [...groups.values()].map((g) => { const n = g.items.length; const stock = g.items.filter((it) => !it.pieceId).length; const who = [...new Set(g.items.filter((it) => it.pieceId).map((it) => customerOf(it.pieceId)).filter(Boolean))]; const at = `data-batch="${b.id}" data-key="${esc(g.key)}"`;
    return `<div class="dr"><span class="dn">${pieceLabel(g.spec)}<span class="sub">${esc([who.slice(0, 3).join(", ") + (who.length > 3 ? ` +${who.length - 3}` : ""), stock ? stock + " for stock" : ""].filter(Boolean).join(" · "))}</span></span><span class="dq"><button type="button" data-act="plateStep" ${at} data-n="${n - 1}" ${n > 1 ? "" : "disabled"} aria-label="One fewer ${esc(g.spec.name)}">−</button><input type="number" min="1" max="50" value="${n}" data-act="plateSet" ${at} aria-label="How many ${esc(g.spec.name)}"><button type="button" data-act="plateStep" ${at} data-n="${n + 1}" ${g.spec.custom ? "disabled" : ""} aria-label="One more ${esc(g.spec.name)}">+</button><button type="button" class="dx" data-act="plateStep" ${at} data-n="0" aria-label="Remove ${esc(g.spec.name)}">✕</button></span></div>`; }).join("");
}
// any item the shop prints, found by a few letters. The best match sits last, next to the box, so Enter or one tap adds it; a tap adds one print.
function viewDockFound() {
  const t = find.trim().toLowerCase().split(/\s+/).filter(Boolean); if (!t.length) return "";
  const covered = coveredPieceIds(); const need = {}; for (const p of PIECE_BY_ID.values()) if (p.inv && !p.custom && !p.onShelf && !covered.has(p.id)) need[p.inv] = (need[p.inv] || 0) + 1;
  const rows = store.inv.filter((r) => r.printed !== false).map((r) => ({ r, sp: specOfInv(r.id) })).filter(({ r, sp }) => matchesQ([sp.name, sp.size, sizeShow(sp), sp.color, r.item].join(" ").toLowerCase(), t))
    .sort((a, z) => (need[z.r.id] || 0) - (need[a.r.id] || 0) || String(a.r.item).localeCompare(String(z.r.item))).slice(0, 8).reverse();
  if (!rows.length) return `<button type="button" class="df" data-act="addInv" data-inv=""><span>+ “${esc(find.trim())}”</span><span class="sub">not in Inventory</span></button>`;
  return rows.map(({ r, sp }) => `<button type="button" class="df" data-act="addInv" data-inv="${esc(r.id)}"><span>${pieceLabel(sp)}</span><span class="sub mono">${[need[r.id] ? need[r.id] + " to print" : "", r.in_stock == null ? "" : r.in_stock + " on shelf"].filter(Boolean).join(" · ")}</span></button>`).join("");
}
//@@SHELL@@
function shell() {
  const VIEWS = [["needs", "Needs printing", "cNeeds"], ["compact", "Compact", "cCompact"], ["byitem", "By item & color", "cGroups"], ["bycolor", "By color", "cColors"], ["queues", "Printer queues", "cQueued"], ["restock", "Restock", "cRestock"]];
  const due = '<label>Ready by <select data-act="due"><option value="all">Any time</option><option value="0">Today (and late)</option><option value="1">Tomorrow</option><option value="3">Next 3 days</option><option value="7">Next 7 days</option></select></label>';
  const hideShelf = '<label><input type="checkbox" data-act="hideShelf"> Hide shelf pieces</label>'; const search = (ph) => `<input type="search" data-act="search" placeholder="${ph}" aria-label="Search pieces" autocomplete="off">`;
  return `<div class="top"><div class="pqstats" id="pqKpis"></div>
    <nav class="views" aria-label="View">${VIEWS.map(([v, l, c]) => `<button type="button" data-act="setView" data-view="${v}" aria-pressed="false">${l} <b id="${c}">0</b></button>`).join("")}<button type="button" class="pq-btn ghost mini" data-act="undo" id="undoBtn" disabled>↶ Undo</button></nav></div>
    <div id="pqErr" class="err"></div>
    <section id="vNeeds" hidden><div class="pqsearch">${due}<label>Look ahead <input id="ahead" data-act="setAhead" type="number" min="1" max="60" style="width:4.5em;padding:4px"> days</label>${hideShelf}${search("Search item, color, size, customer…")}</div><div id="gapNeeds"></div><div id="orders" class="orders"></div></section>
    <section id="vByItem" hidden><div class="pqsearch">${due}${hideShelf}${search("Search item, color, size, customer…")}</div><div id="gapByItem"></div><div id="batchByItem"></div><div id="groups" class="groups"></div></section>
    <section id="vByColor" hidden><div class="pqsearch">${due}${hideShelf}${search("Search color, item, customer…")}</div><div id="colors" class="groups"></div></section>
    <section id="vCompact" hidden><div class="pqsearch">${due}${search("Search color, item, customer…")}</div><div id="compact" class="compact"></div></section>
    <section id="vQueues" hidden><div class="settings"><label>Queue starts <input id="startAt" data-act="setStartAt" type="time" value="08:00"></label><label>Print hours per printer per day <input id="hpd" data-act="setHpd" type="number" min="1" max="24" style="width:4.5em"></label></div><div id="batchQueues"></div><div id="lanes" class="lanes"></div></section>
    <section id="vRestock" hidden><div class="settings"><label>Keep enough on the shelf for <input id="weeks" data-act="setWeeks" type="number" min="0" max="8" step="0.5" style="width:4.5em"> week(s) of sales</label><span>or your keep-on-hand number, whichever is higher. Free = shelf left after open orders take theirs, plus stock already queued.</span></div><div id="restock" class="groups"></div></section>
    <div class="dock" id="dock"><div class="dbody" id="dBody" hidden><div id="dItems"></div><div id="dFound"></div><input type="search" id="dFind" data-act="find" placeholder="Add any item…" aria-label="Add any item" autocomplete="off"></div><div class="dprinters" id="dPrinters"></div><div class="dhead" id="dHead"></div></div>`;
}
//@@RENDER@@
function render() {
  if (!host) return;
  if (holdRender) { renderDue = true; return; } // a typed box was committed by the press of a button: redraw once that click has landed
  const q = (s) => host.querySelector(s);
  q("#pqErr").textContent = loadErr ? "⚠ Print plan didn't load: " + loadErr : saveErr ? "⚠ Print plan not saved: " + saveErr : store.errs.plan || "";
  const covered = coveredPieceIds(); const view = ui.view;
  // pieces this tab just added stay listed, ticked, while their batch is still queued or printing; the lists read them as not yet covered
  const where = liveAt(); for (const id of [...added]) if (!where.has(id)) added.delete(id); STICKY = new Map([...added].map((id) => [id, where.get(id)]));
  const listed = STICKY.size ? new Set([...covered].filter((id) => !STICKY.has(id))) : covered;
  const t = target(); host.classList.toggle("armed", !!t); host.style.setProperty("--tc", t ? printerColor(t.printer) : "transparent");
  host.querySelectorAll("[data-act=hideShelf]").forEach((c) => (c.checked = !!ui.hideShelf)); host.querySelectorAll("[data-act=due]").forEach((c) => (c.value = ui.due || "all"));
  host.querySelectorAll("[data-act=search]").forEach((s) => { if (document.activeElement !== s && s.value !== (ui.q || "")) s.value = ui.q || ""; });
  host.querySelectorAll("[data-act=setView]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
  const SECTIONS = { needs: "#vNeeds", compact: "#vCompact", byitem: "#vByItem", bycolor: "#vByColor", queues: "#vQueues", restock: "#vRestock" }; for (const [v, sel] of Object.entries(SECTIONS)) q(sel).hidden = v !== view;
  const sp = shelfPlan(covered);
  q("#cNeeds").textContent = sp.toPrint.length; q("#cGroups").textContent = new Set(sp.toPrint.map(groupKey)).size; q("#cColors").textContent = new Set(sp.toPrint.map(colorKey)).size; q("#cCompact").textContent = colorPieces(covered).filter((p) => !sp.shelfIds.has(p.id)).length; q("#cQueued").textContent = sum(allBatches().filter(({ batch }) => batch.state !== B.DONE), ({ batch }) => batch.items.length); q("#cRestock").textContent = restockRows(covered).filter((r) => r.suggest > 0).length;
  const BODIES = { needs: "#orders", compact: "#compact", byitem: "#groups", bycolor: "#colors", queues: "#lanes", restock: "#restock" }; for (const [v, sel] of Object.entries(BODIES)) if (v !== view) setHTML(q(sel), "");
  setHTML(q("#gapNeeds"), view === "needs" ? viewGapBanner(covered) : ""); setHTML(q("#gapByItem"), view === "byitem" ? viewGapBanner(covered) : "");
  if (view === "needs") { if (document.activeElement !== q("#ahead")) q("#ahead").value = ui.ahead; setHTML(q("#orders"), viewNeeds(listed)); }
  if (view === "byitem") setHTML(q("#groups"), viewByItem(listed));
  if (view === "bycolor") setHTML(q("#colors"), viewByColor(listed));
  if (view === "compact") setHTML(q("#compact"), viewCompact(listed));
  if (view === "queues") { if (document.activeElement !== q("#startAt")) q("#startAt").value = ui.startAt; if (document.activeElement !== q("#hpd")) q("#hpd").value = state.hoursPerDay; setHTML(q("#lanes"), viewQueues()); }
  if (view === "restock") { if (document.activeElement !== q("#weeks")) q("#weeks").value = state.restockWeeks; setHTML(q("#restock"), viewRestock(covered)); }
  setHTML(q("#pqKpis"), viewStats(covered));
  const sugg = view === "byitem" || view === "queues" ? viewBatchSuggestions(covered) : ""; setHTML(q("#batchByItem"), view === "byitem" ? sugg : ""); setHTML(q("#batchQueues"), view === "queues" ? sugg : "");
  const ub = q("#undoBtn"); const last = history[history.length - 1]; ub.disabled = !last; ub.title = last ? "Undo " + (UNDO_LABEL[last.label] || last.label) : "Nothing to undo";
  q("#dock").hidden = view === "restock"; setHTML(q("#dPrinters"), viewDockPrinters(t)); setHTML(q("#dHead"), viewDockHead(t));
  const body = q("#dBody"); body.hidden = !t || !ui.dockOpen; setHTML(q("#dItems"), body.hidden ? "" : viewDockItems(t)); setHTML(q("#dFound"), body.hidden ? "" : viewDockFound());
  const f = q("#dFind"); if (document.activeElement !== f && f.value !== find) f.value = find;
}
