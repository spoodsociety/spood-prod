# Builds next/printplan.js (the preview's copy: Needs printing as a Bin View board, Hide completed) from the root printplan.js,
# so the preview differs from live only by its own features. Run it after every change to the root file:
#   python3 migrations/20261212_print_plan_dock_next.py printplan.js next/printplan.js next/printplan.js
# The board is taken from the existing next/printplan.js (second argument). The first run, Dec 12, also swapped its printer dropdowns for add buttons.
import sys, re
root = open(sys.argv[1], encoding="utf-8").read(); old = open(sys.argv[2], encoding="utf-8").read().split("\n")
def one(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a)); return s.replace(a, b)
def opt(s, a, b): return s.replace(a, b) if a in s else s
s = root
s = one(s, 'import * as db from "./supabase.js";', 'import * as db from "../supabase.js";')
s = one(s, 'pressing, afterPress, cat } from "./orders.js";', 'pressing, afterPress, cat, platColor, binScrollbar } from "../orders.js";')
s = one(s, 'hideShelf: false, gapAll: false,', 'hideShelf: false, hideDone: false, gapAll: false,')
# the board, from the preview's own copy, with the add buttons in place of the printer dropdowns
a = next(i for i, x in enumerate(old) if x.startswith("// Needs printing, laid out like Bin View")); b = next(i for i in range(a, len(old)) if old[i] == "}")
board = "\n".join(old[a:b + 1])
board = opt(board, ' const picked = ui.picks[p.id]; const gap = gaps.get(groupKey(p));', '')
board = opt(board, 'if (st === "print") { const stock = stockFor(p); const up = upcoming[groupKey(p)]; const sold = sold7For(p);', 'if (st === "print") {')
i0 = board.find("      const notes = [")
if i0 >= 0: i1 = board.index("\n", i0); board = board[:i0] + board[i1 + 1:]
board = opt(board, '<select data-act="pick" data-piece="${p.id}" ${pickAttrs(picked)} aria-label="Printer for ${esc(p.name)}">${printerOptions(picked)}</select>', '${addBtn([p], { label: p.name })}')
board = opt(board, '<span class="bvsub pqnotes">${notes}</span>', '<span class="bvsub pqnotes">${pieceNotes(p, gaps.get(groupKey(p)), upcoming[groupKey(p)])}</span>')
board = opt(board, 'if (st === "shelf") { const picked = ui.picks[p.id]; return', 'if (st === "shelf") { return')
board = opt(board, '<select data-act="pick" data-piece="${p.id}" ${pickAttrs(picked)} aria-label="Print ${esc(p.name)} anyway">${printerOptions(picked, { blank: "Pull from shelf" })}</select>', '${addBtn([p], { shelf: true, label: p.name })}')
board = opt(board, '<span class="shelfnote">On the shelf</span><span class="dup">In stock: ${esc(stockText(stockFor(p)))}</span>', '<span class="shelfnote">On the shelf</span>')
board = opt(board, '<label class="allto">All to <select data-act="pickOrder" data-order="${o.id}">${printerOptions(null, { blank: "choose…" })}</select></label>', '<span class="allto">${addBtn(toPrint, { all: true, label: "all of " + o.customer + "\'s pieces" })}</span>')
assert "ui.picks" not in board and "pickAttrs" not in board
L = s.split("\n"); a = next(i for i, x in enumerate(L) if x.startswith("function viewNeeds(covered) {")); b = next(i for i in range(a, len(L)) if L[i] == "}")
L[a:b + 1] = board.split("\n"); s = "\n".join(L)
s = one(s, '${hideShelf}${search("Search item, color, size, customer…")}</div><div id="gapNeeds">', '${hideShelf}<label><input type="checkbox" data-act="hideDone"> Hide completed</label>${search("Search item, color, size, customer…")}</div><div id="gapNeeds">')
s = one(s, 'host.querySelectorAll("[data-act=hideShelf]").forEach((c) => (c.checked = !!ui.hideShelf));', 'host.querySelectorAll("[data-act=hideShelf]").forEach((c) => (c.checked = !!ui.hideShelf)); host.querySelectorAll("[data-act=hideDone]").forEach((c) => (c.checked = !!ui.hideDone));')
s = one(s, 'setHTML(q("#orders"), viewNeeds(listed)); }', 'const bd = q("#orders .nboard"); const left = bd ? bd.scrollLeft : 0; if (setHTML(q("#orders"), viewNeeds(listed))) { const nb = q("#orders .nboard"), bar = q("#orders .nscroll"); if (nb && bar) binScrollbar(bar, nb); if (nb && left) nb.scrollLeft = left; } }')
s = one(s, 'hideShelf: (d, el) => uiSet(() => { ui.hideShelf = el.checked; }),', 'hideShelf: (d, el) => uiSet(() => { ui.hideShelf = el.checked; }), hideDone: (d, el) => uiSet(() => { ui.hideDone = el.checked; }),')
open(sys.argv[3], "w", encoding="utf-8").write(s); print("built", sys.argv[3], len(s.split("\n")), "lines")
