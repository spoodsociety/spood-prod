#!/usr/bin/env python3
"""Dec 9, 2026: the count box in an Inventory tile's panel opens on the item's current number.

The tile shows shelf + pieces in order bins (Dec 4). The panel's count box and its variation chips
showed the shelf alone, so a tile reading 3 opened on 0. The box, "Saved count" and the chips now show
the tile's number; + and - step from it. What is saved is still the shelf count (entered number minus
the pieces in bins). A count below the pieces in bins is refused with a message: those leave by packing.
Run from the repo root. Changes inventory.js and next/inventory.js. test/ is paused.
"""
import sys
EDITS = [
 # helper: the panel's number is shelf + bins; the stored edit stays the shelf count
 ('function renderFilters() {',
  '// The panel counts what the tile shows: shelf + pieces in order bins. An edit is still kept, and saved, as the shelf count.\n'
  'function setTotal(v, raw) { if (raw === "" || raw == null) return; const n = Math.max(0, Math.round(Number(raw) || 0)); if (n < v.bins) setErr("inv:" + v.id, `${v.bins} in order bins until packed`); else if (/in order bins until packed$/.test(store.errs["inv:" + v.id] || "")) setErr("inv:" + v.id, ""); setCount(v, Math.max(0, n - v.bins)); }\n'
  'function renderFilters() {'),
 ('aria-current="${x.id === v.id}">${esc(label(x))} · ${x.tracked ? x.stock : "–"}</button>',
  'aria-current="${x.id === v.id}">${esc(label(x))} · ${x.tracked ? x.stock + x.bins : "–"}</button>'),
 ('<input id="pcount" inputmode="numeric" value="${v.val ?? ""}" aria-label="On the shelf">',
  '<input id="pcount" inputmode="numeric" value="${v.val == null ? "" : v.val + v.bins}" aria-label="Count">'),
 ('Saved count: <b class="mono">${v.stock}</b>${edits.has(v.id) ? ` → <b class="mono">${v.val}</b>` : ""}</div>',
  'Saved count: <b class="mono">${v.stock + v.bins}</b>${edits.has(v.id) ? ` → <b class="mono">${v.val + v.bins}</b>` : ""}</div>'),
 ('if (!v) return; setCount(v, Math.max(0, (v.val || 0) + Number(b.dataset.pstep))); render(); return; }',
  'if (!v) return; setTotal(v, Math.max(0, (v.val || 0) + v.bins + Number(b.dataset.pstep))); render(); return; }'),
 ('else setCount(v, e.target.value); const b = host.querySelector("#psave");',
  'else setTotal(v, e.target.value); const b = host.querySelector("#psave");'),
 ('if (e.target.id === "pcount") { const v = D.V.find((x) => x.id === openV); if (v) { setCount(v, e.target.value); afterPress(render); } } });',
  'if (e.target.id === "pcount") { const v = D.V.find((x) => x.id === openV); if (v) { setTotal(v, e.target.value); afterPress(render); } } });'),
 ('const v = D.V.find((x) => x.id === openV); if (v) { setCount(v, e.target.value); render(); } } });',
  'const v = D.V.find((x) => x.id === openV); if (v) { setTotal(v, e.target.value); render(); } } });'),
]
for f in ("inventory.js", "next/inventory.js"):
    s = open(f, encoding="utf-8").read()
    for old, new in EDITS:
        if s.count(old) != 1: sys.exit(f"{f}: expected exactly one of: {old[:70]}")
        s = s.replace(old, new)
    open(f, "w", encoding="utf-8").write(s)
    print("changed", f)
