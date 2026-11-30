# Applies the "fit follows door" app change to a folder holding orders.js and items.js (test/ on Nov 30; the root at go-live).
# Every place is found by an exact, unique piece of text; it stops if any is missing or appears twice.
import sys
d = sys.argv[1].rstrip("/")
def edit(name, pairs):
    p = f"{d}/{name}"; s = open(p).read()
    if "fit_by_door" in s: print(name, "already carries the change"); return
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:90])
        s = s.replace(a, b)
    open(p, "w").write(s); print(name, "changed")
edit("orders.js", [
 ('''  const c1 = l.c1 || "", c2 = l.c2 && l.c2 !== c1 ? l.c2 : ""; const opt = l.option_code || "standard"; let scheme;
''', '''  const c1 = l.c1 || "", c2 = l.c2 && l.c2 !== c1 ? l.c2 : ""; const opt = l.option_code || "standard"; let scheme;
  // an item sized to the enclosure's door: worked out as the plain (latch) piece, then its other-door version (made on save when it isn't there yet)
  if (opt !== "standard" && p.fit_by_door && encDoors(size).includes(opt)) {
    const st = pickState({ ...l, size_code: size, option_code: "standard" }); const tail = (nm) => (nm.endsWith(")") ? nm.slice(0, -1) + ", " + doorName(opt) + ")" : nm + " (" + doorName(opt) + ")");
    if (st.status === "variant") { const v = cat.varByKey.get(vkey(p.id, size, st.scheme, opt)); return v ? { status: "variant", v, name: v.name, size, scheme: st.scheme } : { status: "creatable", name: tail(st.name), size, scheme: st.scheme, offer: false }; }
    return st.status === "creatable" ? { ...st, name: tail(st.name) } : st;
  }
'''),
 ('''const encDoors = (size) => [...new Set(cat.variants.filter((v) => v.product_id === "enclosure" && v.size_code === size && !v.archived).map((v) => v.option_code || "standard"))].sort((a, b) => (a === "standard" ? -1 : 1) - (b === "standard" ? -1 : 1));
''', '''const encDoors = (size) => [...new Set(cat.variants.filter((v) => v.product_id === "enclosure" && v.size_code === size && !v.archived).map((v) => v.option_code || "standard"))].sort((a, b) => (a === "standard" ? -1 : 1) - (b === "standard" ? -1 : 1));
const doorName = (d) => (!d || d === "standard" ? "Latch" : d.replace(/-/g, " ").replace(/\\b\\w/g, (c) => c.toUpperCase()));
// Floors, wraps and background inserts are sized to the enclosure's door (products.fit_by_door): the piece is made once per door its size of enclosure comes with.
const isFit = (l) => l.kind === "pick" && l.product_id !== "enclosure" && !!(cat.byProduct.get(l.product_id) || {}).fit_by_door;
// the door of the order's enclosure in that size (none, or two that differ = no answer)
const fitDoor = (f, size) => { const ds = [...new Set(f.lines.filter((x) => x.kind === "pick" && x.product_id === "enclosure" && x.size_code === size).map((x) => x.option_code || "standard"))]; return ds.length === 1 ? ds[0] : ""; };
// A new line takes the enclosure's door. A saved line, or one a person set, keeps its own: a difference is flagged (fitSays), never changed quietly.
function fillFit(f) { for (const l of f.lines) { if (!isFit(l)) continue; if (!encDoors(l.size_code).includes(l.option_code || "standard")) { l.option_code = "standard"; continue; } if (l.uid || l.fitSet) continue; const d = fitDoor(f, l.size_code); if (d) l.option_code = d; } }
const fitSays = (f, l) => { if (!f || !isFit(l)) return ""; const d = fitDoor(f, l.size_code); return d && d !== (l.option_code || "standard") ? "Enclosure is " + doorName(d) : ""; };
'''),
 ('''    const sizeSel = sizes.length > 1 ? `<select data-l="${i}" data-lf="size_code" aria-label="Size">${l.size_code ? "" : `<option value="" selected>—</option>`}${sizes.map((s) => `<option value="${esc(s.code)}" ${s.code === l.size_code ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select>` : `<span class="na">One size</span>`;
''', '''    const fitP = isFit(l); const door = l.option_code || "standard"; const doorsOf = (code) => (fitP ? encDoors(code).filter((d) => d !== "standard") : []); // a piece sized to the door: "Small · Magnetic" sits under Small
    const sizeSel = sizes.length > 1 || sizes.some((s) => doorsOf(s.code).length) ? `<select data-l="${i}" data-lf="size_code" aria-label="Size">${l.size_code ? "" : `<option value="" selected>—</option>`}${sizes.map((s) => `<option value="${esc(s.code)}" ${s.code === l.size_code && (!fitP || door === "standard") ? "selected" : ""}>${esc(s.name)}</option>` + doorsOf(s.code).map((d) => `<option value="${esc(s.code)}|${esc(d)}" ${s.code === l.size_code && door === d ? "selected" : ""}>${esc(s.name)} · ${esc(doorName(d))}</option>`).join("")).join("")}</select>` : `<span class="na">One size</span>`;
'''),
 ('''    const says = l.said ? textCheck(l.said, l, p) : "";
''', '''    const says = l.said ? textCheck(l.said, l, p) : ""; const fit = fitSays(F.form, l);
'''),
 ('''l.option_code && l.option_code !== "standard" ? esc(l.option_code) : "", l.src ?''', '''l.option_code && l.option_code !== "standard" && !fitP ? esc(l.option_code) : "", l.src ?'''),
 ('''data-keeppick="${i}" title="The pick is right; the order's words move to the line note">Keep pick</button></span>` : ""}</div>''', '''data-keeppick="${i}" title="The pick is right; the order's words move to the line note">Keep pick</button></span>` : ""}${fit ? `<span class="flag">${esc(fit)}</span>` : ""}</div>'''),
 ('''const host = $("#odHost"); fillColorDefaults(f);''', '''const host = $("#odHost"); fillColorDefaults(f); fillFit(f);'''),
 ('''function setDoor(f, door) { const e = f.lines.find((l) => l.kind === "pick" && l.product_id === "enclosure"); if (e) e.option_code = door; }''', '''function setDoor(f, door) { const e = f.lines.find((l) => l.kind === "pick" && l.product_id === "enclosure"); if (!e) return; const old = e.option_code || "standard"; e.option_code = door; for (const l of f.lines) if (isFit(l) && l.size_code === e.size_code && (l.option_code || "standard") === old && encDoors(l.size_code).includes(door)) l.option_code = door; }'''),
 ('''else if (k === "text") { l.text = el.value; } else l[k] = el.value; }); };''', '''else if (k === "text") { l.text = el.value; } else if (k === "size_code") { const [sz, d] = el.value.split("|"); if (isFit(l)) { const opt = d || "standard"; if (sz !== (l.size_code || "") || opt !== (l.option_code || "standard")) l.fitSet = true; l.option_code = opt; } l.size_code = sz; } else l[k] = el.value; }); };'''),
 ('''const copyLine = (l) => ({ ...l, uid: undefined, group_uid: null, print_state: undefined, packed: undefined, src: "repeat" });''', '''const copyLine = (l) => ({ ...l, uid: undefined, group_uid: null, print_state: undefined, packed: undefined, src: "repeat", fitSet: true }); // fitSet: a copy keeps each piece's door as the order had it'''),
])
edit("items.js", [
 ('''color_required: !!r.color_required, printed:''', '''color_required: !!r.color_required, fit_by_door: !!r.fit_by_door, printed:'''),
 ('''aria-pressed="${cur.color_required}">Color required</button>''', '''aria-pressed="${cur.color_required}">Color required</button><button type="button" class="ce-tog" data-flag="fit_by_door" aria-pressed="${cur.fit_by_door}" title="Made once per enclosure door: latch and magnetic are different sizes">Fit follows door</button>'''),
 ('''color_required: cur.color_required, addon:''', '''color_required: cur.color_required, fit_by_door: cur.fit_by_door, addon:'''),
 ('''<label>${cur.id === "enclosure" ? "Door" : "Option"}''', '''<label>${cur.id === "enclosure" || cur.fit_by_door ? "Door" : "Option"}'''),
 ('''const optLabel = (code) => (cur && cur.id === "enclosure" ?''', '''const optLabel = (code) => (cur && (cur.id === "enclosure" || cur.fit_by_door) ?'''),
])
