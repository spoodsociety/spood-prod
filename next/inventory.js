// Inventory: shelf view (tiles per variation), list view (end-of-day count), counts and adjustments through apply_moves.
import * as db from "../supabase.js";
import { $, esc, plural, store, onChange, owed, rowParts, sizeLabel, sizeShow, sizeOptions, toast, modal, reloadInventory, setErr, afterPress, shipBy, fmtDay, cleanText, invRowOf, eff, lineKind, loadCatalog, invalidateCatalog, cat } from "../orders.js";

const PRODUCT_ORDER = ["Cosmic", "Galaxy", "Gothic", "Haunted", "Neon Halloween", "Woodland", "Yeti", "Ocean", "Christmas", "Celestial Bat"];
const TAIL = ["Floor Inserts", "No collection", "Supplies"];
const TYPE_ORDER = ["Hide", "Ledge", "Climb", "Floor Insert", "Insert", "Figure", "Part", "Enclosure", "Add-on", "Supply", "Kit", "Set"];
const SIZE_ORDER = ["Mini", "Sling Size", "Small", "Small Magnetic", "Standard", "Large", "", "Custom", ""];
const sizeRank = (s) => { const i = SIZE_ORDER.indexOf(s); return i < 0 ? 6 : s ? i : 8; }; // a size not listed sorts after Large
// An item's type is the one set in Items (inventory_rows.category). Guessing it from the name is only for a row read before that field was there.
const typeOf = (r) => r.category || (/climb|wall|tree|tower/i.test(r.item) ? "Climb" : /floor|insert|substrate|wrap|panel/i.test(r.item) ? "Floor Insert" : /ledge|rock|cloud|window|bat\b/i.test(r.item) ? "Ledge" : /enclosure|kit|feeder|bowl/i.test(r.item) ? "Supply" : "Hide");
function collOf(r, type) { const c = r.collection || ""; if (/^floor/i.test(c) || (type === "Floor Insert" && (!c || c === "Natural"))) return "Floor Inserts"; if (!c || c === "Natural" || c === "Other") return /^(Supply|Add-on|Kit|Set|Enclosure)$/.test(type) ? "Supplies" : "No collection"; return c; }
function itemName(base, coll) { let n = base; for (const pre of [coll, ...PRODUCT_ORDER, "Floor Insert", "Floor"]) { const m = n.match(new RegExp("^" + pre.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*-\\s*(.+)$", "i")); if (m) { n = m[1]; break; } } return n.trim() || base; }

let host = null;
let mode = "shelf", filter = "have", coll = "all", LGROUP = "coll", openV = null, panelMode = "count";
try { mode = localStorage.getItem("spood.inv.mode") === "list" ? "list" : "shelf"; LGROUP = localStorage.getItem("spood.inv.group") === "type" ? "type" : "coll"; } catch (e) {}
if (mode === "list") filter = "all"; // a count has to offer the items the app holds at 0 too
const edits = new Map(); // id -> new count typed in list view (not saved yet)
const bases = new Map(); // id -> the shelf count the person was looking at when they started that edit (sent as `expect`)
const touched = new Set(); const OPENC = new Set(), OPENI = new Set();
let saving = false;

// every open order holding or waiting on this piece, by where its pieces stand: shelf pieces dealt to it, pieces printed and in its bin, pieces it still needs
function ordersFor(r) { const com = [], bin = [], need = []; for (const o of store.open) for (const l of o.lines || []) { if (l.notion_inventory_id !== r.id || l.packed) continue; const e = eff(l); const qty = Number(l.qty) || 1; const row = (n, extra) => ({ customer: o.customer, qty: n, shipBy: shipBy(o), extra });
    if (l.print_state === "printed") { bin.push(row(qty)); continue; }
    const a = Math.min(qty, e.st === "shelf" ? qty : Number(e.a) || 0); if (a > 0) com.push(row(a)); if (qty - a > 0) need.push(row(qty - a, l.print_state === "printing" ? "printing" : "")); }
  return { com, bin, need }; }
// pieces printed for an order and sitting in its bin: Done, not packed. They are stock, held by that order until packed.
function binStock() { const m = new Map(); for (const o of store.open) for (const l of o.lines || []) { if (!l.notion_inventory_id || l.packed || l.print_state !== "printed") continue; m.set(l.notion_inventory_id, (m.get(l.notion_inventory_id) || 0) + (Number(l.qty) || 1)); } return m; }
function build() { const BINS = binStock();
  const V = store.inv.map((r) => { const sp = rowParts(r); const type = typeOf(r); const c = collOf(r, type); const item = r.product ? sp.base : itemName(sp.base, c); const need = owed.get(r.id) || 0; const stock = r.in_stock; const used = stock == null ? 0 : Math.min(Math.max(0, stock), need);
    return { id: r.id, r, bins: BINS.get(r.id) || 0, item, base: sp.base, size: sp.size, color: sp.color, coll: c, type, stock, val: edits.has(r.id) ? edits.get(r.id) : stock, need, used, tracked: stock != null }; });
  const by = new Map(); const ITEMS = [];
  V.forEach((v) => { const k = v.r.product_id ? "p|" + v.r.product_id : v.coll + "|" + v.item.toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/\s+hide$/, "").trim(); if (!by.has(k)) { by.set(k, { key: k, name: v.item, coll: v.coll, type: v.type, vars: [] }); ITEMS.push(by.get(k)); } const it = by.get(k); if (v.item.length > it.name.length) it.name = v.item; it.vars.push(v); });
  ITEMS.forEach((it) => { it.vars.forEach((v) => (v.item = it.name)); it.vars.sort((a, b) => sizeRank(a.size) - sizeRank(b.size) || String(a.color).localeCompare(String(b.color))); });
  ITEMS.sort((a, b) => a.name.localeCompare(b.name));
  const present = new Set(V.map((v) => v.coll));
  const COLLS = [...PRODUCT_ORDER.filter((c) => present.has(c)), ...[...present].filter((c) => !PRODUCT_ORDER.includes(c) && !TAIL.includes(c)).sort(), ...TAIL.filter((c) => present.has(c))];
  return { V, ITEMS, COLLS };
}
let D = { V: [], ITEMS: [], COLLS: [] };
const status = (v) => (!v.tracked ? "nt" : v.need > v.used ? "short" : (v.val ?? 0) <= 0 ? "out" : "ok");
const label = (v) => [v.size ? sizeShow({ size: v.size, inv: v.r && v.r.id }) : "", v.color].filter(Boolean).join(" · ") || "One style";
const shortBy = (v) => Math.max(0, v.need - v.used);
// "have": on the shelf, needed by an open order, or being edited. The shelf opens on this, so empty boxes do not bury the ones that matter; a search looks everywhere.
const have = (v) => (v.val ?? 0) > 0 || v.need > 0 || v.bins > 0 || edits.has(v.id);
function passes(v) { const q = (host.querySelector("#q")?.value || "").trim().toLowerCase(); if (q && !(v.base + " " + v.size + " " + v.color + " " + v.coll + " " + (v.r.aka || "")).toLowerCase().includes(q)) return false; if (filter === "have") return !!q || have(v); if (filter === "short") return status(v) === "short"; if (filter === "out") return v.tracked && (v.val ?? 0) === 0; if (filter === "changed") return edits.has(v.id); return true; }
function setCount(v, raw) { if (raw === "" || raw == null) return; const n = Math.max(0, Math.round(Number(raw) || 0)); if (n === v.stock) { edits.delete(v.id); bases.delete(v.id); } else { if (!bases.has(v.id)) bases.set(v.id, v.stock || 0); edits.set(v.id, n); } touched.add(v.id); }

// The panel counts what the tile shows: shelf + pieces in order bins. An edit is still kept, and saved, as the shelf count.
function setTotal(v, raw) { if (raw === "" || raw == null) return; const n = Math.max(0, Math.round(Number(raw) || 0)); if (n < v.bins) setErr("inv:" + v.id, `${v.bins} in order bins until packed`); else if (/in order bins until packed$/.test(store.errs["inv:" + v.id] || "")) setErr("inv:" + v.id, ""); setCount(v, Math.max(0, n - v.bins)); }
function renderFilters() { const c = { have: 0, all: D.V.length, short: 0, out: 0, changed: edits.size }; D.V.forEach((v) => { const s = status(v); if (have(v)) c.have++; if (s === "short") c.short++; if (v.tracked && (v.val ?? 0) === 0) c.out++; }); host.querySelector("#filters").innerHTML = [["have", "On shelf or needed", c.have, ""], ["all", "All items", c.all, ""], ["short", "Short for orders", c.short, "short"], ["out", "Out of stock", c.out, "out"], ["changed", "Changed, not saved", c.changed, "low"]].map(([k, l, n, cls]) => `<button type="button" class="fchip ${cls}" data-filter="${k}" aria-pressed="${filter === k}"><b class="mono">${n}</b><span>${l}</span></button>`).join(""); }
function renderRail() { const sb = {}, nb = {}; D.V.forEach((v) => { if (status(v) === "short") sb[v.coll] = (sb[v.coll] || 0) + 1; nb[v.coll] = (nb[v.coll] || 0) + 1; }); host.querySelector("#rail").innerHTML = [["all", "All collections"]].concat(D.COLLS.map((c) => [c, c])).map(([k, l]) => { const s = k === "all" ? Object.values(sb).reduce((a, b) => a + b, 0) : sb[k] || 0; return `<button type="button" data-coll="${esc(k)}" aria-current="${coll === k}"><span>${esc(l)}</span>${s ? `<span class="dot" title="${s} short for orders">${s}</span>` : `<span class="cnt">${k === "all" ? D.V.length : nb[k] || 0}</span>`}</button>`; }).join(""); }
function tile(v) { const s = status(v); const sh = s === "short" ? shortBy(v) : 0; return `<button type="button" class="tile ${s}${edits.has(v.id) ? " changed" : ""}" data-v="${esc(v.id)}" aria-label="${esc(v.item + " " + label(v) + ": " + (v.tracked ? v.val : "not tracked") + " on shelf" + (v.bins ? ", " + v.bins + " in bins" : ""))}"><span class="tl">${v.size && v.color ? `<em>${esc(sizeShow({ size: v.size, inv: v.r && v.r.id }))}</em>${esc(v.color)}` : esc(label(v))}${sh ? `<span class="need">short ${sh}</span>` : ""}${v.bins ? `<span class="inbin" title="Printed for an order. In its bin until packed.">${v.bins} in bins</span>` : ""}${v.used ? `<span class="held" title="${v.used} promised to open orders">${v.used} committed · ${Math.max(0, (v.val || 0) - v.used)} free</span>` : ""}</span><span class="tn">${v.tracked ? v.val + v.bins : "–"}</span></button>`; }
function renderShelf() {
  const list = D.ITEMS.filter((it) => coll === "all" || it.coll === coll).map((it) => ({ it, vs: it.vars.filter(passes) })).filter((x) => x.vs.length);
  const by = {}; list.forEach((x) => (by[x.it.coll] ||= []).push(x)); const keys = D.COLLS.filter((c) => by[c]);
  host.querySelector("#list").innerHTML = keys.length ? keys.map((c) => { const xs = by[c]; const pcs = xs.reduce((a, x) => a + x.it.vars.reduce((s, v) => s + Math.max(0, v.val || 0), 0), 0);
    return `<section class="coll"><h2>${esc(c)} <small>${plural(xs.length, "item")} · ${pcs} on shelf</small></h2><div class="items">` + xs.map(({ it, vs }) => `<div class="item"><div class="iname"><button type="button" class="ilink" data-edititem="${esc(it.vars[0].id)}">${esc(it.name)}</button><small>${esc(it.type)}${it.vars.length > 1 ? " · " + (vs.length < it.vars.length ? vs.length + " of " : "") + it.vars.length + " variations" : ""}</small></div><div class="tiles">${vs.map(tile).join("")}<button type="button" class="tile add" data-addvar="${esc(it.key)}" aria-label="Add a color or size of ${esc(it.name)}"><span class="tl">+ Add a color<br>or size</span></button></div><div class="itot"><b class="mono">${it.vars.reduce((s, v) => s + Math.max(0, v.val || 0), 0)}</b><small>on shelf</small></div></div>`).join("") + `</div></section>`; }).join("") : `<p class="sub">Nothing matches. Clear the search or pick "All items".</p>`;
}
function renderList() {
  const vs = D.ITEMS.flatMap((it) => it.vars).filter((v) => v.tracked && passes(v)); const searching = !!((host.querySelector("#q")?.value || "").trim() || filter !== "all");
  const TYPES = [...TYPE_ORDER, ...[...new Set(vs.map((v) => v.type))].filter((t) => !TYPE_ORDER.includes(t)).sort()]; const gk = (v) => (LGROUP === "coll" ? v.coll : v.type); const secs = {}; vs.forEach((v) => (secs[gk(v)] ||= []).push(v));
  const why = (v) => { const t = []; if (v.used > 0) t.push(`${v.used} committed · ${Math.max(0, (v.val || 0) - v.used)} free`); if (v.need > v.used) t.push(`${v.need - v.used} short for orders`); return t.length ? `<span class="sub">${t.join(" · ")}</span>` : ""; };
  const step = (v) => `<span class="cstep"><button type="button" data-cstep="-1" data-id="${esc(v.id)}" aria-label="One less">−</button><input id="n-${esc(v.id)}" data-count="${esc(v.id)}" inputmode="numeric" value="${v.val ?? ""}" aria-label="On the shelf: ${esc(v.item + " " + label(v))}"><button type="button" data-cstep="1" data-id="${esc(v.id)}" aria-label="One more">+</button></span>`;
  const rowOf = (v, nested) => `<div class="crow${edits.has(v.id) ? " done" : ""}"><span class="clab">${nested ? `<b>${esc(label(v))}</b>` : `<b>${esc(v.item)}</b>${label(v) !== "One style" ? ` <span class="sub">${esc(label(v))}</span>` : ""}`} ${why(v)}</span><span class="was mono">was ${v.stock ?? "–"}</span>${step(v)}</div>`;
  const itemsOf = (list) => { const g = new Map(); list.forEach((v) => { const k = v.coll + "|" + v.item; if (!g.has(k)) g.set(k, []); g.get(k).push(v); }); return [...g.entries()].map(([k, vs2]) => { if (vs2.length === 1) return rowOf(vs2[0]) + addPill(vs2[0]); const tot = vs2.reduce((a, v) => a + Math.max(0, v.val || 0), 0), was = vs2.reduce((a, v) => a + Math.max(0, v.stock || 0), 0); return `<details class="csec" data-citem="${esc(k)}" ${searching || OPENI.has(k) ? "open" : ""} style="margin:4px 0"><summary><span>${esc(vs2[0].item)} <span class="sub">${vs2.length} variations</span></span><span class="cmeta mono">${was} → ${tot}</span></summary>${vs2.map((v) => rowOf(v, true)).join("")}${addPill(vs2[0])}</details>`; }).join(""); };
  const order = LGROUP === "coll" ? D.COLLS : TYPES;
  host.querySelector("#countView").innerHTML = `<div class="count"><div class="ctool"><div class="viewtabs" role="group" aria-label="Group by"><button type="button" data-lgroup="coll" aria-pressed="${LGROUP === "coll"}">Collection</button><button type="button" data-lgroup="type" aria-pressed="${LGROUP === "type"}">Item type</button></div><span class="sub">${edits.size ? `${edits.size} changed, not saved` : "Enter moves to the next box"}</span></div><div class="crow" style="border:0"><span></span><span class="was">Saved</span><span class="sub" style="text-align:center">On shelf now</span></div>` +
    (order.filter((c) => secs[c]).map((c) => { const list = secs[c]; const ch = list.filter((v) => edits.has(v.id)).length; const key = LGROUP + ":" + c; return `<details class="csec" data-csec="${esc(key)}" ${searching || OPENC.has(key) ? "open" : ""}><summary><span>${esc(c)}</span><span class="cmeta">${ch ? `${ch} changed` : ""}</span></summary>${itemsOf(list)}</details>`; }).join("") || `<p class="sub" style="padding:14px">Nothing matches.</p>`) + `</div>` +
    (edits.size ? `<div class="csave"><span>${plural(edits.size, "count")} changed</span><button type="button" class="btn ghost mini" id="cundo">Undo all</button><button type="button" class="btn" id="csave" ${saving ? "disabled" : ""}>${saving ? "Saving…" : "Save counts"}</button></div>` : "");
}
function renderPanel() {
  const v = openV && D.V.find((x) => x.id === openV); const panel = host.querySelector("#panel"), scrim = host.querySelector("#scrim");
  if (!v) { openV = null; panel.innerHTML = ""; panel.hidden = true; scrim.hidden = true; return; }
  const it = D.ITEMS.find((x) => x.vars.includes(v)); const s = status(v); const sh = s === "short" ? shortBy(v) : 0; const ord = ordersFor(v.r); const err = store.errs["inv:" + v.id];
  panel.hidden = false; scrim.hidden = false;
  panel.innerHTML = `<div class="ptop"><div><div class="sub">${esc(it.coll)} · ${esc(it.type)}</div><h3>${esc(it.name)}</h3></div><span><button type="button" class="btn ghost mini" id="pedit">Edit</button> <button type="button" class="x" id="close" aria-label="Close">✕</button></span></div>
    ${it.vars.length > 1 ? `<div class="pvars" role="group" aria-label="Variation">${it.vars.map((x) => `<button type="button" data-v="${esc(x.id)}" aria-current="${x.id === v.id}">${esc(label(x))} · ${x.tracked ? x.stock + x.bins : "–"}</button>`).join("")}</div>` : ""}
    <div class="sub" style="text-align:center;font-weight:700">${esc(label(v))}${v.r.sku ? ` · <span class="mono">${esc(v.r.sku)}</span>` : ""}</div>
    ${!v.tracked ? `<div class="sub" style="text-align:center">This item isn't tracked, so it has no shelf count.</div>` : `
    <div class="viewtabs" role="group" aria-label="What to record" style="align-self:center"><button type="button" data-pmode="count" aria-pressed="${panelMode === "count"}">Count the shelf</button><button type="button" data-pmode="adjust" aria-pressed="${panelMode === "adjust"}">Adjust</button></div>
    ${panelMode === "count" ? `<div class="big"><button type="button" data-pstep="-1" aria-label="One less">−</button><input id="pcount" inputmode="numeric" value="${v.val == null ? "" : v.val + v.bins}" aria-label="Count"><button type="button" data-pstep="1" aria-label="One more">+</button></div>
      <div class="sub" style="text-align:center">Saved count: <b class="mono">${v.stock + v.bins}</b>${edits.has(v.id) ? ` → <b class="mono">${v.val + v.bins}</b>` : ""}</div>
      <div class="psave"><button type="button" class="btn" id="psave" ${edits.has(v.id) && !saving ? "" : "disabled"}>${saving ? "Saving…" : edits.has(v.id) ? "Save count" : "No change"}</button>${edits.has(v.id) ? `<button type="button" class="btn ghost mini" id="pundo">Undo</button>` : ""}</div>`
    : `<form class="adj" id="adjForm"><div class="srow"><label>Change<select id="adjKind"><option value="print">+ Printed for stock</option><option value="return">+ Returned</option><option value="scrap">− Scrapped / broken</option><option value="adjust">+ Correction</option><option value="adjust-">− Correction</option></select></label><label>How many<input id="adjQty" type="number" min="1" max="99" value="1" inputmode="numeric"></label></div><div class="srow"><label style="flex:2">Reason <span style="text-transform:none;letter-spacing:0">(optional)</span><input id="adjReason" autocomplete="off"></label></div><div class="srow"><button type="submit" class="btn" id="adjSave" ${saving ? "disabled" : ""}>${saving ? "Saving…" : "Record"}</button><span class="sub">Shelf now <b class="mono">${v.stock}</b></span></div></form>`}
    ${err ? `<div class="err">${esc(err)}</div>` : ""}
    <div class="facts"><div class="fact"><span>Committed to orders</span><b class="mono">${v.used}</b></div><div class="fact"><span>Free on the shelf</span><b class="mono">${Math.max(0, (v.val || 0) - v.used)}</b></div>${v.bins ? `<div class="fact"><span>In order bins</span><b class="mono">${v.bins}</b></div>` : ""}${sh ? `<div class="fact short"><span>Short for orders</span><b class="mono">${sh}</b></div>` : ""}<div class="fact"><span>Open orders need</span><b class="mono">${v.need}</b></div></div>
    ${[["Committed to orders", ord.com, "Still counted on the shelf until packed."], ["In order bins", ord.bin, ""], ["Orders still needing one", ord.need, ""]].filter((g) => g[1].length).map((g) => `<div class="pcom"><b>${g[0]}</b><ul>${g[1].map((x) => `<li>${esc(String(x.customer).replace(/\s*\*+\s*$/, ""))}${x.qty > 1 ? " ×" + x.qty : ""} <span class="sub">ships ${esc(fmtDay(x.shipBy))}${x.extra ? " · " + x.extra : ""}</span></li>`).join("")}</ul>${g[2] ? `<div class="sub" style="margin-top:4px">${g[2]}</div>` : ""}</div>`).join("")}`}
    <div class="sub">${v.r.note ? esc(v.r.note) : ""}</div>`;
  setTimeout(() => { const f = panel.querySelector("#pcount,#adjQty"); if (f && document.activeElement !== f && !panel.contains(document.activeElement)) { f.focus(); if (f.select) f.select(); } }, 20);
}
export function render() {
  if (!host) return; D = build();
  host.querySelector("#mShelf").setAttribute("aria-pressed", String(mode === "shelf")); host.querySelector("#mList").setAttribute("aria-pressed", String(mode === "list"));
  host.querySelector("#shelf").hidden = mode !== "shelf"; host.querySelector("#countView").hidden = mode !== "list";
  const st = $("#invStatus"); if (st) st.textContent = store.err ? "⚠ " + store.err : store.loadedAt ? `${plural(store.inv.length, "item")} · counts from Supabase` : "";
  if (!store.loadedAt) { host.querySelector("#list").innerHTML = '<p class="sub">Loading your items…</p>'; return; }
  renderFilters(); if (mode === "shelf") { renderRail(); renderShelf(); } else renderList(); renderPanel();
}
let soon = null;
function softRender() { clearTimeout(soon); const a = document.activeElement; if (a && host.contains(a) && a.matches("[data-count], #pcount")) { soon = setTimeout(softRender, 600); return; } render(); }

async function saveCounts(ids) {
  const moves = ids.filter((id) => edits.has(id)).map((id) => ({ notion_id: id, kind: "count", qty: edits.get(id), expect: bases.has(id) ? bases.get(id) : (store.invById.get(id) || {}).in_stock || 0, reason: "Shelf count" }));
  if (!moves.length) return; saving = true; render();
  try {
    const res = await db.applyMoves(moves); const rows = Array.isArray(res) ? res : [];
    // the shelf changed while this count was open (an order went Done, a batch was finalized): that count is kept on screen, not saved over the newer number
    const moved = new Map(rows.filter((r) => r.status === "changed").map((r) => [r.notion_id, r.on_hand]));
    for (const m of moves) {
      if (moved.has(m.notion_id)) { bases.set(m.notion_id, moved.get(m.notion_id)); setErr("inv:" + m.notion_id, `Shelf is now ${moved.get(m.notion_id)}. Save again if ${m.qty} is right`); continue; }
      edits.delete(m.notion_id); bases.delete(m.notion_id); touched.delete(m.notion_id); setErr("inv:" + m.notion_id, "");
    }
    const ok = moves.length - moved.size;
    if (moved.size) toast(`⚠ ${plural(moved.size, "count")} not saved: the shelf changed while you were counting. Check and save again${ok ? ` (${ok} saved)` : ""}`, true);
    else toast(`Saved ${plural(moves.length, "count")}${rows.some((r) => r.status === "duplicate") ? " (some were already recorded)" : ""}`);
  }
  catch (e) { const t = db.errText(e); for (const m of moves) setErr("inv:" + m.notion_id, t); toast("⚠ Counts not saved: " + t, true); }
  saving = false; await reloadInventory(false); render();
}
async function saveAdjust(v, kind, qty, reason) {
  const n = Math.max(1, Math.min(99, Math.abs(Math.round(Number(qty) || 0)))); const neg = kind === "scrap" || kind === "adjust-"; kind = kind.replace(/-$/, ""); const signed = neg ? -n : n;
  saving = true; render();
  try { await db.applyMoves([{ notion_id: v.id, kind, qty: signed, reason: reason || null, ref: "inventory" }]); setErr("inv:" + v.id, ""); toast(`${v.item} ${label(v)}: ${signed > 0 ? "+" : ""}${signed} recorded`); }
  catch (e) { setErr("inv:" + v.id, db.errText(e)); }
  saving = false; await reloadInventory(false); render();
}

const addPill = (v) => { const it = D.ITEMS.find((x) => x.vars.includes(v)); return it ? `<div class="crow addrow"><button type="button" class="btn ghost mini" data-addvar="${esc(it.key)}">+ Add variation</button></div>` : ""; };

/* ---------- Add a color or size: a new variant of an item already on the shelf (hq.add_variant, then a starting count) ---------- */
async function options() { return loadCatalog(); }
function productOf(it, opts) { // the catalog product behind this item: the longest product id that prefixes a variation's sku
  let best = null; for (const v of it.vars) { const sku = v.r.sku || ""; for (const p of opts.products || []) if (sku === p.id || sku.startsWith(p.id + "-")) if (!best || p.id.length > best.id.length) best = p; }
  return best;
}
async function addVariation(it) {
  const m = modal(`<h3>Add a color or size</h3><p class="sub">Loading the catalog…</p>`, { label: "Add a color or size" });
  const card = m.el.querySelector(".obmodal-card");
  let opts; try { opts = await options(); } catch (e) { card.innerHTML = `<h3>Add a color or size</h3><p class="err">⚠ ${esc(db.errText(e))}</p><div class="row"><button type="button" class="btn ghost" data-close>Close</button></div>`; card.querySelector("[data-close]").onclick = m.close; return; }
  const prod = productOf(it, opts); const v0 = it.vars[0];
  const collName = v0.r.collection || (prod && prod.collections && prod.collections.length ? ((opts.collections || []).find((c) => c.id === prod.collections[0]) || {}).name : "") || "";
  const twoColors = prod ? prod.category === "Floor Insert" || (((prod.offered || {})["2"] || []).length > 0) || it.vars.some((v) => / \+ /.test(v.color)) : /floor|checker/i.test(it.name); // what the catalog says; the name is only read when the piece isn't in the catalog read
  const sizes = prod ? prod.sizes || [] : [...new Set(it.vars.map((v) => v.size).filter(Boolean))]; // sizes this piece already has
  const colors = (opts.colors || []).map((c) => c.name).sort((a, b) => a.localeCompare(b));
  const existing = new Set(it.vars.map((v) => (sizeLabel(v.size || "Standard") + "|" + (v.color || "")).toLowerCase()));
  const sel = (id, list, cur) => `<select id="${id}">${list.map((x) => `<option ${x === cur ? "selected" : ""}>${esc(x)}</option>`).join("")}<option value="__other">+ Add Color</option></select>`;
  card.innerHTML = `<h3>Add a color or size</h3><p class="sub"><b>${esc(prod ? prod.name : it.name)}</b>${collName ? " · " + esc(collName) : ""}</p>
    <p class="sub">On the shelf now: ${it.vars.map((v) => esc(label(v))).join(", ")}</p>
    <form class="addvar"><div class="srow"><label>Size<select id="avSize">${sizeOptions(sizes, v0.size || "Small")}</select><input id="avSizeOther" placeholder="Size name" hidden></label>
    <label>Color${twoColors ? " 1" : ""}${sel("avC1", ["(none)", ...colors], "(none)")}<input id="avC1Other" placeholder="Color name" hidden></label>
    ${twoColors ? `<label>Color 2${sel("avC2", ["(none)", ...colors], "(none)")}<input id="avC2Other" placeholder="Color name" hidden></label>` : ""}
    <label>Starting count<input id="avCount" type="number" min="0" max="999" value="0" inputmode="numeric"></label></div>
    <p class="err" id="avErr"></p><div class="row"><button type="submit" class="btn accent" id="avSave">Add</button><button type="button" class="btn ghost" data-close>Cancel</button></div></form>`;
  const q = (s) => card.querySelector(s); const err = (t) => { q("#avErr").textContent = t || ""; };
  card.querySelectorAll("select").forEach((s) => { s.onchange = () => { const o = q("#" + s.id + "Other"); if (o) { o.hidden = s.value !== "__other"; if (!o.hidden) o.focus(); } err(""); }; });
  q("[data-close]").onclick = m.close;
  const val = (id) => { const s = q("#" + id); if (!s) return ""; const v = s.value === "__other" ? q("#" + id + "Other").value.trim() : s.value; return v === "(none)" ? "" : v; };
  q("form").onsubmit = async (e) => {
    e.preventDefault(); err("");
    const size = val("avSize"), c1 = val("avC1"), c2 = twoColors ? val("avC2") : ""; const n = Math.max(0, Math.round(Number(q("#avCount").value) || 0));
    if (!size) return err("Pick or type a size."); if (c2 && !c1) return err("Pick Color 1 first.");
    const colorLabel = [c1, c2].filter(Boolean).join(" + ");
    if (existing.has((sizeLabel(size) + "|" + colorLabel).toLowerCase())) return err(`${label({ size, color: colorLabel })} is already on the shelf.`);
    const isNew = []; if (!sizes.includes(size)) isNew.push("size"); for (const c of [c1, c2]) if (c && !colors.includes(c)) isNew.push("color:" + c);
    const inventory_name = `${prod ? prod.name : v0.base} (${[size === "Standard" ? "" : size, colorLabel].filter(Boolean).join(", ")})`.replace(/ \(\)$/, "");
    const payload = { product: prod ? prod.name : it.name, collection: collName || null, size, color_1: c1 || null, color_2: c2 || null, inventory_name, new: isNew };
    const btn = q("#avSave"); btn.disabled = true; btn.textContent = "Adding…";
    let r; try { r = await db.addVariant(payload); } catch (x) { btn.disabled = false; btn.textContent = "Add"; return err(db.errText(x)); }
    if (n > 0) { try { await db.applyMoves([{ notion_id: r.notion_id, kind: "count", qty: n, reason: "Starting count", ref: "inventory" }]); } catch (x) { await reloadInventory(); render(); btn.disabled = false; btn.textContent = "Add"; return err(`Added ${inventory_name}, but the starting count was not saved: ${db.errText(x)}. Count it from its tile.`); } }
    m.close(); toast(`Added ${inventory_name}${n ? ` · ${n} on shelf` : ""}${r.created && r.created.length ? ` (new ${r.created.join(", ")})` : ""}`);
    await reloadInventory(); openV = r.notion_id; render();
  };
}

/* ---------- Add a brand-new item (piece) through add_variant, then its starting count ---------- */
async function newItem() {
  const m = modal(`<h3>Add item</h3><p class="sub">Loading the catalog…</p>`, { label: "Add item" }); const card = m.el.querySelector(".obmodal-card");
  let opts; try { opts = await options(); } catch (e) { card.innerHTML = `<h3>Add item</h3><p class="err">⚠ ${esc(db.errText(e))}</p>`; return; }
  const colls = (opts.collections || []).map((c) => c.name); const cats = opts.categories || ["Hide", "Ledge", "Climb", "Floor Insert", "Insert", "Part", "Add-on", "Supply"];
  const colors = (opts.colors || []).map((c) => c.name).sort((a, b) => a.localeCompare(b));
  const sel = (id, list, first, other = "Other…") => `<select id="${id}">${first ? `<option value="">${first}</option>` : ""}${list.map((x) => `<option>${esc(x)}</option>`).join("")}<option value="__other">${other}</option></select><input id="${id}Other" hidden>`;
  card.innerHTML = `<h3>Add item</h3><form class="addvar">
    <div class="srow"><label style="flex:2 1 220px">Name<input id="nName" placeholder="e.g. Mushroom Ledge" required></label><label>Collection${sel("nColl", colls, "(none)")}</label><label>Type<select id="nCat">${cats.filter((c) => !/^(Kit|Set|Enclosure)$/.test(c)).map((c) => `<option>${esc(c)}</option>`).join("")}</select></label></div>
    <div class="srow"><label>Size<select id="nSize">${sizeOptions([], "Small", true)}</select><input id="nSizeOther" placeholder="Size name" hidden></label><label>Color${sel("nC1", colors, "(none)", "+ Add Color")}</label><label id="nC2wrap" hidden>Color 2${sel("nC2", colors, "(none)", "+ Add Color")}</label><label>Starting count<input id="nCount" type="number" min="0" max="999" value="0" inputmode="numeric"></label></div>
    <p class="err" id="nErr"></p><div class="row"><button type="submit" class="btn accent" id="nSave">Add</button><button type="button" class="btn ghost" data-close>Cancel</button></div></form>`;
  const q = (s) => card.querySelector(s); const err = (t) => { q("#nErr").textContent = t || ""; };
  q("[data-close]").onclick = m.close; q("#nSize").value = "Small";
  card.querySelectorAll("select").forEach((s) => s.addEventListener("change", () => { const o = q("#" + s.id + "Other"); if (o) { o.hidden = s.value !== "__other"; if (!o.hidden) o.focus(); } q("#nC2wrap").hidden = q("#nCat").value !== "Floor Insert"; err(""); }));
  const val = (id) => { const s = q("#" + id); return s.value === "__other" ? q("#" + id + "Other").value.trim() : s.value; };
  setTimeout(() => q("#nName").focus(), 30);
  q("form").onsubmit = async (e) => {
    e.preventDefault(); err("");
    const name = q("#nName").value.trim(), coll = val("nColl"), cat = q("#nCat").value, size = val("nSize"), c1 = val("nC1"), c2 = cat === "Floor Insert" ? val("nC2") : ""; const n = Math.max(0, Math.round(Number(q("#nCount").value) || 0));
    if (!name) return err("Give it a name."); if (!size) return err("Pick or type a size."); if (c2 && !c1) return err("Pick Color 1 first.");
    const colorLabel = [c1, c2].filter(Boolean).join(" + ");
    const inventory_name = `${name} (${[size === "Standard" ? "" : size, colorLabel].filter(Boolean).join(", ")})`.replace(/ \(\)$/, "");
    if (store.inv.some((r) => r.item.toLowerCase() === inventory_name.toLowerCase())) return err(`${inventory_name} is already in Inventory.`);
    const isNew = ["product", "size"]; if (coll && !colls.includes(coll)) isNew.push("collection"); for (const c of [c1, c2]) if (c && !colors.includes(c)) isNew.push("color:" + c);
    const btn = q("#nSave"); btn.disabled = true; btn.textContent = "Adding…";
    let r; try { r = await db.addVariant({ product: name, collection: coll || null, category: cat, size, color_1: c1 || null, color_2: c2 || null, inventory_name, new: isNew }); }
    catch (x) { btn.disabled = false; btn.textContent = "Add"; return err(db.errText(x)); }
    invalidateCatalog(); // catalog changed
    if (n > 0) { try { await db.applyMoves([{ notion_id: r.notion_id, kind: "count", qty: n, reason: "Starting count", ref: "inventory" }]); } catch (x) { await reloadInventory(); render(); btn.disabled = false; btn.textContent = "Add"; return err(`Added ${inventory_name}, but the starting count was not saved: ${db.errText(x)}. Count it from its tile.`); } }
    m.close(); toast(`Added ${inventory_name}${n ? ` · ${n} on shelf` : ""}`); await reloadInventory(); openV = r.notion_id; render();
  };
}

/* ---------- Add to catalog from an order line: an existing piece in a new size/color, or a brand-new piece. onDone(notion_id, inventory_name) ---------- */
export async function addToCatalog(pre = {}, onDone = null) {
  const m = modal(`<h3>Add to catalog</h3><p class="sub">Loading the catalog…</p>`, { label: "Add to catalog" }); const card = m.el.querySelector(".obmodal-card");
  let opts; try { opts = await options(); } catch (e) { card.innerHTML = `<h3>Add to catalog</h3><p class="err">⚠ ${esc(db.errText(e))}</p><div class="row"><button type="button" class="btn ghost" data-close>Close</button></div>`; card.querySelector("[data-close]").onclick = m.close; return; }
  const prods = (opts.products || []).filter((p) => !/^(Kit|Set|Enclosure)$/.test(p.category || "") || /set/i.test(p.name)).sort((a, b) => a.name.localeCompare(b.name));
  const colls = (opts.collections || []); const collName = (id) => (colls.find((c) => c.id === id) || {}).name || "";
  const cats = (opts.categories || []).filter((c) => !/^(Kit|Set|Enclosure)$/.test(c));
  const colors = (opts.colors || []).map((c) => c.name).sort((a, b) => a.localeCompare(b));
  const pick = (list, cur) => list.map((x) => `<option ${x === cur ? "selected" : ""}>${esc(x)}</option>`).join("");
  const preProd = prods.find((p) => p.name === pre.product) || null;
  card.innerHTML = `<h3>Add to catalog</h3>${pre.text ? `<p class="sub">Order says: <b>${esc(pre.text)}</b></p>` : ""}<form class="addvar">
    <div class="srow"><label style="flex:2 1 220px">Piece<select id="acProd"><option value="">Pick a piece…</option>${prods.map((p) => `<option value="${esc(p.id)}" ${preProd && p.id === preProd.id ? "selected" : ""}>${esc(p.name)}${p.collections && p.collections.length ? ` · ${esc(collName(p.collections[0]))}` : ""}</option>`).join("")}<option value="__new">New piece…</option></select></label></div>
    <div class="srow" id="acNewRow" hidden><label style="flex:2 1 200px">Name<input id="acName" placeholder="e.g. Snowflake Spiral Climb"></label><label>Type<select id="acCat">${pick(cats, "Climb")}</select></label><label>Collection<select id="acColl"><option value="">(none)</option>${pick(colls.map((c) => c.name), "")}</select></label></div>
    <div class="srow"><label>Size<select id="acSize"></select><input id="acSizeOther" placeholder="Size name" hidden></label>
      <label>Color<select id="acC1"><option value="">(none)</option>${pick(colors, pre.color_1 || "")}<option value="__other">+ Add Color</option></select><input id="acC1Other" placeholder="Color name" hidden></label>
      <label id="acC2wrap">Color 2<select id="acC2"><option value="">(none)</option>${pick(colors, pre.color_2 || "")}<option value="__other">+ Add Color</option></select><input id="acC2Other" placeholder="Color name" hidden></label></div>
    <p class="err" id="acErr"></p><div class="row"><button type="submit" class="btn accent" id="acSave">Add</button><button type="button" class="btn ghost" data-close>Cancel</button></div></form>`;
  const q = (s) => card.querySelector(s); const err = (t) => { q("#acErr").textContent = t || ""; };
  const curProd = () => prods.find((p) => p.id === q("#acProd").value) || null;
  const fillSizes = () => { const p = curProd(); q("#acSize").innerHTML = sizeOptions(p ? p.sizes || [] : [], pre.size || "Small", !p); q("#acSizeOther").hidden = true; };
  const refresh = () => { const isNew = q("#acProd").value === "__new"; q("#acNewRow").hidden = !isNew; const p = curProd(); const two = isNew ? q("#acCat").value === "Floor Insert" : !!(p && (p.category === "Floor Insert" || (p.offered && p.offered["2"]))); q("#acC2wrap").hidden = !two; fillSizes(); err(""); };
  card.querySelectorAll("select").forEach((s) => s.addEventListener("change", () => { const o = q("#" + s.id + "Other"); if (o) { o.hidden = s.value !== "__other"; if (!o.hidden) o.focus(); } if (s.id === "acProd" || s.id === "acCat") refresh(); else err(""); }));
  refresh(); if (pre.size === "Custom") q("#acSize").value = "Custom";
  q("[data-close]").onclick = m.close; setTimeout(() => (preProd ? q("#acC1") : q("#acProd")).focus(), 30);
  const val = (id) => { const s = q("#" + id); const v = s.value === "__other" ? q("#" + id + "Other").value.trim() : s.value; return v === "(none)" ? "" : v; };
  q("form").onsubmit = async (e) => {
    e.preventDefault(); err("");
    const isNew = q("#acProd").value === "__new"; const p = curProd();
    const name = isNew ? q("#acName").value.trim() : (p ? p.name : ""); if (!name) return err(isNew ? "Give the new piece a name." : "Pick a piece.");
    const size = val("acSize"), c1 = val("acC1"), c2 = q("#acC2wrap").hidden ? "" : val("acC2"); if (!size) return err("Pick or type a size."); if (c2 && !c1) return err("Pick Color 1 first.");
    const colorLabel = [c1, c2].filter(Boolean).join(" + ");
    const coll = isNew ? q("#acColl").value : (p && p.collections && p.collections.length ? collName(p.collections[0]) : "");
    const inventory_name = `${name} (${[size === "Standard" ? "" : size, colorLabel].filter(Boolean).join(", ")})`.replace(/ \(\)$/, "");
    const dup = store.inv.find((r) => r.item.toLowerCase() === inventory_name.toLowerCase()); if (dup) { m.close(); if (onDone) onDone(dup.id, dup.item); return; }
    const isNewFlags = isNew ? ["product", "size"] : []; if (!isNew && p && !(p.sizes || []).includes(size)) isNewFlags.push("size"); for (const c of [c1, c2]) if (c && !colors.includes(c)) isNewFlags.push("color:" + c);
    const btn = q("#acSave"); btn.disabled = true; btn.textContent = "Adding…";
    let r; try { r = await db.addVariant({ product: name, collection: coll || null, category: isNew ? q("#acCat").value : undefined, size, color_1: c1 || null, color_2: c2 || null, inventory_name, new: isNewFlags }); }
    catch (x) { btn.disabled = false; btn.textContent = "Add"; return err(db.errText(x)); }
    invalidateCatalog(); m.close(); toast(`Added ${inventory_name}${r.created && r.created.length ? ` (new ${r.created.join(", ")})` : ""}`);
    await reloadInventory(); if (onDone) onDone(r.notion_id, inventory_name); else { openV = r.notion_id; render(); }
  };
}

/* ---------- Edit an item: the whole piece in the item editor (items.js). The small note dialog below is only the fallback for an item the catalog read doesn't list. ---------- */
async function editPiece(v, focus) {
  let pid = null; try { await loadCatalog(); pid = (cat.varByNotion.get(v.id) || {}).product_id || null; if (!pid) { await loadCatalog(true); pid = (cat.varByNotion.get(v.id) || {}).product_id || null; } } catch (e) { toast("⚠ " + db.errText(e), true); return; }
  if (!pid) return editItem(v);
  (await import("../items.js")).open({ product: pid, focus: focus ? v.id : null });
}
function editItem(v) {
  const m = modal(`<h3>${esc(v.r.item)}</h3><form class="addvar">
    <div class="srow"><label style="flex:1 1 100%">Note<input id="eNote" value="${esc(v.r.note || "")}" placeholder="Optional"></label></div>
    <p class="err" id="eErr"></p><div class="row"><button type="submit" class="btn accent" id="eSave">Save</button><button type="button" class="btn ghost" data-close>Cancel</button><span style="flex:1"></span><button type="button" class="btn ghost" id="eDel">Remove item</button></div></form>`, { label: "Edit item" });
  const q = (s) => m.el.querySelector(s); const err = (t) => { q("#eErr").textContent = t || ""; };
  q("[data-close]").onclick = m.close;
  q("form").onsubmit = async (e) => { e.preventDefault(); err(""); q("#eSave").disabled = true;
    try { await db.updateVariant({ id: v.id, note: q("#eNote").value, updated_at: v.r.updated_at }); m.close(); toast("Saved " + v.r.item); await reloadInventory(); render(); }
    catch (x) { err(db.errText(x)); q("#eSave").disabled = false; } };
  q("#eDel").onclick = async () => { if (q("#eDel").dataset.sure !== "1") { q("#eDel").dataset.sure = "1"; q("#eDel").textContent = "Tap again to remove"; return; } err("");
    try { await db.archiveVariant(v.id); m.close(); toast("Removed " + v.r.item); openV = null; await reloadInventory(); render(); }
    catch (x) { err(db.errText(x)); q("#eDel").dataset.sure = ""; q("#eDel").textContent = "Remove item"; } };
}

export function open(id, pmode = "adjust") { mode = "shelf"; openV = id; panelMode = pmode; render(); const el = host && host.querySelector(`.tile[data-v="${CSS.escape(id)}"]`); if (el) el.scrollIntoView({ block: "center" }); }

export function init() {
  host = document.getElementById("invHost"); if (!host) return;
  host.innerHTML = `<div class="viewbar"><div class="viewtabs" role="group" aria-label="View"><button type="button" id="mShelf" data-mode="shelf" aria-pressed="true"><span aria-hidden="true">▦</span><span>Shelf view</span></button><button type="button" id="mList" data-mode="list" aria-pressed="false"><span aria-hidden="true">☰</span><span>List view</span></button></div><span style="flex:1"></span><span class="invact"><button type="button" class="btn ghost" id="backupBtn">Backup</button><button type="button" class="btn ghost" id="collBtn">Collections</button><button type="button" class="btn ghost" id="itemsBtn">Items</button><button type="button" class="btn" id="newItem">+ Add item</button></span></div>
    <div class="filters" id="filters" role="group" aria-label="Show"></div>
    <div class="search"><input type="search" id="q" placeholder="Search item, color or size" aria-label="Search inventory"></div>
    <div class="body" id="shelf"><nav class="rail" id="rail" aria-label="Collections"></nav><div class="list" id="list"></div></div>
    <div id="countView" hidden></div>
    <div class="scrim" id="scrim" hidden></div><aside class="panel" id="panel" hidden aria-label="Item details"></aside>`;
  host.addEventListener("click", (e) => { const t = e.target; let b;
    if ((b = t.closest("[data-mode]"))) { mode = b.dataset.mode; if (mode === "list" && filter === "have") filter = "all"; try { localStorage.setItem("spood.inv.mode", mode); } catch (x) {} openV = null; render(); return; }
    if ((b = t.closest("[data-filter]"))) { filter = b.dataset.filter; render(); return; }
    if ((b = t.closest("[data-coll]"))) { coll = b.dataset.coll; render(); return; }
    if ((b = t.closest("[data-lgroup]"))) { LGROUP = b.dataset.lgroup; try { localStorage.setItem("spood.inv.group", LGROUP); } catch (x) {} render(); return; }
    if ((b = t.closest("[data-pmode]"))) { panelMode = b.dataset.pmode; render(); return; }
    if ((b = t.closest("[data-addvar]"))) { const it = D.ITEMS.find((x) => x.key === b.dataset.addvar); if (it) addVariation(it); return; }
    if ((b = t.closest("[data-v]"))) { openV = b.dataset.v; render(); return; }
    if ((b = t.closest("[data-pstep]"))) { const v = D.V.find((x) => x.id === openV); if (!v) return; setTotal(v, Math.max(0, (v.val || 0) + v.bins + Number(b.dataset.pstep))); render(); return; }
    if ((b = t.closest("[data-cstep]"))) { const v = D.V.find((x) => x.id === b.dataset.id); const inp = host.querySelector("#n-" + CSS.escape(v.id)); const cur = inp && inp.value !== "" ? Number(inp.value) : v.stock || 0; setCount(v, Math.max(0, cur + Number(b.dataset.cstep))); const y = window.scrollY; render(); window.scrollTo(0, y); return; }
    if (t.closest("#newItem")) { newItem(); return; }
    if (t.closest("#backupBtn")) { downloadBackup(t.closest("#backupBtn")); return; }
    if (t.closest("#collBtn")) { import("../collections.js").then((m) => m.open()); return; }
    if (t.closest("#itemsBtn")) { import("../items.js").then((m) => m.open()); return; }
    if ((b = t.closest("[data-edititem]"))) { const v = D.V.find((x) => x.id === b.dataset.edititem); if (v) editPiece(v, false); return; }
    if (t.closest("#pedit")) { const v = D.V.find((x) => x.id === openV); if (v) editPiece(v, true); return; }
    if (t.closest("#close") || t.id === "scrim") { openV = null; render(); return; }
    if (t.closest("#psave")) { saveCounts([openV]); return; }
    if (t.closest("#pundo")) { edits.delete(openV); bases.delete(openV); touched.delete(openV); setErr("inv:" + openV, ""); render(); return; }
    if (t.closest("#csave")) { saveCounts([...edits.keys()]); return; }
    if (t.closest("#cundo")) { for (const id of edits.keys()) setErr("inv:" + id, ""); edits.clear(); bases.clear(); touched.clear(); render(); return; }
  });
  host.addEventListener("submit", (e) => { const f = e.target.closest("#adjForm"); if (!f) return; e.preventDefault(); const v = D.V.find((x) => x.id === openV); if (!v) return; saveAdjust(v, f.querySelector("#adjKind").value, f.querySelector("#adjQty").value, f.querySelector("#adjReason").value.trim()); });
  // the count is taken as it is typed, so Save is live before the box loses focus; the redraw waits for a press in progress (see afterPress)
  host.addEventListener("input", (e) => { if (e.target.id !== "pcount" || saving) return; const v = D.V.find((x) => x.id === openV); if (!v) return; if (e.target.value === "") { edits.delete(v.id); bases.delete(v.id); } else setTotal(v, e.target.value); const b = host.querySelector("#psave"); if (b) { b.disabled = !edits.has(v.id); b.textContent = edits.has(v.id) ? "Save count" : "No change"; } });
  host.addEventListener("change", (e) => { if (e.target.id === "pcount") { const v = D.V.find((x) => x.id === openV); if (v) { setTotal(v, e.target.value); afterPress(render); } } });
  host.addEventListener("keydown", (e) => { const inp = e.target.closest && e.target.closest("[data-count]"); if (inp && e.key === "Enter") { e.preventDefault(); const v = D.V.find((x) => x.id === inp.dataset.count); setCount(v, inp.value); const all = [...host.querySelectorAll("[data-count]")]; const nx = all[all.indexOf(inp) + 1]; if (nx) { const sec = nx.closest("[data-csec]"); if (sec) OPENC.add(sec.dataset.csec); const it = nx.closest("[data-citem]"); if (it) OPENI.add(it.dataset.citem); } render(); if (nx) { const el = host.querySelector("#" + CSS.escape(nx.id)); if (el) { el.focus(); el.select(); el.scrollIntoView({ block: "center" }); } } } if (e.key === "Enter" && e.target.id === "pcount") { e.preventDefault(); const v = D.V.find((x) => x.id === openV); if (v) { setTotal(v, e.target.value); render(); } } });
  host.addEventListener("focusout", (e) => { const inp = e.target.closest && e.target.closest("[data-count]"); if (inp && inp.value !== "") { const v = D.V.find((x) => x.id === inp.dataset.count); if (v && String(v.val) !== inp.value) { setCount(v, inp.value); afterPress(() => setTimeout(softRender, 0)); } } });
  host.addEventListener("toggle", (e) => { const d = e.target; if (!d.dataset) return; if (d.dataset.csec) d.open ? OPENC.add(d.dataset.csec) : OPENC.delete(d.dataset.csec); if (d.dataset.citem) d.open ? OPENI.add(d.dataset.citem) : OPENI.delete(d.dataset.citem); }, true);
  host.querySelector("#q").addEventListener("input", render);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && openV) { openV = null; render(); } });
  onChange(softRender); render();
}

/* ---------- Backup: the whole database as one dated JSON file on this device ---------- */
let backingUp = false;
async function downloadBackup(btn) {
  if (backingUp) return;
  backingUp = true; btn.disabled = true; btn.textContent = "Backing up…";
  try {
    const data = await db.backupData();
    if (!data || !data.tables) throw new Error("The backup came back empty");
    const d = new Date(), p = (n) => String(n).padStart(2, "0");
    const name = `spood-backup-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}.json`;
    const url = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    const c = data.counts || {};
    toast(`Backup saved · ${plural(c.orders || 0, "order")}, ${plural(c.variants || 0, "item")}`);
  } catch (e) { toast("⚠ Backup failed: " + db.errText(e), true); }
  finally { backingUp = false; btn.disabled = false; btn.textContent = "Backup"; }
}
