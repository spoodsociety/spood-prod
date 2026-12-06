# Dec 6, 2026 (Frankie: "everything should go by default now to ready by date"; fixes from claude/next-qa-dec6.md).
# Exact-text edits; every edit must be found the stated number of times or the script stops without writing.
# Run from the repo root: python3 migrations/20261206_ready_by_everywhere_app.py
import re, sys
def edit(path, pairs, regex=()):
    s = open(path, encoding="utf-8").read()
    for old, new, n in pairs:
        if s.count(old) != n: sys.exit(f"{path}: expected {n} of {old[:70]!r}, found {s.count(old)}")
        s = s.replace(old, new)
    for pat, new, n in regex:
        s, k = re.subn(pat, new, s)
        if k != n: sys.exit(f"{path}: expected {n} of /{pat}/, found {k}")
    open(path, "w", encoding="utf-8").write(s)

# ---- Print Plan (live and preview): every day, filter, look-ahead and label goes by the ready-by day
PLAN = [
    ("isCustom, shipBy, isExpress, rank,", "isCustom, shipBy, readyBy, isExpress, rank,", 1),
    ("shipBy: shipBy(o), express: isExpress(o)", "readyBy: readyBy(o), express: isExpress(o)", 1),
    ("orders.sort((a, b) => rank(a.o, b.o));", "orders.sort((a, b) => a.readyBy.localeCompare(b.readyBy) || rank(a.o, b.o));", 1),
    ('function shipLabel(day) { if (!day || day === NO_DATE) return { text: "no ship date", tone: "" };', 'function dueLabel(day) { if (!day || day === NO_DATE) return { text: "no ship date", tone: "" };', 1),
    ('return { text: "ships today", tone: "due" }; if (n === 1) return { text: "ships tomorrow", tone: "" }; return { text: "ships " + new Date', 'return { text: "due today", tone: "due" }; if (n === 1) return { text: "due tomorrow", tone: "" }; return { text: "due " + new Date', 1),
    ("shipLabel(shipBy(o))", "dueLabel(readyBy(o))", 1),
    ("<label>Ships by <select", "<label>Ready by <select", 4),
]
for f, nlab, nrep in (("printplan.js", 9, 5), ("next/printplan.js", 8, 4)):
    edit(f, PLAN)
    s = open(f, encoding="utf-8").read()
    s, a = re.subn(r"\.shipBy\b", ".readyBy", s); s, b = re.subn(r"\bshipLabel\(", "dueLabel(", s); s, c = s.replace("/^ships /", "/^due /"), s.count("/^ships /")
    if not a or b != nlab or c != nrep: sys.exit(f"{f}: .shipBy {a}, shipLabel {b} (want {nlab}), ships-regex {c} (want {nrep})")
    if "shipLabel" in s or ".shipBy" in s: sys.exit(f"{f}: leftovers")
    open(f, "w", encoding="utf-8").write(s)

# ---- orders.js: the top scroll bar is shared with the Print Plan's board
edit("orders.js", [("\nfunction binScrollbar(bar, board) {", "\nexport function binScrollbar(bar, board) {", 1)])

# ---- preview Print Plan: top scroll bar on the board; the queues count leaves finished batches out
edit("next/printplan.js", [
    ("cleanText, setErr, fmtSize, cardHtml, modal, openOrderForm, rowParts, pressing, afterPress, cat, platColor }", "cleanText, setErr, fmtSize, cardHtml, modal, openOrderForm, rowParts, pressing, afterPress, cat, platColor, binScrollbar }", 1),
    ('  return `<div class="nboard">${cols.map(', '  return `<div class="nscroll"><div></div></div><div class="nboard">${cols.map(', 1),
    ('if (setHTML(q("#orders"), viewNeeds(covered)) && left) { const nb = q("#orders .nboard"); if (nb) nb.scrollLeft = left; } }', 'if (setHTML(q("#orders"), viewNeeds(covered))) { const nb = q("#orders .nboard"), bar = q("#orders .nscroll"); if (nb && bar) binScrollbar(bar, nb); if (nb && left) nb.scrollLeft = left; } }', 1),
    ('q("#cQueued").textContent = sum(allBatches(), ({ batch }) => batch.items.length);', 'q("#cQueued").textContent = sum(allBatches().filter(({ batch }) => batch.state !== B.DONE), ({ batch }) => batch.items.length);', 1),
    ('"No ship date" : new Date(k + "T12:00:00")', '"No date" : new Date(k + "T12:00:00")', 1),
])

# ---- Today (preview)
edit("next/today.js", [
    ("import { esc, plural, isoDay, addDays, NO_DATE, store, onChange, eff, lineKind, shipBy, isExpress, obPick, NSTAT, platColor, invRowOf }", "import { esc, plural, isoDay, addDays, NO_DATE, store, onChange, eff, lineKind, readyBy, isExpress, obPick, NSTAT, platColor, invRowOf, pressing, afterPress, toast }", 1),
    ('kpi("Ship today", due.length,', 'kpi("Due today", due.length,', 1),
    ('"No open orders with a ship date")', '"No open orders with a date")', 1),
    ('<h2>${due.length ? "Shipping today" : nextDay ? "Shipping next: " + esc(longDay(nextDay)) : "Shipping"}</h2>', '<h2>${due.length ? "Due today" : nextDay ? "Due next: " + esc(longDay(nextDay)) : "Due"}</h2>', 1),
    ("<h2>Orders to ship</h2>", "<h2>Orders due</h2>", 1),
    ("dated.map(shipBy)", "dated.map(readyBy)", 1),
    # a redraw never lands under a finger
    ("function render() {\n  if (!host || !visible()) return;", "let waiting = false;\nfunction render() {\n  if (!host || !visible()) return;\n  if (pressing()) { if (!waiting) { waiting = true; afterPress(() => { waiting = false; render(); }); } return; }", 1),
    # the plan is read again whenever Today is opened, and on every refresh
    ("const refresh = () => { if (!visible()) return; render(); if (Date.now() - planAt > 8000) readPlan(); };", "const refresh = () => { if (!visible()) return; render(); if (Date.now() - planAt > 1500) readPlan(); };", 1),
    ('if (tab) tab.addEventListener("click", () => setTimeout(refresh, 0));', 'if (tab) tab.addEventListener("click", () => setTimeout(() => { planAt = 0; refresh(); }, 0));', 1),
    # an order button reaches the order even when Bin View is filtered to another day or a search
    ("""  if (tab === "bins" && arg) setTimeout(() => { const c = document.querySelector(`.ncard[data-ob="${CSS.escape(arg)}"]`); if (!c) return; c.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" }); c.classList.add("flash"); setTimeout(() => c.classList.remove("flash"), 1600); }, 80);""",
     """  if (tab === "bins" && arg) {
    const find = () => document.querySelector(`.ncard[data-ob="${CSS.escape(arg)}"]`);
    const show = (c) => { c.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" }); c.classList.add("flash"); setTimeout(() => c.classList.remove("flash"), 1600); };
    setTimeout(() => {
      let c = find(); if (c) return show(c);
      const all = document.querySelector('#binDays [data-day="all"]'); if (all && all.getAttribute("aria-pressed") !== "true") all.click();
      const s = document.getElementById("binSearch"); if (s && s.value) { s.value = ""; s.dispatchEvent(new Event("input", { bubbles: true })); }
      setTimeout(() => { c = find(); if (c) show(c); else toast("That order is not on the board", true); }, 200);
    }, 80);
  }""", 1),
], regex=[(r"\bshipBy\(", "readyBy(", 10)])

# ---- Inventory (preview): the count list opens on every item; an item says how many of its variations are shown
edit("next/inventory.js", [
    ("""LGROUP = localStorage.getItem("spood.inv.group") === "type" ? "type" : "coll"; } catch (e) {}""", """LGROUP = localStorage.getItem("spood.inv.group") === "type" ? "type" : "coll"; } catch (e) {}
if (mode === "list") filter = "all"; // a count has to offer the items the app holds at 0 too""", 1),
    ("""if ((b = t.closest("[data-mode]"))) { mode = b.dataset.mode; try""", """if ((b = t.closest("[data-mode]"))) { mode = b.dataset.mode; if (mode === "list" && filter === "have") filter = "all"; try""", 1),
    ("""${it.vars.length > 1 ? " · " + it.vars.length + " variations" : ""}</small></div><div class="tiles">""", """${it.vars.length > 1 ? " · " + (vs.length < it.vars.length ? vs.length + " of " : "") + it.vars.length + " variations" : ""}</small></div><div class="tiles">""", 1),
])

# ---- preview page styles
edit("next/index.html", [
    ("header.top #updated,header.top #whoami{display:none}", "header.top #updated{display:none}", 1),
    ("#pqHost .lanehist{align-self:flex-start}", """#pqHost .lanehist{align-self:flex-start}
#pqHost .orders>.nscroll{grid-column:1/-1;min-width:0}
.tprow .np{flex:none}
@media (pointer:coarse),(max-width:620px){#pqHost .pqline>select,#pqHost .pqcard .allto select{min-height:40px}}
@media (max-width:620px){.toast{bottom:auto;top:calc(10px + env(safe-area-inset-top,0px))}}""", 1),
])
print("done")
