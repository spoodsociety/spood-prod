# Real data: a working session. Queue ten real pieces on five printers, print and finalize them, pack them, mark finished orders Done.
import asyncio, collections
from flows import *
R = Report()
def snap_stock(): return {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}
def lst(uid): return q("select l.order_id, l.qty, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st from hq.order_lines l where l.uid = %s", (uid,))[0]
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen", tab="print"); L = await rig.page("Kelly"); st0 = snap_stock()
    bad, missing = await screen_vs_db(L); R.check("H4 before anything: every line on Bin View shows what the database holds", not bad, bad[:6]); print("   lines in the database not drawn on the board:", len(missing))
    await view(K, "needs")
    pieces = await K.evaluate("[...document.querySelectorAll('#pqHost select[data-act=\"pick\"]')].filter(s => !/On the shelf/.test((s.closest('tr, li, .prow, .row, div') || s.parentElement).innerText)).map(s => s.dataset.piece)")
    pieces = [x for x in pieces if "#" not in x][:10]; print("pieces to print:", len(pieces))
    for i, pid in enumerate(pieces):
        sel = K.locator(f'#pqHost select[data-act="pick"][data-piece="{pid}"]'); await sel.evaluate("e => e.scrollIntoView({block:'center'})"); await sel.select_option(str(2 + i % 5)); await asyncio.sleep(0.15)
    await press(K, "#commitBtn"); await settle(K); await asyncio.sleep(0.6); print("   toast:", await toast(K))
    queued = [(lane, b) for lane, bs in plan()["lanes"].items() for b in bs if b["state"] == "queued"]; got = sorted(i["pieceId"] for _, b in queued for i in b["items"])
    R.check("H4 ten pieces committed: all ten are in queued batches in the database, two per printer", got == sorted(pieces) and collections.Counter(l for l, _ in queued) == collections.Counter({str(k): 1 for k in range(2, 7)}), (len(got), [(l, b["id"], len(b["items"])) for l, b in queued]))
    await view(K, "queues")
    for lane, b in queued:
        for act in ("startBatch", "finishPrinting", "finalize"): await batch_act(K, act, b["id"])
    states = [batch_by_id(b["id"])[1]["state"] for _, b in queued]; R.check("H4 all five batches started, finished and finalized", states == ["done"] * len(queued), states)
    ls = {u: lst(u) for u in pieces}; notdone = [(u[:8], ls[u]["ps"], ls[u]["src"], ls[u]["qty"]) for u in pieces if ls[u]["ps"] != "printed"]
    R.check("H4 all ten order lines are Done in the database", not notdone, notdone)
    R.check("H4 printing for orders moved no shelf count", snap_stock() == st0, [(k, st0[k], v) for k, v in snap_stock().items() if st0[k] != v][:5])
    await press(L, "#refreshBtn"); await settle(L); await asyncio.sleep(0.5)
    noboxes = [u[:8] for u in pieces if await L.locator(f'input.npack[data-pack="{u}"]:not(:disabled)').count() == 0]
    R.check("H4 Kelly's Bin View shows a tick box on each of the ten", not noboxes, noboxes)
    for u in pieces: await tick(L, u)
    ls = {u: lst(u) for u in pieces}; notpacked = [(u[:8], ls[u]["packed"], ls[u]["pf"], ls[u]["st"]) for u in pieces if not (ls[u]["packed"] and ls[u]["pf"] == "print" and ls[u]["st"] == 0)]
    R.check("H4 Kelly ticks all ten: each is packed from a print, nothing taken from the shelf", not notpacked and snap_stock() == st0, notpacked)
    # orders now fully packed: mark them Done
    full = [r["order_id"] for r in q("select l.order_id from hq.order_lines l join hq.orders o on o.id = l.order_id where o.status <> 'Done' and o.deleted_at is null group by 1 having bool_and(l.packed)")]
    full = [o for o in full if o in {ls[u]["order_id"] for u in pieces}]; print("orders now fully packed:", len(full)); done_bad = []
    for oid in full:
        stb = snap_stock(); await set_status(L, oid, "Done"); s = q1("select status from hq.orders where id=%s", (oid,))
        if s != "Done" or snap_stock() != stb: done_bad.append((oid[:6], s, await toast(L)))
    R.check("H4 each fully packed order marks Done, and Done takes nothing more from the shelf", not done_bad, done_bad)
    await asyncio.sleep(21); await settle(K); await settle(L); await go_tab(K, "bins"); await asyncio.sleep(0.5)
    for nm, pg in (("Kristen", K), ("Kelly", L)):
        bad, missing = await screen_vs_db(pg); R.check(f"H4 after all of it and a refresh, every line on {nm}'s Bin View shows what the database holds", not bad, bad[:6])
    ls = {u: lst(u) for u in pieces}; R.check("H4 the ten are still Done and packed after the refresh", all(ls[u]["packed"] and ls[u]["ps"] == "printed" for u in pieces), [(u[:8], ls[u]["ps"], ls[u]["packed"]) for u in pieces if not (ls[u]["packed"] and ls[u]["ps"] == "printed")])
    neg = ledger_ok(); R.check("H4 no shelf count below zero", not neg, neg)
    print("errors K:", K.log["errors"][:3], K.log["console"][:3], "L:", L.log["errors"][:3], L.log["console"][:3]); R.done("H4"); await rig.stop()
asyncio.run(main())
