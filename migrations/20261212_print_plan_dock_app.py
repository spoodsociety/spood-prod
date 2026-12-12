# Print Plan, Dec 12 2026: pick a printer, add pieces, press Printing. Rewrites printplan.js in place (run once, on the file as it was at 3fba071).
# Usage: 20261212_print_plan_dock_app.py printplan.js 20261212_print_plan_dock_blocks.js ; then 20261212_print_plan_dock_next.py builds next/printplan.js from it.
import sys, re
PATH = sys.argv[1]
L = open(PATH, encoding="utf-8").read().split("\n")
def at(prefix, start=0):
    hits = [i for i in range(start, len(L)) if L[i].lstrip().startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]
def line(prefix, new): L[at(prefix)] = new
def sub(prefix, old, new, count=1):
    i = at(prefix); assert L[i].count(old) == count, (prefix, old[:60], L[i].count(old)); L[i] = L[i].replace(old, new)
def first(prefix, start):
    for i in range(start, len(L)):
        if L[i].lstrip().startswith(prefix): return i
    raise AssertionError(prefix)
def span(a0, last, new):
    a = at(a0); b = first(last, a); L[a:b + 1] = [] if new is None else new.split("\n")
def after(prefix, new): i = at(prefix); L[i + 1:i + 1] = new.split("\n")
def drop(prefix): del L[at(prefix)]

# ---- header comment, catalog lists no screen uses any more
line("// Print Plan: assign pieces", "// Print Plan: pick a printer, add pieces to its plate, press Printing; then run batches and finalize. Line states save to order_lines (set_line_state);")
sub("let ORDERS = [], ORDER_BY_ID", ", CATALOG_ITEMS = [], CATALOG_COLORS = []", "")
span("const invParts = store.inv.map", "CATALOG_COLORS = [...new Set", None)

# ---- ui
line("let ui = { view:", r'''let ui = { view: "needs", ahead: 3, sort: null, openGroups: [], openColors: [], startAt: "08:00", q: "", due: "all", hideShelf: false, gapAll: false, batchOpen: false, editTimeFor: null, hist: null, dockOpen: false };''')
after("try { const u = JSON.parse(localStorage.getItem(UI_KEY)", r'''for (const k of ["picks", "commitMode", "stockFormFor"]) delete ui[k]; // settings of the screen before Dec 12
// The printer being loaded. Pieces are added to its plate (a queued batch on that printer) and "Printing" starts it. Kept for this tab only and never saved,
// so a printer picked earlier is not added to by accident. lastPlate is the plate this tab last added to: it lets an add or a start find its plate again after a stale save renumbers it.
let tgt = null, lastPlate = null, find = ""; const added = new Set(); let STICKY = new Map();''')

# ---- selectors
drop("const livePicks = (covered = coveredPieceIds()) =>")
after("const stockKey = (spec) =>", r'''// the printer being loaded and its plate; a plate that was finished, moved or removed from anywhere is let go, the printer stays picked
function target() { if (!tgt || !state.lanes[tgt.printer]) return null; const b = tgt.batch ? state.lanes[tgt.printer].find((x) => x.id === tgt.batch && LIVE.has(x.state)) : null; return { printer: tgt.printer, batch: b || null }; }
const lastQueued = (printer) => [...(state.lanes[printer] || [])].reverse().find((b) => b.state === B.QUEUED) || null;
// where each order piece sits while its batch is queued or printing
function liveAt() { const m = new Map(); for (const { printer, batch: b } of allBatches()) if (LIVE.has(b.state)) for (const it of b.items) if (it.pieceId) m.set(it.pieceId, { printer, batch: b.id }); return m; }
const plateKey = (spec) => (spec.custom ? "c:" : "") + stockKey(spec);
// the open pieces a print of this item goes to, soonest ready-by first; a piece the shelf covers is left to the shelf
const openFor = (key, covered) => [...PIECE_BY_ID.values()].filter((p) => !covered.has(p.id) && !p.onShelf && !p.custom && stockKey(p) === key);
const readyOf = (it) => orderOf(it.pieceId)?.readyBy || NO_DATE;
const specOfInv = (id) => { const sp = lineSpec({ notion_inventory_id: id }); return { name: sp.name, size: sp.size || "", color: sp.color || "", inv: id, custom: !!sp.custom }; };''')

# ---- actions
span("commitPicks(picks) {", "return `Committed ${plural(made", r'''  // Add to a printer's plate: the pieces picked from a list, and/or n prints of one item. A print of an item goes to the open order that is ready soonest;
  // past what orders need it is a stock piece. The plate is the batch being loaded; with none, a new batch at the end of that printer's queue.
  plateAdd(printer, batchId, ids, spec, n) {
    printer = Number(printer); const lane = state.lanes[printer]; if (!lane) return;
    const covered = coveredPieceIds(); const items = []; const take = (pc) => { covered.add(pc.id); items.push({ uid: pc.id, pieceId: pc.id, spec: specOf(pc), hours: pc.hours }); };
    for (const id of ids || []) { const pc = PIECE_BY_ID.get(id); if (pc && !covered.has(id)) take(pc); }
    n = spec ? clamp(Math.round(Number(n) || 0), 0, 50) : 0;
    if (n) { const open = spec.custom ? [] : openFor(stockKey(spec), covered); for (let i = 0; i < n; i++) { const pc = open.shift(); if (pc) take(pc); else items.push({ uid: nextId("s"), pieceId: null, spec: { ...spec }, hours: hoursFor(spec.name, spec.size, spec.inv) }); } }
    if (!items.length) return "Already queued or printed";
    const live = (id) => (id ? lane.find((b) => b.id === id && LIVE.has(b.state)) : null);
    let batch = live(batchId) || (batchId && lastPlate && lastPlate.printer === printer ? live(lastPlate.batch) : null);
    if (!batch) { batch = { id: nextId("b"), name: "", state: B.QUEUED, items: [] }; batch.name = "Batch " + state.seq; lane.push(batch); }
    batch.items.push(...items); tgt = lastPlate = { printer, batch: batch.id }; for (const it of items) if (it.pieceId) added.add(it.pieceId);
  },
  // the plate's count of one item: more adds prints (orders first, then stock); fewer takes stock pieces off first, then the order that is ready last
  plateQty(batchId, key, qty) {
    const at = locate(batchId); if (!at || !LIVE.has(at.batch.state)) return; const mine = at.batch.items.filter((it) => plateKey(it.spec) === key); if (!mine.length) return;
    qty = clamp(Math.round(Number(qty) || 0), 0, 50); const d = qty - mine.length; if (!d) return;
    if (d > 0) return actions.plateAdd(at.printer, at.batch.id, [], mine[0].spec, d);
    const drop = new Set([...mine.filter((it) => !it.pieceId).reverse(), ...mine.filter((it) => it.pieceId).sort((a, z) => readyOf(z).localeCompare(readyOf(a)))].slice(0, -d).map((it) => it.uid));
    at.batch.items = at.batch.items.filter((it) => !drop.has(it.uid)); drop.forEach((id) => added.delete(id)); if (!at.batch.items.length) at.list.splice(at.index, 1);
  },
  // take order pieces back off the queued or printing batch that holds them; a batch left with nothing disappears
  plateDrop(ids) { const drop = new Set(ids); for (const p of PRINTERS) state.lanes[p] = state.lanes[p].filter((b) => { if (!LIVE.has(b.state)) return true; const keep = b.items.filter((it) => !(it.pieceId && drop.has(it.pieceId))); if (keep.length === b.items.length) return true; b.items = keep; return keep.length > 0; }); ids.forEach((id) => added.delete(id)); },
  plateStart(printer, batchId) { const lane = state.lanes[Number(printer)] || []; const b = lane.find((x) => x.id === batchId && x.state === B.QUEUED) || (lastPlate && lastPlate.printer === Number(printer) ? lane.find((x) => x.id === lastPlate.batch && x.state === B.QUEUED) : null); if (!b || !b.items.length) return; b.state = B.PRINTING; return `${b.name} printing on Printer ${Number(printer)}`; },''')
i = at("plateStart(printer, batchId) {"); assert L[i + 1] == "  },", L[i + 1]; del L[i + 1]
drop("ids.forEach((id) => delete ui.picks[id]);")
line("moveBatch(id, dir) {", r'''  moveBatch(id, dir) { const at = locate(id); if (!at) return; let j = at.index + dir; while (at.list[j] && at.list[j].state === B.DONE) j += dir; if (!at.list[j]) return; [at.list[at.index], at.list[j]] = [at.list[j], at.list[at.index]]; }, // finalized batches are history: a move steps over them''')
line("stackBatch(id) {", r'''  stackBatch(id) { const at = locate(id); if (!at || !LIVE.has(at.batch.state)) return; const below = at.list.slice(at.index + 1).find((b) => b.state !== B.DONE); if (!below || below.state !== B.QUEUED) return; at.batch.items.push(...below.items); at.list.splice(at.list.indexOf(below), 1); return "Stacked into " + at.batch.name; },''')
sub("removeItem(id, uid) {", "if (it.pieceId) delete ui.picks[it.pieceId];", "if (it.pieceId) added.delete(it.pieceId);")
drop("newStockBatch(printer) {")
drop("addPiece(id, pieceId) {")
drop("addStock(id, spec, qty) {")
sub("queueSuggestion(key, printer, pieceIds) {", " pcs.forEach((p) => delete ui.picks[p.id]);", "")
line("const UNDOABLE = new Set(", r'''const UNDOABLE = new Set(["plateAdd", "plateQty", "plateDrop", "plateStart", "queueFromBin", "moveBatch", "stackBatch", "sendBatch", "startBatch", "finishPrinting", "backToPrinting", "setDest", "dupItem", "setReprint", "reprintItem", "finalize", "reopen", "removeItem", "queueSuggestion", "setBatchHours", "restockAdd", "dismissPending", "renameBatch"]);
const UNDO_LABEL = { plateAdd: "the add", plateQty: "the count", plateDrop: "the remove", plateStart: "Printing", startBatch: "Start", finishPrinting: "Done printing", backToPrinting: "Back to printing", finalize: "Finalize", reopen: "Reopen", moveBatch: "the move", sendBatch: "the move", stackBatch: "Stack", removeItem: "the remove", dupItem: "the duplicate", queueFromBin: "the add", queueSuggestion: "the batch", restockAdd: "the restock", renameBatch: "the rename", setBatchHours: "the time" };''')
sub("function undo() {", 'toast("Undid " + last.label);', 'toast("Undid " + (UNDO_LABEL[last.label] || last.label));')

# ---- views: add buttons instead of printer dropdowns
line("const pickAttrs = (printer) =>", r'''// "+" puts pieces on the picked printer's plate. A piece just added stays where it is, ticked with its printer, until the view changes or its plate starts:
// nothing moves under a finger, and a second tap takes it back off. all: a button for a group, with how many it adds.
function addBtn(ps, { all = false, shelf = false, label = "" } = {}) {
  const todo = ps.filter((p) => !STICKY.has(p.id)); const done = ps.filter((p) => STICKY.has(p.id));
  if (todo.length) return `<button type="button" class="pq-add${all ? " all" : ""}${shelf ? " shelf" : ""}" data-act="add" data-ids="${esc(todo.map((p) => p.id).join(","))}" title="${shelf ? "Print anyway" : "Add"}" aria-label="Add ${esc(label)}">+${all ? todo.length : ""}</button>`;
  if (!done.length) return "";
  const pr = STICKY.get(done[0].id).printer; return `<button type="button" class="pq-add on${all ? " all" : ""}" style="--pc:${printerColor(pr)}" data-act="unadd" data-ids="${esc(done.map((p) => p.id).join(","))}" title="Take off Printer ${pr}" aria-label="Take ${esc(label)} off Printer ${pr}">✓ P${pr}</button>`;
}
const stockNote = (st) => (st.note ? "Stock not tracked" : `${st.qty ?? 0} in stock`);
// what the shop knows about a piece that still needs a print, in one line: short for the look-ahead, shelf, recent orders, how many are due
function pieceNotes(p, gap, up) { const st = stockFor(p); const sold = sold7For(p); return [gap?.short ? `<span class="gapnote" title="${esc(gapTitle(gap))}">Short ${gap.short}</span>` : "", p.conflict ? `<span class="dup miss">${esc(p.conflict)}</span>` : "", st == null ? (p.custom ? `<span class="dup${p.dims ? "" : " miss"}">${esc(p.dims ? "Custom · " + p.dims : "Custom size missing")}</span>` : `<span class="dup">Not in Inventory</span>`) : `<span class="dup${st.qty > 0 ? " instock" : ""}">${esc(stockNote(st))}</span>`, sold ? `<span class="dup" title="Ordered in the last 7 days">${sold} ordered in 7 d</span>` : "", up?.n > 1 ? `<span class="dup" title="Needed in the next ${plural(ui.ahead, "day")}">${up.n} due in ${ui.ahead} d${sizeBreakdown(up.sizes)}</span>` : ""].filter(Boolean).join(""); }''')

# Needs printing (cards)
span("function viewNeeds(covered) {", "}).join(\"\");", "@@NEEDS@@")
i = at("@@NEEDS@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i + 1]

# By item & color
sub("return `<div class=\"ghead\">${head}<span>Printer</span></div>`", "<span>Printer</span>", "<span></span>")
sub("const nShelf = r.open.filter((p) => shelf.has(p.id)).length;", " const picks = [...new Set(r.open.map((p) => ui.picks[p.id] || 0))]; const groupPick = !r.open.length ? 0 : picks.length === 1 ? picks[0] : \"mixed\";", "")
line("<select data-act=\"pickGroup\"", r'''      <span class="gadd">${addBtn(r.open.filter((p) => !shelf.has(p.id)), { all: true, label: "all " + r.name })}</span></summary>''')
sub("<div class=\"gpcs\">${r.open.length ? \"\" :", " const picked = ui.picks[p.id];", "")
sub("<div class=\"gpcs\">${r.open.length ? \"\" :", r'''<select data-act="pick" data-piece="${p.id}" ${pickAttrs(picked)} aria-label="Printer for ${esc(o.customer)}'s ${esc(p.name)}">${printerOptions(picked, shelf.has(p.id) ? { blank: "Pull from shelf" } : undefined)}</select>''', r'''${addBtn([p], { shelf: shelf.has(p.id), label: o.customer + "'s " + p.name })}''')

# Compact
drop("const shortPick = (ps, act, attrs, label) =>")
sub("return `<div class=\"ccard${hot ?", r'''${shortPick(c.pieces, "pickCompactCard", `data-key="${esc(c.key)}"`, "Printer for all " + c.label)}''', r'''<span class="cadd">${addBtn(c.pieces, { all: true, label: "all " + c.label })}</span>''')
sub("return `<div class=\"cr\"><span class=\"cn\"", r'''${shortPick(r.pieces, "pickCompact", `data-key="${esc(r.key)}"`, `Printer for ${r.name} ${r.show} in ${c.label}`)}''', r'''<span class="cadd">${addBtn(r.pieces, { all: true, label: `${r.name} ${r.show} in ${c.label}` })}</span>''')

# By color
drop("const pickOf = (ps) =>")
drop("const sel = (act, attrs, ps, label) =>")
sub("return `<details class=\"grp\" data-cgroup=", "70px 150px\"", "70px 64px\"")
sub("return `<details class=\"grp\" data-cgroup=", r'''${sel("pickColor", `data-color="${esc(c.key)}"`, c.toPrint, "Printer for all " + c.label + " pieces")}''', r'''<span class="gadd">${addBtn(c.toPrint, { all: true, label: "all " + c.label + " pieces" })}</span>''')
sub("<div class=\"gpcs\">${c.items.map((it) =>", r'''${sel("pickColorItem", `data-color="${esc(c.key)}" data-group="${esc(it.key)}"`, it.toPrint, "Printer for " + it.name + " in " + c.label)}''', r'''${addBtn(it.toPrint, { all: true, label: it.name + " in " + c.label })}''')

# the old add form inside a batch
span("function viewStockForm(batchId) {", "<div class=\"srow\"><button type=\"submit\" class=\"pq-btn mini accent\">Add stock</button>", "@@FORM@@")
i = at("@@FORM@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i:i + 2]
sub("function viewLiveItems(b) {", "Empty. Add stock pieces below.", "Empty.")

# batch card, lanes
span("function viewBatch(printer, slot, count) {", "<div class=\"bctl\"><button type=\"button\" class=\"pq-btn ghost mini\" data-act=\"moveBatch\"", "@@BATCH@@")
i = at("@@BATCH@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i + 1]
line("function viewQueues() {", "@@QUEUES@@")

# stats line instead of tiles; dock instead of the commit bar
span("function viewKpis(covered) {", "return [[\"To print\", k.toPrint", "@@STATS@@")
i = at("@@STATS@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i + 1]
line("function viewCommitBar(covered) {", "@@DOCK@@")

# shell and render
span("function shell() {", "<datalist id=\"dlItems\"></datalist>", "@@SHELL@@")
i = at("@@SHELL@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i + 1]
span("function render() {", "q(\"#dlItems\").innerHTML =", "@@RENDER@@")
i = at("@@RENDER@@"); assert L[i + 1] == "}", L[i + 1][:40]; del L[i + 1]

# events
line("const CLICK = { showOrder: (d) => showOrder(d.piece),", r'''const needPrinter = () => { const d = host.querySelector("#dock"); d.classList.remove("flash"); void d.offsetWidth; d.classList.add("flash"); };
// a second tap that lands within a moment of the first on the same control is a double tap, not a change of mind: it must not undo what the first tap did
const tapAt = {}; const quick = (k) => { const now = Date.now(); const was = tapAt[k] || 0; tapAt[k] = now; return now - was < 600; };
const CLICK = { showOrder: (d) => showOrder(d.piece), toggleHist: (d) => uiSet(() => { ui.hist = String(ui.hist) === d.printer ? null : d.printer; }),
  // pick a printer: its last queued batch is the plate being loaded, or a new one starts with the first piece. A second tap lets go.
  arm: (d) => { const p = Number(d.printer); const same = tgt && tgt.printer === p; if (quick("arm" + p) && same) return; if (same && !d.keep) tgt = null; else if (!same) tgt = { printer: p, batch: lastQueued(p)?.id || null }; if (d.keep) ui.dockOpen = true; find = ""; persistUi(); render(); },
  armBatch: (d) => { const at = locate(d.batch); if (!at || !LIVE.has(at.batch.state)) return; tgt = { printer: at.printer, batch: at.batch.id }; ui.dockOpen = true; find = ""; persistUi(); render(); },
  disarm: () => { tgt = null; find = ""; render(); },
  newPlate: () => { if (tgt) tgt = { printer: tgt.printer, batch: null }; render(); },
  dockToggle: () => uiSet(() => { ui.dockOpen = !ui.dockOpen; }),
  add: (d) => { const t = target(); if (!t) return needPrinter(); quick("add" + d.ids); dispatch("plateAdd", t.printer, t.batch ? t.batch.id : null, d.ids.split(","), null, 0); },
  unadd: (d) => { if (!quick("add" + d.ids)) dispatch("plateDrop", d.ids.split(",")); },
  addInv: (d) => { const t = target(); if (!t) return needPrinter(); const spec = d.inv ? specOfInv(d.inv) : { name: find.trim(), size: "", color: "", inv: null, custom: false }; if (!spec.name) return; dispatch("plateAdd", t.printer, t.batch ? t.batch.id : null, [], spec, 1); },
  plateStep: (d) => dispatch("plateQty", d.batch, d.key, Number(d.n)),
  plateStart: () => { const t = target(); if (!t || !t.batch || !t.batch.items.length) return; dispatch("plateStart", t.printer, t.batch.id); tgt = null; find = ""; render(); },''')
sub("setView: (d) => uiSet(() => { ui.view = d.view; }),", "ui.view = d.view; }", "ui.view = d.view; added.clear(); }")
sub("gapGo: (d) => { ui.view = \"byitem\";", "ui.view = \"byitem\";", "ui.view = \"byitem\"; added.clear();")
drop("commitPicks: () => { const picks = livePicks();")
drop("commitGo: () => { const picks = livePicks();")
drop("clearPicks: () => uiSet(() => { ui.picks = {}; }),")
drop("addPiece: (d, el) => { const s = el.closest(\".sform\")")
sub("moveBatch: (d) => dispatch(\"moveBatch\", d.batch, Number(d.dir)),", ", newStockBatch: (d) => dispatch(\"newStockBatch\", Number(d.printer)),", ",")
drop("toggleStockForm: (d) => uiSet(() => { ui.stockFormFor =")
drop("const pickMany = (ids, printer) =>")
line("commitMode: (d, el) => { ui.commitMode = el.value; persistUi(); },", r'''  due: (d, el) => uiSet(() => { ui.due = el.value; }), hideShelf: (d, el) => uiSet(() => { ui.hideShelf = el.checked; }),
  plateSet: (d, el) => { if (el.value === "") return render(); dispatch("plateQty", d.batch, d.key, el.value); },''')
for p in ("pick: (d, el) => pickMany", "pickOrder: (d, el) =>", "pickColor: (d, el) =>", "pickColorItem: (d, el) =>", "pickCompactCard: (d, el) =>", "pickCompact: (d, el) =>", "pickGroup: (d, el) =>"): drop(p)
sub("export function showQueues() {", "ui.view = \"queues\";", "ui.view = \"queues\"; added.clear();")

# init
sub("host.addEventListener(\"click\", (e) => { if (e.target.closest(\"summary select\")) e.preventDefault(); }, true);", "summary select", "summary select, summary .pq-add")
line("host.addEventListener(\"input\", (e) =>", r'''  host.addEventListener("input", (e) => { const f = e.target.closest("[data-act=find]"); if (f) { find = f.value; render(); return; } const el = e.target.closest("[data-act=search]"); if (!el) return; ui.q = el.value; persistUi(); render(); });
  host.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id === "dFind") { e.preventDefault(); host.querySelector("#dFound .df:last-child")?.click(); } });''')
sub("host.addEventListener(\"submit\", (e) =>", r''' const form = e.target.closest("form[data-act=addStock]"); if (!form) return; e.preventDefault(); const fd = new FormData(form); const name = String(fd.get("item") || "").trim(); if (!name) return; dispatch("addStock", form.dataset.batch, { name, size: String(fd.get("size") || ""), color: String(fd.get("color") || "").trim(), inv: null, custom: false }, fd.get("qty"));''', "")

# the short banner says less
sub("return `<div class=\"gapbanner${big.length ? \" big\" : \"\"}\">", r"""<b>${plural(total, "piece")} short for the next ${plural(ui.ahead, "day")}</b> <span class="sub">across ${plural(list.length, "item")}. Shelf and queued stock can't cover these.</span>""", r"""<b>${total} short for the next ${plural(ui.ahead, "day")}</b> <span class="sub">${plural(list.length, "item")}</span>""")
sub("if (!list.length) return `<div class=\"gapbanner ok\">", "Shelf and queued stock cover everything shipping in the next ${plural(ui.ahead, \"day\")}.", "Nothing short for the next ${plural(ui.ahead, \"day\")}.")

# ---- the new blocks
BLOCKS = {}
cur = None
for ln in open(sys.argv[2], encoding="utf-8").read().split("\n"):
    m = re.match(r"^//@@(\w+)@@$", ln)
    if m: cur = m.group(1); BLOCKS[cur] = []; continue
    if cur: BLOCKS[cur].append(ln)
for k, v in BLOCKS.items():
    while v and v[-1] == "": v.pop()
    i = at("@@" + k + "@@"); L[i:i + 1] = v
left = [x for x in L if "@@" in x]; assert not left, left
src = "\n".join(L)
for gone in ():
    pass
for gone in ("ui.picks", "pickAttrs", "livePicks", "commitMode", "stockFormFor", "viewStockForm", "viewCommitBar", "viewKpis", "CATALOG_ITEMS", "shortPick", "dlItems", "addPieceSel", "newStockBatch"):
    hits = [x[:110] for x in src.replace('["picks", "commitMode", "stockFormFor"]', "").split("\n") if gone in x]
    assert not hits, (gone, hits)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, len(L), "lines")
