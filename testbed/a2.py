import asyncio
from flows import *
R = Report()
async def main():
    rig = await Rig().start(); print("freed for the test:", free_up(BOWL), free_up(ROCK)); p = await rig.page("Kristen")
    b0, r0, m0 = stock(BOWL), stock(ROCK), stock(MUSH)
    oid = await new_order(p, "ZZ Test Two"); U = {l["item"]: l["uid"] for l in lines(oid)}
    # pack two from the shelf, mark the printed one Done and pack it
    await tick(p, U[BOWL]); await tick(p, U[ROCK]); await menu(p, U[MUSH], '[data-ls="printed"]'); await tick(p, U[MUSH])
    L = lines(oid); R.check("B1 all three packed: two from the shelf, one from a print", [(l["packed"], l["pf"], l["st"]) for l in L] == [(True, "shelf", 1), (True, "shelf", 1), (True, "print", 0)], [(l["item"], l["packed"], l["pf"], l["st"]) for l in L])
    R.check("B1 shelf: bowl -1, rock -1, mushroom unchanged", (stock(BOWL), stock(ROCK), stock(MUSH)) == (b0 - 1, r0 - 1, m0), (stock(BOWL), stock(ROCK), stock(MUSH)))
    await set_status(p, oid, "Done")
    o = order("ZZ Test Two")[0]; R.check("B2 Mark Done: order is Done in the database", o["status"] == "Done", o)
    R.check("B2 Mark Done took nothing more from the shelf (already taken at the tick)", (stock(BOWL), stock(ROCK)) == (b0 - 1, r0 - 1), (stock(BOWL), stock(ROCK)))
    R.check("B2 the card left the board and Undo is offered", await p.locator(f'.ncard[data-ob="{oid}"]').count() == 0 and await p.locator(f'[data-undo="{oid}"]').count() == 1)
    await press(p, f'[data-undo="{oid}"]'); await settle(p); await asyncio.sleep(0.5)
    o = order("ZZ Test Two")[0]; L = lines(oid)
    R.check("B3 Undo: order is open again, lines still packed, shelf unchanged", o["status"] != "Done" and all(l["packed"] for l in L) and (stock(BOWL), stock(ROCK)) == (b0 - 1, r0 - 1), (o["status"], [(l["packed"], l["st"]) for l in L], stock(BOWL), stock(ROCK)))
    R.check("B3 the card is back on the board", await p.locator(f'.ncard[data-ob="{oid}"]').count() == 1)
    # untick the bowl, then Mark Done with it unpacked: Done takes what the unpacked line holds
    await tick(p, U[BOWL]); R.check("B4 untick puts the bowl back", stock(BOWL) == b0, stock(BOWL))
    await press(p, f'[data-stopen="{oid}"]'); await asyncio.sleep(0.3); locked = await p.evaluate("(() => { const b = document.querySelector('.nstatmenu [data-ost=\"Done\"]'); return b ? [b.disabled, b.textContent.trim()] : null; })()"); await p.keyboard.press("Escape"); await asyncio.sleep(0.2)
    R.check("B4 with one line unpacked, Done is locked and says how many are left", locked and locked[0] is True and "1" in locked[1], locked)
    await p.evaluate("document.body.click()"); await asyncio.sleep(0.3)
    # duplicate
    await press(p, f'.ncard[data-ob="{oid}"] [data-obdup]'); await asyncio.sleep(0.7); await fill_head(p, "ZZ Test Two Copy"); await save_form(p)
    c = order("ZZ Test Two Copy"); R.check("B5 Duplicate made a new order", len(c) == 1, await p.evaluate("(document.querySelector('#odHost')||{}).innerText?.slice(0,300)"))
    if c:
        L2 = lines(c[0]["id"]); R.check("B5 the copy has the same three items and no printing, packing or shelf state", [l["item"] for l in L2] == [ROCK, BOWL, MUSH] and all((l["ps"], l["packed"], l["st"]) == ("", False, 0) for l in L2) and not set(l["uid"] for l in L2) & set(U.values()), [(l["item"], l["ps"], l["packed"], l["st"]) for l in L2])
    R.check("B5 the original is untouched by the copy", [(l["packed"], l["st"]) for l in lines(oid)] == [(True, 1), (False, 0), (True, 0)], [(l["item"], l["packed"], l["st"]) for l in lines(oid)])
    # delete the original: the rock packed from the shelf goes back
    rk = stock(ROCK); await press(p, f'.ncard[data-ob="{oid}"] [data-obedit]'); await asyncio.sleep(0.7); await press(p, '#odHost [data-act="delete"]'); await asyncio.sleep(0.4)
    if await p.locator('.obmodal [data-yes]').count(): await press(p, '.obmodal [data-yes]')
    await settle(p); await asyncio.sleep(0.5); o = order("ZZ Test Two")[0]
    R.check("B6 Delete: order is marked deleted and gone from the board", o["deleted_at"] is not None and await p.locator(f'.ncard[data-ob="{oid}"]').count() == 0, o)
    R.check("B6 Delete: the rock it had packed from the shelf is back on the shelf", stock(ROCK) == rk + 1 == r0, (rk, stock(ROCK), r0))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("page errors:", p.log["errors"][:4], p.log["console"][:4]); R.done("B"); await rig.stop()
asyncio.run(main())
