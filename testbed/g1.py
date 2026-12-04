import asyncio
from flows import *
R = Report(); WHITE = "Bowl Feeder (Small, White)"; ONE_M = (("Mushroom Hide", None, "Cherry"),)
def S(oid, i=0): l = lines(oid)[i]; return (l["ps"], l["src"], l["packed"], l["pf"], l["st"])
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); L = await rig.page("Kelly", tab="print")
    # G1 a line of two pieces
    w0 = stock(WHITE); await press(K, "#binNew"); await asyncio.sleep(0.6); await fill_head(K, "ZZ Qty Two"); await add_item(K, "Bowl Feeder", None, "White")
    await K.fill('#odHost input[data-l="0"][data-lf="qty"]', "2"); await K.keyboard.press("Tab"); await asyncio.sleep(0.3); await save_form(K); o1 = order("ZZ Qty Two")[0]["id"]; u1 = lines(o1)[0]["uid"]
    await tick(K, u1); R.check("G1 a line of 2 ticked packed takes 2 off the shelf", S(o1)[2:] == (True, "shelf", 2) and stock(WHITE) == w0 - 2, (S(o1), w0, stock(WHITE)))
    await tick(K, u1); R.check("G1 unticked, both go back", S(o1)[2:] == (False, None, 0) and stock(WHITE) == w0, (S(o1), stock(WHITE)))
    # G2 a line of two with one on the shelf
    await set_count(K, MUSH, 1); await go_tab(K, "bins"); await press(K, "#binNew"); await asyncio.sleep(0.6); await fill_head(K, "ZZ Two Need One"); await add_item(K, "Mushroom Hide", None, "Cherry")
    await K.fill('#odHost input[data-l="0"][data-lf="qty"]', "2"); await K.keyboard.press("Tab"); await asyncio.sleep(0.3); await save_form(K); o2 = order("ZZ Two Need One")[0]["id"]; u2 = lines(o2)[0]["uid"]
    txt = " ".join((await K.evaluate("u => document.querySelector(`.nline[data-line=\"${u}\"]`).innerText", u2)).split()); print("   2 wanted, 1 on shelf, the line reads:", txt, "|", await line_class(K, u2), "| api:", api_alloc(o2, MUSH))
    await go_tab(K, "print"); await view(K, "needs"); n = await K.evaluate("u => [...document.querySelectorAll('#pqHost select[data-act=\"pick\"]')].filter(s => s.dataset.piece.startsWith(u)).map(s => s.dataset.piece.slice(36))", u2)
    rows = await K.evaluate("u => [...document.querySelectorAll('#pqHost select[data-act=\"pick\"]')].filter(s => s.dataset.piece.startsWith(u)).map(s => { const r = s.closest('tr, li, .prow, .row, div'); return s.dataset.piece.slice(36) + ' => ' + r.innerText.replace(/\\s+/g, ' ').slice(0, 170); })", u2); [print("   needs row:", x) for x in rows]
    print("   Needs printing header:", " ".join((await K.evaluate("(document.querySelector('#pqHost [data-act=\"hideShelf\"]')||{parentElement:{innerText:'(no hide box)'}}).parentElement.innerText")).split())[:120])
    # G4 Printing… from Bin View
    await go_tab(K, "bins"); o4 = await new_order(K, "ZZ Queue From Bin", (("Alien Figure", None, "GITD Green"),)); u4 = lines(o4)[0]["uid"]; pr = free_printer()
    await menu(K, u4, "[data-queue]"); await asyncio.sleep(0.5); await K.select_option(".obmodal #qPrinter", pr); await press(K, ".obmodal-card button:not([data-go]):not([data-close])"); await settle(K); await asyncio.sleep(0.6)
    lane, b = batch_of(u4); R.check("G4 Printing… from Bin View puts the piece on the chosen printer and the line reads Printing", b and lane == pr and S(o4)[:2] == ("printing", "plan"), (lane, b and b["state"], S(o4)))
    if b:
        await press(L, "#refreshBtn"); await settle(L); await view(L, "queues")
        for act in ("finishPrinting", "finalize"): await batch_act(L, act, b["id"])
        R.check("G4 Kelly finishes and finalizes it in the Print Plan: the line is Done", S(o4)[:2] == ("printed", "plan"), S(o4))
        await asyncio.sleep(0.5); await press(K, "#refreshBtn"); await settle(K)
        # G5 set it back to Needs printing, then queue it again
        await menu(K, u4, '[data-ls="print"]'); R.check("G5 a Done line set back to Needs printing is saved as a person's choice", S(o4)[:2] == ("print", "bin"), S(o4))
        await press(L, "#refreshBtn"); await settle(L); ok = await assign(L, u4, free_printer()); lane, b5 = batch_of(u4)
        R.check("G5 ...and it can go on a printer again straight away", ok and b5 and b5["state"] == "queued", (ok, lane, b5 and b5["state"], await toast(L)))
        # G8 send it back from the queue
        if b5:
            await view(L, "queues"); await press(L, f'#pqHost [data-act="removeItem"][data-uid="{u4}"]'); await settle(L); await asyncio.sleep(0.5); lane, b6 = batch_of(u4)
            R.check("G8 sent back from the queue: off the printer, and the line still says Needs printing", (b6 is None or b6["state"] == "done") and S(o4)[:2] == ("print", "bin"), (b6 and b6["state"], S(o4)))
    # G6 a person's Needs printing stays while a stock piece of the same item prints
    o6 = await new_order(K, "ZZ Needs Sticks", (("Cosmic Space Rock", "Small", "Ice Blue"),)); u6 = lines(o6)[0]["uid"]; ICE = "Cosmic Space Rock (Small, Ice Blue)"; print("   ice blue rock stock:", inv(ICE), "| new line:", S(o6), await line_class(K, u6))
    await menu(K, u6, '[data-ls="print"]'); want = S(o6)
    await press(L, "#refreshBtn"); await settle(L); await view(L, "restock"); g = inv_id(ICE); has = await L.locator(f'#pqHost select[data-act="restockAdd"][data-group="{g}"]').count()
    if has:
        pr6 = free_printer(); await L.locator(f'#pqHost select[data-act="restockAdd"][data-group="{g}"]').select_option(pr6); await settle(L); await asyncio.sleep(0.4)
        sb = next(x for x in reversed(plan()["lanes"][pr6]) if x["state"] == "queued"); await view(L, "queues"); await batch_act(L, "startBatch", sb["id"])
        R.check("G6 a stock piece of the same item starts printing: the line a person set to Needs printing has not moved", S(o6) == want and S(o6)[:2] == ("print", "bin"), (S(o6), want))
        await asyncio.sleep(21); await settle(K); await settle(L)
        R.check("G6 ...and still has not after both screens refresh on their own", S(o6) == want and "s-print" in (await line_class(K, u6) or ""), (S(o6), await line_class(K, u6)))
        for act in ("finishPrinting", "finalize"): await batch_act(L, act, sb["id"])
        print("   after the stock piece is finalized: shelf", inv(ICE), "| line:", S(o6), "| api:", api_alloc(o6, ICE))
        await press(K, "#refreshBtn"); await settle(K); print("   the line now reads:", " ".join((await K.evaluate("u => document.querySelector(`.nline[data-line=\"${u}\"]`).innerText", u6)).split()), "|", await line_class(K, u6))
        R.check("G6 after that stock piece lands on the shelf the line still says Needs printing (a person said print this one)", S(o6)[:2] == ("print", "bin"), S(o6))
    else: print("   G6 skipped: item not offered in Restock")
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3], "L:", L.log["errors"][:3], L.log["console"][:3]); R.done("G"); await rig.stop()
asyncio.run(main())
