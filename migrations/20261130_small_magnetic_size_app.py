# Applies the "Small Magnetic is a size" app change to a folder holding orders.js and inventory.js (test/ on Nov 30; the root at go-live).
# Every place is found by an exact, unique piece of text; it stops if any is missing or appears twice.
import sys
d = sys.argv[1].rstrip("/")
def edit(name, mark, pairs):
    p = f"{d}/{name}"; s = open(p).read()
    if mark in s: print(name, "already carries the change"); return
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:90])
        s = s.replace(a, b)
    open(p, "w").write(s); print(name, "changed")
edit("orders.js", "fitWant", [
 # the size list
 ('''export const SIZES = ["Small", "Large", "Mini", "Sling Size", "Standard", "Custom", "Default Size"];''',
  '''export const SIZES = ["Small", "Small Magnetic", "Large", "Mini", "Sling Size", "Standard", "Custom", "Default Size"];'''),
 ('''export const SIZE_OPTIONS = ["Large", "Small", "Mini", "Sling Size", "Custom"];''',
  '''export const SIZE_OPTIONS = ["Large", "Small", "Small Magnetic", "Mini", "Sling Size", "Custom"];'''),
 # the order's words: "Small" agrees with a size made for a door of Small (mirrors hq.line_check)
 ('''if (sz && l.size_code && sz !== l.size_code && !(sz === "small" && l.size_code === "standard")) return''',
  '''if (sz && l.size_code && sz !== l.size_code && !(sz === "small" && l.size_code === "standard") && !l.size_code.startsWith(sz + "-")) return'''),
 # which size goes with which enclosure
 ('''const encDoors = (size) => [...new Set(cat.variants.filter((v) => v.product_id === "enclosure" && v.size_code === size && !v.archived).map((v) => v.option_code || "standard"))].sort((a, b) => (a === "standard" ? -1 : 1) - (b === "standard" ? -1 : 1));
''', '''const encDoors = (size) => [...new Set(cat.variants.filter((v) => v.product_id === "enclosure" && v.size_code === size && !v.archived).map((v) => v.option_code || "standard"))].sort((a, b) => (a === "standard" ? -1 : 1) - (b === "standard" ? -1 : 1));
// The magnetic enclosure is larger inside, so a floor, wrap or background made for it is its own size: "Small Magnetic" (code small-magnetic).
// A size made for a door of an enclosure carries the enclosure's size, a dash, and the door. That is the only link between a piece and an enclosure.
const doorName = (d) => (!d || d === "standard" ? "Latch" : d.replace(/-/g, " ").replace(/\\b\\w/g, (c) => c.toUpperCase()));
const doorSize = (base, door) => (!door || door === "standard" ? base : base + "-" + door);
const madeIn = (p, code) => !!p && (p.size_codes || []).some((s) => s.code === code);
// what a piece's size says about the enclosure it fits: small -> { base: "small", door: "standard" }, small-magnetic -> { base: "small", door: "magnetic" }; door "" = not an enclosure's size
const fitOf = (code) => { for (const s of (cat.byProduct.get("enclosure") || {}).size_codes || []) { if (code === s.code) return { base: s.code, door: "standard" }; for (const d of encDoors(s.code)) if (d !== "standard" && code === s.code + "-" + d) return { base: s.code, door: d }; } return { base: code, door: "" }; };
// the door of the order's enclosure in that size (none, or two that differ = no answer)
const fitDoor = (f, base) => { const ds = [...new Set(f.lines.filter((x) => x.kind === "pick" && x.product_id === "enclosure" && x.size_code === base).map((x) => x.option_code || "standard"))]; return ds.length === 1 ? ds[0] : ""; };
// the size this piece should be for the order's enclosure, when that is not the size it has and the item is made in it (mirrors hq.fit_check)
const fitWant = (f, l) => { if (!f || l.kind !== "pick" || l.product_id === "enclosure" || !l.size_code) return ""; const o = fitOf(l.size_code); if (!o.door) return ""; const d = fitDoor(f, o.base); if (!d) return ""; const want = doorSize(o.base, d); return want !== l.size_code && madeIn(cat.byProduct.get(l.product_id), want) ? want : ""; };
// A new line takes the size that fits the order's enclosure. A saved line, or one a person set, keeps its own: a difference is flagged (fitSays), never changed quietly.
function fillFit(f) { for (const l of f.lines) { if (l.uid || l.fitSet) continue; const w = fitWant(f, l); if (w) l.size_code = w; } }
const fitSays = (f, l) => { const w = fitWant(f, l); return w ? "Enclosure is " + doorName(fitOf(w).door) : ""; };
'''),
 ('''    const says = l.said ? textCheck(l.said, l, p) : "";
''', '''    const says = l.said ? textCheck(l.said, l, p) : ""; const fit = fitSays(F.form, l);
'''),
 ('''data-keeppick="${i}" title="The pick is right; the order's words move to the line note">Keep pick</button></span>` : ""}</div>''',
  '''data-keeppick="${i}" title="The pick is right; the order's words move to the line note">Keep pick</button></span>` : ""}${fit ? `<span class="flag">${esc(fit)}</span>` : ""}</div>'''),
 ('''const host = $("#odHost"); fillColorDefaults(f);''', '''const host = $("#odHost"); fillColorDefaults(f); fillFit(f);'''),
 # the door buttons and the enclosure buttons carry the pieces to the size that fits
 ('''function setDoor(f, door) { const e = f.lines.find((l) => l.kind === "pick" && l.product_id === "enclosure"); if (e) e.option_code = door; }''',
  '''function setDoor(f, door) { const e = f.lines.find((l) => l.kind === "pick" && l.product_id === "enclosure"); if (!e) return; const old = e.option_code || "standard"; e.option_code = door;
  for (const l of f.lines) { if (l.kind !== "pick" || l.product_id === "enclosure") continue; const o = fitOf(l.size_code); const w = doorSize(e.size_code, door); if (o.base === e.size_code && o.door === old && madeIn(cat.byProduct.get(l.product_id), w)) l.size_code = w; } }'''),
 ('''const p = cat.byProduct.get(l.product_id); if (p && (p.size_codes || []).some((s) => s.code === size) && l.size_code !== "custom") l.size_code = size; }
}''', '''const p = cat.byProduct.get(l.product_id); if (p && (p.size_codes || []).some((s) => s.code === size) && l.size_code !== "custom") { const w = doorSize(size, encDoorOf(f)); l.size_code = madeIn(p, w) ? w : size; } }
}'''),
 # a size a person picks on a line is theirs: the form stops following the enclosure for that line
 ('''else if (k === "text") { l.text = el.value; } else l[k] = el.value; }); };''',
  '''else if (k === "text") { l.text = el.value; } else if (k === "size_code") { if (el.value !== (l.size_code || "")) l.fitSet = true; l.size_code = el.value; } else l[k] = el.value; }); };'''),
 ('''const copyLine = (l) => ({ ...l, uid: undefined, group_uid: null, print_state: undefined, packed: undefined, src: "repeat" });''',
  '''const copyLine = (l) => ({ ...l, uid: undefined, group_uid: null, print_state: undefined, packed: undefined, src: "repeat", fitSet: true }); // fitSet: a copy keeps each piece's size as the order had it'''),
])
edit("inventory.js", '"Small Magnetic"', [
 ('''const SIZE_ORDER = ["Mini", "Sling Size", "Small", "Standard", "Large", "", "Custom", ""];
const sizeRank = (s) => { const i = SIZE_ORDER.indexOf(s); return i < 0 ? 5 : s ? i : 7; }; // a size not listed sorts after Large''',
  '''const SIZE_ORDER = ["Mini", "Sling Size", "Small", "Small Magnetic", "Standard", "Large", "", "Custom", ""];
const sizeRank = (s) => { const i = SIZE_ORDER.indexOf(s); return i < 0 ? 6 : s ? i : 8; }; // a size not listed sorts after Large'''),
])
