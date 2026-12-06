# Dec 5, 2026. Shows a size made for a door of the enclosure by the door, then the size ("Magnetic, Small"), and the same
# item's plain size as the latch one ("Latch, Small"), on Inventory and the Print Plan. Bin View shows the database's name.
# Usage: python3 this.py <folder>   (the root, test/ or next/; a file the folder does not hold is skipped)
# Every place is found by an exact piece of text; it stops if one is missing or appears more often than expected.
import os, sys
d = sys.argv[1].rstrip("/")
def edit(name, mark, pairs):
    p = f"{d}/{name}"
    if not os.path.exists(p): print(p, "not here"); return
    s = open(p).read()
    if mark in s: print(p, "already carries the change"); return
    for a, b, *n in pairs:
        n = n[0] if n else 1
        assert s.count(a) == n, (p, s.count(a), a[:90])
        s = s.replace(a, b)
    open(p, "w").write(s); print(p, "changed")

edit("orders.js", "sizeShow", [
 ('''export const sizeLabel = (s) => (!s || /^(standard|default size)$/i.test(s) ? "Small" : s === "Sling Size" ? "Sling" : s);
''', '''export const sizeLabel = (s) => (!s || /^(standard|default size)$/i.test(s) ? "Small" : s === "Sling Size" ? "Sling" : s);
// A size made for a door of the enclosure ("Small Magnetic") reads door first: "Magnetic, Small". The same item's plain size is then the latch one: "Latch, Small".
// The database names variations the same way (hq.variant_name). The stored size does not change; this is only how it is shown.
const DOOR = /^(.+) (Magnetic)$/;
let doorInv = null, doorSet = new Set();
const hasDoor = (r) => { if (doorInv !== store.inv) { doorInv = store.inv; doorSet = new Set(store.inv.filter((x) => DOOR.test(x.size || "")).map((x) => x.product_id + "|" + x.size.replace(DOOR, "$1"))); } return !!r && !!r.product_id && doorSet.has(r.product_id + "|" + r.size); };
// o: anything with a size and its inventory row id in `inv` (a plan piece, a spec), or an inventory row itself. "" when the item has no door size.
export function doorShow(o) { const size = (o && o.size) || ""; const m = size.match(DOOR); if (m) return m[2] + ", " + sizeLabel(m[1]); const r = o && (o.product_id ? o : o.inv ? store.invById.get(o.inv) : null); return hasDoor(r) ? "Latch, " + sizeLabel(r.size) : ""; }
export const sizeShow = (o) => doorShow(o) || sizeLabel(o && o.size);
'''),
])

edit("printplan.js", "sizeShow", [
 ('rank, sizeLabel, toast,', 'rank, sizeLabel, sizeShow, doorShow, toast,'),
 ('const specText = (s) => [s.size ? sizeLabel(s.size) : "", s.color]', 'const specText = (s) => [s.size ? sizeShow(s) : "", s.color]'),
 ('g.sizes[sizeLabel(p.size)] = (g.sizes[sizeLabel(p.size)] || 0) + 1;', 'g.sizes[sizeShow(p)] = (g.sizes[sizeShow(p)] || 0) + 1;'),
 ('bySize.push({ size: sizeLabel(c.size), gap });', 'bySize.push({ size: sizeShow({ size: c.size, inv: c.spec.inv }), gap });'),
 ('groups.set(k, { key: k, name: p.name, size: sizeBucket(p.size), pieces: [], colors: new Map() });', 'groups.set(k, { key: k, name: p.name, size: doorShow(p) || sizeBucket(p.size), pieces: [], colors: new Map() });'),
 ('r.sizes[sizeLabel(p.size)] = (r.sizes[sizeLabel(p.size)] || 0) + 1;', 'r.sizes[sizeShow(p)] = (r.sizes[sizeShow(p)] || 0) + 1;'),
 ('name: `${g.name}${sizeBucket(g.size) ? " · " + sizeBucket(g.size) : ""} ×${pcs.length}`', 'name: `${g.name} · ${doorShow(g) || sizeBucket(g.size)} ×${pcs.length}`'),
 ('${spec.size ? " · " + esc(sizeLabel(spec.size)) : ""}', '${spec.size ? " · " + esc(sizeShow(spec)) : ""}'),
 ('return [p.name, p.size, sizeLabel(p.size), p.color,', 'return [p.name, p.size, sizeShow(p), p.color,'),
 ('<span class="sub">${esc(sizeLabel(p.size))} · ${esc(shipLabel(o.shipBy).text)}', '<span class="sub">${esc(sizeShow(p))} · ${esc(shipLabel(o.shipBy).text)}'),
 ('{ key: k, name: p.name, base: bc.base || "", size, pieces: [] }', '{ key: k, name: p.name, base: bc.base || "", size, show: p.custom ? "Custom" : sizeShow(p), pieces: [] }'),
 ('<span class="sub"> · ${esc(r.size)}${r.base ?', '<span class="sub"> · ${esc(r.show)}${r.base ?'),
 ('`Printer for ${r.name} ${r.size} in ${c.label}`', '`Printer for ${r.name} ${r.show} in ${c.label}`'),
 ('${esc([p.name, p.size ? sizeLabel(p.size) : "", p.color].filter(Boolean).join(", "))}', '${esc([p.name, p.size ? sizeShow(p) : "", p.color].filter(Boolean).join(", "))}'),
 ('${r.size ? " · " + esc(sizeLabel(r.size)) : ""}</span></span><span class="mono">${r.sold7', '${r.size ? " · " + esc(sizeShow({ size: r.size, inv: r.key })) : ""}</span></span><span class="mono">${r.sold7'),
])

edit("inventory.js", "sizeShow", [
 ('rowParts, sizeLabel, sizeOptions,', 'rowParts, sizeLabel, sizeShow, sizeOptions,'),
 ('const label = (v) => [v.size ? sizeLabel(v.size) : "", v.color]', 'const label = (v) => [v.size ? sizeShow({ size: v.size, inv: v.r && v.r.id }) : "", v.color]'),
 ('`<em>${esc(sizeLabel(v.size))}</em>${esc(v.color)}`', '`<em>${esc(sizeShow({ size: v.size, inv: v.r && v.r.id }))}</em>${esc(v.color)}`'),
])
