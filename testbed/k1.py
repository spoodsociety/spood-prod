# Done means in the order's bin: it shows as stock in bins, it stays until packed, and a stock print never fakes it.
import asyncio
from flows import *
R = Report(); ALIEN = "Alien Figure (Small, GITD Green)"; SNOW = "Snow Window Ledge (Small)"
def S(oid, i=0): l = lines(oid)[i]; return (l["ps"], l["src"], l["packed"], l["pf"], l["st"])
async def bins_shown(p, name):
    await go_tab(p, "inventory"); await p.fill("#invHost #q", name.split(" (")[0]); await asyncio.sleep(0.6)
    return await p.evaluate("i => { const t = document.querySelector(`#invHost [data-v=\"${i}\"]`); if (!t) return 'no tile'; const b = t.querySelector('.inbin'); return (b ? b.textContent : 'none') + ' | number ' + t.querySelector('.tn').textContent; }", inv_id(name))
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); L = await rig.page("Kelly", tab="print")
    # K2 a piece printed for an order sits in its bin as stock, and stays there
    a = await new_order(K, "ZZ Bin", (("Mushroom Hide", None, "Cherry"),), days=5); ua = lines(a)[0]["uid"]
    await press(L, "#refreshBtn"); await settle(L); await assign(L, ua, free_printer()); _, b = batch_of(ua); await view(L, "queues")
    for act in ("startBatch", "finishPrinting", "finalize"): await batch_act(L, act, b["id"])
    R.check("K2 printed and finalized for the order: its line is Done", S(a)[:2] == ("printed", "plan"), S(a))
    await press(K, "#refreshBtn"); await settle(K); shown = await bins_shown(K, MUSH)
    R.check("K2 Inventory counts that piece as stock (1), marked as in a bin, and the shelf count is unchanged", shown.startswith("1 in bins") and shown.endswith("number 1") and stock(MUSH) == 0, shown)
    await go_tab(K, "bins"); c = await new_order(K, "ZZ Bin Sooner", (("Mushroom Hide", None, "Cherry"),), days=0); uc = lines(c)[0]["uid"]
    R.check("K2 a sooner order for the same item arrives: the piece stays with the order it was printed for", S(a)[:2] == ("printed", "plan") and S(c)[0] == "" and "s-print" in (await line_class(K, uc) or ""), (S(a), S(c), await line_class(K, uc)))
    await set_count(K, MUSH, 2); await go_tab(K, "bins")   # the count box takes shelf plus pieces in bins since Dec 9: 1 on the shelf + 1 in a bin; await press(K, "#refreshBtn"); await settle(K)
    R.check("K2 a shelf piece is counted in: it goes to the sooner order, and the bin piece is still Done where it was", S(a)[:2] == ("printed", "plan") and "s-shelf" in (await line_class(K, uc) or ""), (S(a), await line_class(K, uc)))
    shown = await bins_shown(K, MUSH); R.check("K2 Inventory now reads 2 in stock, 1 of them in a bin", shown.startswith("1 in bins") and shown.endswith("number 2"), shown)
    await go_tab(K, "bins"); await tick(K, ua); R.check("K2 packed: it leaves the bin, the shelf count does not move", S(a)[2:] == (True, "print", 0) and stock(MUSH) == 1, (S(a), stock(MUSH)))
    shown = await bins_shown(K, MUSH); R.check("K2 Inventory shows nothing in bins for it after packing", shown.startswith("none"), shown)
    # K3 Done by hand in Bin View counts the same way
    # (the copy of live can hold shelf pieces and real Done pieces of this item: empty its shelf first, and count from what is already in bins)
    nb = lambda shown: 0 if shown.startswith("none") else int(shown.split(" ")[0])
    before = await bins_shown(K, SNOW); await set_count(K, SNOW, nb(before)); R.check("K3 set-up: the item's shelf is empty", stock(SNOW) == 0, (before, stock(SNOW)))
    await go_tab(K, "bins"); d = await new_order(K, "ZZ By Hand", (("Snow Window Ledge", None, None),), days=4); ud = lines(d)[0]["uid"]
    if lines(d)[0]["item"] == SNOW:
        await menu(K, ud, '[data-ls="printed"]'); shown = await bins_shown(K, SNOW); R.check("K3 marked Done by hand: Inventory shows one more in bins", nb(shown) == nb(before) + 1 and lines(d)[0]["ps"] == "printed", (before, shown, lines(d)[0]["ps"]))
        await go_tab(K, "bins"); await menu(K, ud, '[data-ls="print"]'); shown = await bins_shown(K, SNOW); R.check("K3 set back to Needs printing by a person: no longer shown in a bin", nb(shown) == nb(before) and lines(d)[0]["ps"] in ("print", "nostock"), (before, shown, lines(d)[0]["ps"]))
    else: print("K3 skipped: item not matched", lines(d)[0])
    # K1 a stock print never makes a waiting order read Done
    await go_tab(K, "bins"); e = await new_order(K, "ZZ Waits", (("Alien Figure", None, "GITD Green"),), days=5); ue = lines(e)[0]["uid"]; g = inv_id(ALIEN)
    await press(L, "#refreshBtn"); await settle(L); await view(L, "restock"); sel = L.locator(f'#pqHost select[data-act="restockAdd"][data-group="{g}"]')
    if await sel.count():
        pr = free_printer(); await sel.select_option(pr); await settle(L); await asyncio.sleep(0.4); sb = next(x for x in reversed(plan()["lanes"][pr]) if x["state"] == "queued"); await view(L, "queues")
        await batch_act(L, "startBatch", sb["id"]); R.check("K1 a stock piece of the item starts printing: the waiting line reads Printing", S(e)[:2] == ("printing", "plan"), S(e))
        await batch_act(L, "finishPrinting", sb["id"]); R.check("K1 the stock piece is printed and waiting for review: the line still reads Printing, not Done", S(e)[:2] == ("printing", "plan"), S(e))
        f = await new_order(K, "ZZ Waits Sooner", (("Alien Figure", None, "GITD Green"),), days=0) if not await go_tab(K, "bins") else None; uf = lines(f)[0]["uid"]
        await batch_act(L, "finalize", sb["id"]); await press(K, "#refreshBtn"); await settle(K)
        R.check("K1 finalized: the piece is on the shelf (1) and no line was ever Done without a piece of its own", stock(ALIEN) == 1 and S(e)[0] == "" and S(f)[0] == "", (stock(ALIEN), S(e), S(f)))
        R.check("K1 the shelf piece is offered to the order shipping soonest", "s-shelf" in (await line_class(K, uf) or "") and "s-print" in (await line_class(K, ue) or ""), (await line_class(K, uf), await line_class(K, ue)))
        await tick(K, uf); R.check("K1 ticked: packed from the shelf, shelf back to 0", S(f)[2:] == (True, "shelf", 1) and stock(ALIEN) == 0, (S(f), stock(ALIEN)))
    else: print("K1 skipped: item not offered in Restock")
    bad, _ = await screen_vs_db(K); R.check("K the board matches the database", not bad, bad[:4]); R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3], "L:", L.log["errors"][:3], L.log["console"][:3]); R.done("K"); await rig.stop()
asyncio.run(main())
