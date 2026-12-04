# Real data: tick every box on the board that can be ticked, check each in the database, then untick them all.
import asyncio, json
from flows import *
R = Report()
def L(uid): return q("select l.uid::text uid, l.qty, l.variant_id, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st, (select r.in_stock from hq.inventory_rows() r join hq.variants v on v.notion_inventory_id = r.id where v.id = l.variant_id) stock from hq.order_lines l where l.uid = %s", (uid,))[0]
def all_lines(): return {r["uid"]: (r["ps"], r["src"], r["packed"], r["pf"], r["st"]) for r in q("select l.uid::text uid, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st from hq.order_lines l join hq.orders o on o.id = l.order_id where o.status <> 'Done' and o.deleted_at is null")}
def snap_stock(): return {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); base = all_lines(); st0 = snap_stock(); pl0 = q1("select md5(value::text) from hq.app_state where key='printplan2/main'")
    uids = await K.evaluate("[...document.querySelectorAll('.ncard input.npack:not(:disabled):not(:checked)')].map(b => b.dataset.pack)"); print("boxes that can be ticked:", len(uids), "| already ticked:", await K.locator(".ncard input.npack:checked").count(), "| lines on the board:", await K.locator(".nline").count())
    bad = []; missed = []; api = {}
    for od in q1("select hq.read_orders('open')"):
        for l in od["lines"]: api[l["uid"]] = (l.get("kind"), l.get("alloc") or 0)
    for u in uids:
        b = L(u); hit = await press(K, f'input.npack[data-pack="{u}"]'); await settle(K); a = L(u)
        scr = await K.evaluate("u => { const x = document.querySelector(`input.npack[data-pack=\"${u}\"]`); return x ? x.checked : null; }", u)
        err = await K.evaluate("u => (document.querySelector(`.nline[data-line=\"${u}\"] .lerr`) || {textContent: ''}).textContent", u)
        kind, alloc = api.get(u, (None, 0)); want_pf = "shelf" if alloc > 0 and b["ps"] != "printed" else "print"
        ok = a["packed"] and scr is True and not err and a["pf"] == want_pf and (a["st"] == (alloc if want_pf == "shelf" else 0)) and (b["stock"] is None or a["stock"] == b["stock"] - a["st"])
        if not hit: missed.append(u[:8])
        if not ok: bad.append((u[:8], kind, alloc, "before", (b["ps"], b["qty"], b["stock"]), "after", (a["packed"], a["pf"], a["st"], a["stock"]), "screen", scr, err[:80]))
    R.check(f"H2 every one of {len(uids)} ticks landed on its box", not missed, missed)
    R.check(f"H2 every tick is packed in the database and on screen, from the right place, with the shelf down by the right number", not bad, bad[:6])
    neg = ledger_ok(); R.check("H2 no shelf count below zero with everything ticked", not neg, neg)
    bad2 = []
    for u in reversed(uids):
        await press(K, f'input.npack[data-pack="{u}"]'); await settle(K); a = L(u)
        if a["packed"] or a["st"] != 0: bad2.append((u[:8], a["packed"], a["st"]))
    R.check("H2 every untick is unpacked in the database", not bad2, bad2[:6])
    end = all_lines(); diff = [(k[:8], base[k], end[k]) for k in base if base[k] != end.get(k)]
    R.check("H2 after ticking and unticking everything, every line is exactly as it started", not diff, diff[:8]); print("lines that ended different:", len(diff))
    st1 = snap_stock(); sd = [(q1("select item from hq.inventory_rows() where id=%s", (k,)), st0[k], st1[k]) for k in st0 if st0[k] != st1[k]]
    R.check("H2 every shelf count is back where it started", not sd, sd[:8])
    print("print plan changed by the ticks:", q1("select md5(value::text) from hq.app_state where key='printplan2/main'") != pl0)
    print("errors K:", K.log["errors"][:3], K.log["console"][:3]); R.done("H2"); await rig.stop()
asyncio.run(main())
