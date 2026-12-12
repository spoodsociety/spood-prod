import asyncio
from flows import *
R = Report(); ONE_M = (("Mushroom Hide", None, "Cherry"),)
def S(oid, i=0): l = lines(oid)[i]; return (l["ps"], l["src"], l["packed"], l["pf"], l["st"])
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    a = await new_order(K, "ZZ Give", ONE_M, days=6); b = await new_order(K, "ZZ Take", ONE_M, days=1); ua, ub = lines(a)[0]["uid"], lines(b)[0]["uid"]
    await go_tab(K, "print"); pr = free_printer(); await assign(K, ua, pr); lane, ba = batch_of(ua); await view(K, "queues"); await batch_act(K, "startBatch", ba["id"]); print("giver:", S(a), "batch", ba["id"], batch_of(ua)[1]["state"])
    await go_tab(K, "bins"); await menu(K, ub, "[data-take]"); await asyncio.sleep(0.6)
    if await K.locator(".obmodal [data-pick]").count():
        await press(K, ".obmodal [data-pick]"); await asyncio.sleep(0.4)
        if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]')
        await settle(K); await asyncio.sleep(0.5)
    _, bb = batch_by_id(ba["id"]); print("after take: giver", S(a), "| taker", S(b), "| the batch that was printing:", bb and (bb["state"], [(i.get("pieceId") or "")[:8] for i in bb["items"]]), "| taker's piece in a batch:", batch_of(ub)[1] and batch_of(ub)[1]["state"], "| toast:", await toast(K))
    R.check("J1 taking a piece that is printing: the print on the printer now belongs to the taker's line", bool(batch_of(ub)[1]) and S(b)[:2] == ("printing", "plan"), ("batch gone" if not bb else bb["state"]))
    print("   taker's line on the board reads:", " ".join((await K.evaluate("u => document.querySelector(`.nline[data-line=\"${u}\"]`).innerText", ub)).split()), "|", await line_class(K, ub))
    await go_tab(K, "print"); await view(K, "queues")
    for act in ("finishPrinting", "finalize"): await batch_act(K, act, ba["id"])
    R.check("J1 when that print is finished and finalized, the taker's line is Done", S(b)[:2] == ("printed", "plan"), S(b))
    await view(K, "needs"); R.check("J1 the giver's line is back to Needs printing and is listed there again", S(a)[:2] == ("print", "bin") and await K.locator(f'#pqHost #orders .pq-add:not(.all)[data-act="add"][data-ids="{ua}"]').count() == 1, S(a))
    # J2 the same when the print is finished and waiting for review
    await go_tab(K, "bins"); c = await new_order(K, "ZZ Give Two", ONE_M, days=6); d = await new_order(K, "ZZ Take Two", ONE_M, days=1); uc, ud = lines(c)[0]["uid"], lines(d)[0]["uid"]
    await go_tab(K, "print"); await assign(K, uc, free_printer()); _, bc = batch_of(uc); await view(K, "queues"); await batch_act(K, "startBatch", bc["id"]); await batch_act(K, "finishPrinting", bc["id"]); print("giver two:", S(c), batch_of(uc)[1]["state"])
    await go_tab(K, "bins"); await menu(K, ud, "[data-take]"); await asyncio.sleep(0.6); await press(K, ".obmodal [data-pick]"); await settle(K); await asyncio.sleep(0.5)
    _, bd = batch_of(ud); R.check("J2 taking a piece waiting for review: the batch lists the taker, the taker is Done, the giver needs printing", bool(bd) and bd["id"] == bc["id"] and S(d)[:2] == ("printed", "plan") and S(c)[:2] == ("print", "bin"), (bd and bd["state"], S(c), S(d)))
    await go_tab(K, "print"); await view(K, "queues"); await batch_act(K, "finalize", bc["id"]); await asyncio.sleep(0.3)
    R.check("J2 after Finalize the taker is still Done and the giver still needs printing", S(d)[0] == "printed" and S(c)[:2] == ("print", "bin"), (S(c), S(d)))
    bad, _ = await screen_vs_db(K) if not await go_tab(K, "bins") else ([], 0); R.check("J the board matches the database", not bad, bad[:4])
    print("log:", q("select kind, data->>'from' f, data->>'to' t, data->>'state' s from hq.app_log where kind = 'plan_piece_moved'"))
    print("errors:", K.log["errors"][:3], K.log["console"][:3])
    await rig.stop(); R.done("J")
asyncio.run(main())
