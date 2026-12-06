# Dec 5, 2026 (late). Frankie: "it should follow the enclosure. if the enclosure is magnetic then these parts need to be sized for magnetic"
# The order form sizes a saved line for the order's enclosure too, not only a new one. Left alone and flagged as before:
# a line whose size a person picked in this form, a packed line, a Done line.
# Usage: python3 this.py <folder>   (the root or test/)
import os, sys
d = sys.argv[1].rstrip("/")
p = f"{d}/orders.js"; s = open(p).read()
if "sized for the" in s: print(p, "already carries the change"); sys.exit()
pairs = [(
'''// A new line takes the size that fits the order's enclosure. A saved line, or one a person set, keeps its own: a difference is flagged (fitSays), never changed quietly.
function fillFit(f) { for (const l of f.lines) { if (l.uid || l.fitSet) continue; const w = fitWant(f, l); if (w) l.size_code = w; } }''',
'''// A piece takes the size that fits the order's enclosure, on a new line and on a saved one (Frankie, Dec 5). Left alone, and flagged (fitSays):
// a size a person picked in this form, a packed line, a Done line. A saved line that changes is said once, so it is never changed quietly.
function fillFit(f) { let n = 0, door = ""; for (const l of f.lines) { if (l.fitSet || l.packed || l.print_state === "printed") continue; const w = fitWant(f, l); if (!w) continue; l.size_code = w; if (l.uid) { n++; door = doorName(fitOf(w).door); } } if (n) toast(`${plural(n, "piece")} sized for the ${door} enclosure`); }'''),
(
# a form save that changes lines can change the print plan on the server (a changed item lets go of its pieces): read the plan after it
'''    closeForm(); await reloadOrder(f.id); if (cat.stale) await loadCatalog(); load();''',
'''    closeForm(); await reloadOrder(f.id); if (cat.stale) await loadCatalog(); if (linesChanged) load().then(planSync, planSync); else load();'''),
]
for a, b in pairs:
    assert s.count(a) == 1, (p, s.count(a), a[:80]); s = s.replace(a, b)
open(p, "w").write(s); print(p, "changed")
