# Done is stock, and only packing takes it out (Frankie, Dec 4).
import asyncio
from flows import *
R = Report(); ALIEN = "Alien Figure (Small, GITD Green)"; SNOW = "Snow Window Ledge (Small)"
ONE_M = (("Mushroom Hide", None, "Cherry"),); ONE_A = (("Alien Figure", None, "GITD Green"),); ONE_S = (("Snow Window Ledge", None, None),)
def S(oid, i=0): l = lines(oid)[i]; return (l["ps"], l["src"], l["packed"])
def age(uid): q("update hq.order_lines set print_at = now() - interval '11 minutes' where uid = %s", (uid,))
async def shown(p, name):
    await go_tab(p, "inventory"); await p.fill("#invHost #q", name.split(" (")[0]); await asyncio.sleep(0.6)
    r = await p.evaluate("i => { const t = document.querySelector(`#invHost [data-v=\"${i}\"]`); if (!t) return null; const b = t.querySelector('.inbin'); return [t.querySelector('.tn').textContent.trim(), b ? b.textContent : '']; }", inv_id(name)); await go_tab(p, "bins"); return r
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); L = await rig.page("Kelly", tab="print")
    # by hand
    a = await new_order(K, "ZZ Hand", ONE_S); ua = lines(a)[0]["uid"]; s0 = stock(SNOW)
    await menu(K, ua, '[data-ls="printed"]'); R.check("N1 Done by hand: the item's stock number goes up by one, shown as in a bin", await shown(K, SNOW) == [str(s0 + 1), "1 in bins"] and stock(SNOW) == s0, (await shown(K, SNOW), stock(SNOW)))
    await menu(K, ua, '[data-ls="print"]'); R.check("N1 taken straight back (a slip): stock is as it was", await shown(K, SNOW) == [str(s0), ""] and stock(SNOW) == s0, (await shown(K, SNOW), stock(SNOW)))
    await menu(K, ua, '[data-ls="printed"]'); age(ua); await menu(K, ua, '[data-ls="print"]')
    R.check("N2 Done, then set back later by a person: the piece stays in stock, now on the shelf", stock(SNOW) == s0 + 1 and await shown(K, SNOW) == [str(s0 + 1), ""] and S(a)[:2] == ("print", "bin"), (stock(SNOW), await shown(K, SNOW), S(a)))
    # by the plan
    b = await new_order(K, "ZZ Plan", ONE_M); ub = lines(b)[0]["uid"]; m0 = stock(MUSH)
    await press(L, "#refreshBtn"); await settle(L); await assign(L, ub, free_printer()); _, bt = batch_of(ub); await view(L, "queues")
    for act in ("startBatch", "finishPrinting", "finalize"): await batch_act(L, act, bt["id"])
    await press(L, "#undoBtn"); await settle(L); await asyncio.sleep(0.4); await press(L, "#undoBtn"); await settle(L); await asyncio.sleep(0.4)
    R.check("N3 Undo in the Print Plan back to printing: the print is not finished, so nothing went to stock", S(b)[0] == "printing" and stock(MUSH) == m0 and q1("select count(*) from hq.inventory_movements where reason like 'Left a bin%%' and ref = %s", (b,)) == 0, (S(b), stock(MUSH)))
    await batch_act(L, "finishPrinting", bt["id"]); await batch_act(L, "finalize", bt["id"]); await press(K, "#refreshBtn"); await settle(K)
    R.check("N3 printed and finalized for the order: stock up by one, in a bin", S(b)[0] == "printed" and await shown(K, MUSH) == [str(m0 + 1), "1 in bins"] and stock(MUSH) == m0, (S(b), await shown(K, MUSH)))
    await tick(K, ub); R.check("N4 packed: it leaves stock, and the shelf count never moved", S(b)[2] and stock(MUSH) == m0 and await shown(K, MUSH) == [str(m0), ""], (S(b), stock(MUSH), await shown(K, MUSH)))
    await tick(K, ub); R.check("N4 unticked: it is back in the bin and back in stock", (not S(b)[2]) and await shown(K, MUSH) == [str(m0 + 1), "1 in bins"] and stock(MUSH) == m0, (S(b), await shown(K, MUSH)))
    await menu(K, ub, '[data-ls="print"]'); R.check("N5 a piece the plan finalized, set back by a person: it stays in stock on the shelf", stock(MUSH) == m0 + 1 and await shown(K, MUSH) == [str(m0 + 1), ""], (stock(MUSH), await shown(K, MUSH)))
    # take
    c = await new_order(K, "ZZ Giver", ONE_A, days=6); d = await new_order(K, "ZZ Taker", ONE_A, days=1); uc, ud = lines(c)[0]["uid"], lines(d)[0]["uid"]; a0 = stock(ALIEN)
    await menu(K, uc, '[data-ls="printed"]'); age(uc); await menu(K, ud, "[data-take]"); await asyncio.sleep(0.6); await press(K, ".obmodal [data-pick]"); await settle(K); await asyncio.sleep(0.4)
    R.check("N6 Take from another order: the piece changes bins, stock does not change", S(d)[0] == "printed" and S(c)[0] != "printed" and stock(ALIEN) == a0 and await shown(K, ALIEN) == [str(a0 + 1), "1 in bins"], (S(c), S(d), stock(ALIEN), await shown(K, ALIEN)))
    # form saves
    await press(K, f'.ncard[data-ob="{d}"] [data-obedit]'); await asyncio.sleep(0.8); await K.fill('[data-f="order_number"]', "T-9"); await save_form(K)
    R.check("N7 saving the order form with the Done line untouched moves nothing", S(d)[0] == "printed" and stock(ALIEN) == a0 and q1("select order_number from hq.orders where id=%s", (d,)) == "T-9", (S(d), stock(ALIEN)))
    age(ud); await press(K, f'.ncard[data-ob="{d}"] [data-obedit]'); await asyncio.sleep(0.8); await add_item(K, "Bowl Feeder", None, "White"); await press(K, '#odHost [data-del="0"]'); await asyncio.sleep(0.4)
    if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]'); await asyncio.sleep(0.3)
    await save_form(K); R.check("N8 the Done line is removed from the order: its piece goes to the shelf", not any((x["item"] or "").startswith("Alien") for x in lines(d)) and stock(ALIEN) == a0 + 1, ([x["item"] for x in lines(d)], stock(ALIEN)))
    # delete the whole order
    e = await new_order(K, "ZZ Deleted", ONE_M); ue = lines(e)[0]["uid"]; m1 = stock(MUSH); print("   new order's mushroom line:", S(e), await line_class(K, ue))
    if "s-shelf" in (await line_class(K, ue) or ""): await menu(K, ue, '[data-ls=""]') if False else None
    q("update hq.order_lines set print_state = 'printed', print_src = 'bin', print_at = now() where uid = %s", (ue,)); await press(K, "#refreshBtn"); await settle(K)
    await press(K, f'.ncard[data-ob="{e}"] [data-obedit]'); await asyncio.sleep(0.8); await press(K, '#odHost [data-act="delete"]'); await asyncio.sleep(0.4)
    if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]')
    await settle(K); await asyncio.sleep(0.5)
    R.check("N9 an order deleted with a Done piece in its bin: the piece goes to the shelf", order("ZZ Deleted")[0]["deleted_at"] is not None and stock(MUSH) == m1 + 1, (order("ZZ Deleted")[0]["deleted_at"], m1, stock(MUSH)))
    print("movements written:", q("select reason, qty_change from hq.inventory_movements where reason like 'Left a bin%%' order by id"))
    bad, _ = await screen_vs_db(K); R.check("N the board matches the database", not bad, bad[:4]); R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3], "L:", L.log["errors"][:3], L.log["console"][:3]); R.done("N"); await rig.stop()
asyncio.run(main())
