# Real data: finish and finalize every batch that is printing right now; check order lines and shelf counts; undo.
import asyncio, json, collections
from flows import *
R = Report()
def lstate(uid): 
    r = q("select print_state ps, print_src src, packed, qty from hq.order_lines where uid = %s", (uid,)); return r[0] if r else None
def snap_stock(): return {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen", tab="print"); await view(K, "queues")
    todo = [(lane, b) for lane, bs in plan()["lanes"].items() for b in bs if b["state"] in ("printing", "review")]; print("batches printing or waiting for review:", [(l, b["id"], b["state"], len(b["items"])) for l, b in todo])
    for lane, b in todo:
        bid = b["id"]; order_pieces = [i["pieceId"] for i in b["items"] if i.get("pieceId")]; stock_pieces = [i for i in b["items"] if not i.get("pieceId")]
        uids = sorted(set(pid.split("#")[0] for pid in order_pieces)); pre = {u: lstate(u) for u in uids}; st0 = snap_stock(); want_stock = collections.Counter(i["spec"].get("inv") for i in stock_pieces if i.get("spec", {}).get("inv") and not i.get("dest"))
        print(f"-- {bid} on printer {lane}: {len(order_pieces)} order pieces on {len(uids)} lines, {len(stock_pieces)} stock pieces; item keys: {sorted(set(k for i in b['items'] for k in i))}")
        if b["state"] == "printing": await batch_act(K, "finishPrinting", bid)
        await batch_act(K, "finalize", bid); _, nb = batch_by_id(bid)
        R.check(f"H3 {bid}: finalized in the database", nb and nb["state"] == "done", (nb and nb["state"], await toast(K)))
        post = {u: lstate(u) for u in uids}; gone = [u[:8] for u in uids if post[u] is None]
        # a line is Done when every one of its pieces has been printed (or it was already packed)
        notdone = [(u[:8], pre[u], post[u]) for u in uids if post[u] and not post[u]["packed"] and post[u]["ps"] != "printed" and sum(1 for pid in order_pieces if pid.split("#")[0] == u) >= post[u]["qty"]]
        R.check(f"H3 {bid}: every order line whose pieces were all in the batch is Done", not notdone, notdone[:5])
        if gone: print("   pieces for lines that no longer exist:", gone)
        st1 = snap_stock(); moved = {k: st1[k] - st0[k] for k in st0 if st1[k] != st0[k]}
        R.check(f"H3 {bid}: the shelf went up by exactly the stock pieces in the batch, and nothing else moved", moved == dict(want_stock), ("moved", moved, "expected", dict(want_stock)))
        await press(K, "#undoBtn"); await settle(K); await asyncio.sleep(0.4); st2 = snap_stock(); back = {u: lstate(u) for u in uids}; _, ub = batch_by_id(bid)
        R.check(f"H3 {bid}: Undo puts the batch, the shelf and the lines back", ub and ub["state"] == "review" and st2 == st0 and all((back[u] or {}).get("ps") == (pre[u] or {}).get("ps") or (pre[u] or {}).get("ps") in ("printing", "") for u in uids), (ub and ub["state"], {k: st2[k] - st0[k] for k in st0 if st2[k] != st0[k]}, [(u[:8], pre[u], back[u]) for u in uids if (back[u] or {}).get("ps") != (pre[u] or {}).get("ps")][:4]))
        await batch_act(K, "finalize", bid)
    neg = ledger_ok(); R.check("H3 no shelf count below zero", not neg, neg)
    print("errors K:", K.log["errors"][:3], K.log["console"][:3]); R.done("H3"); await rig.stop()
asyncio.run(main())
