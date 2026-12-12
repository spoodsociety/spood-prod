# Real data: open every open order in the form, change one harmless field, save. Nothing else may change.
import asyncio, json
from flows import *
R = Report()
def snap_lines(oid): return q("select uid::text, line_no, text, qty, variant_id, match, group_uid::text, print_state, print_src, packed, packed_from, shelf_taken, note, tag, size_1, size_2, size_3, size_unit, size_basis, conflict from hq.order_lines where order_id = %s order by line_no", (oid,))
def snap_stock(): return {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}
def snap_plan(): return q1("select md5(value::text) from hq.app_state where key='printplan2/main'")
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    ids = await K.evaluate("[...document.querySelectorAll('.ncard[data-ob]')].map(c => c.dataset.ob)"); st0 = snap_stock(); pl0 = snap_plan(); bad = []; blocked = []; changed = []; filled = []
    for i, oid in enumerate(ids):
        before = snap_lines(oid); v0 = q1("select version from hq.orders where id=%s", (oid,))
        if not await press(K, f'.ncard[data-ob="{oid}"] [data-obedit]'): bad.append((oid[:6], "no edit button")); continue
        await asyncio.sleep(0.7)
        if await K.locator('[data-f="state"]').count() == 0: bad.append((oid[:6], "form did not open")); continue
        await K.fill('[data-f="state"]', "ZZ"); await K.keyboard.press("Tab"); await asyncio.sleep(0.15); await save_form(K)
        errs = await K.evaluate("[...document.querySelectorAll('#odHost .savebar .errors span:not(.sub)')].map(e => e.textContent)") if await K.locator("#odHost .savebar").count() else []
        v1 = q1("select version, state from hq.orders where id=%s", (oid,)); after = snap_lines(oid); saved = q1("select state from hq.orders where id=%s", (oid,)) == "ZZ"
        if not saved:
            blocked.append((oid[:6], len(before), errs[:2]))
            if await K.locator('#odHost [data-act="cancel"]').count(): await press(K, '#odHost [data-act="cancel"]'); await asyncio.sleep(0.3)
            if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]'); await asyncio.sleep(0.3)
        if after != before:
            diff = [(b["line_no"], k, b[k], a[k]) for b, a in zip(before, after) for k in b if b[k] != a[k]]
            byline = {}
            for ln, k, was, now in diff: byline.setdefault(ln, []).append((k, was, now))
            def fill(ch):
                ks = {k for k, _, _ in ch}; bowl = ks <= {"text", "variant_id", "match"} and any(k == "text" and str(w).endswith(")") and str(n).startswith(str(w)[:-1] + ", ") for k, w, n in ch)  # a color filled by rule: Bowl Feeder (Nov 25), Branch Climb (Dec 9)
                dims = ks <= {"size_1", "size_2", "size_3"} and all(w is None for _, w, _ in ch)
                fit = ks <= {"text", "variant_id", "match", "print_state", "print_src", "conflict"} and any(k == "text" and "(Latch, Small" in str(w) and "(Magnetic, Small" in str(n) for k, w, n in ch)  # a piece sized for the order's magnetic enclosure (Dec 5)
                return bowl or dims or fit
            if len(before) == len(after) and all(fill(ch) for ch in byline.values()): filled.append((oid[:6], sorted(byline)))
            else: changed.append((oid[:6], len(before), len(after), diff[:4]))
    R.check(f"H1 all {len(ids)} open orders opened in the form", not bad, bad)
    R.check(f"H1 a harmless header change saved on every open order", not blocked, blocked)
    R.check("H1 no line of any order changed, apart from a color the form fills by rule, a custom size or the enclosure's size the form fills in by rule", not changed, changed); print("orders where the form filled something by rule:", filled)
    st1 = snap_stock(); R.check("H1 no shelf count moved", st1 == st0, [(k, st0[k], st1.get(k)) for k in st0 if st0[k] != st1.get(k)][:6])
    R.check("H1 the print plan is exactly as it was", snap_plan() == pl0)
    print("blocked detail:", json.dumps(blocked)[:900]); print("changed detail:", json.dumps(changed, default=str)[:1500])
    print("errors K:", K.log["errors"][:3], K.log["console"][:3]); R.done("H1"); await rig.stop()
asyncio.run(main())
