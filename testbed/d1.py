import asyncio
from flows import *
R = Report()
def st(oid): return [(l["item"].split(" (")[0], l["ps"], l["packed"], l["pf"], l["st"]) for l in lines(oid)]
async def open_form(p, oid):
    await press(p, f'.ncard[data-ob="{oid}"] [data-obedit]'); await asyncio.sleep(0.8)
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    b0, r0 = stock(BOWL), stock(ROCK)
    oid = await new_order(K, "ZZ Test Edit"); U = {l["item"]: l["uid"] for l in lines(oid)}
    await tick(K, U[BOWL]); await menu(K, U[MUSH], '[data-ls="printed"]')
    base = st(oid); print("base:", base)
    # G1 edit a header field through the form
    await open_form(K, oid); await K.fill('[data-f="order_number"]', "T-1001"); await save_form(K)
    R.check("G1 form save of a header field keeps every line's state and the shelf", st(oid) == base and stock(BOWL) == b0 - 1 and q1("select order_number from hq.orders where id=%s", (oid,)) == "T-1001", (st(oid), stock(BOWL), await K.evaluate("(document.querySelector('#odHost')||{innerText:''}).innerText.slice(0,300)")))
    # G2 add an item through the form
    await open_form(K, oid); await add_item(K, "Moon Hide", size="Small", color="White Silk"); await save_form(K)
    s2 = st(oid); R.check("G2 adding an item keeps the other lines' states", s2[:3] == base and len(s2) == 4 and s2[3][1:] == ("", False, None, 0), s2)
    # G3 change a quantity on an untouched line
    await open_form(K, oid); await K.fill('#odHost input[data-l="0"][data-lf="qty"]', "2"); await K.keyboard.press("Tab"); await asyncio.sleep(0.3); await save_form(K)
    s3 = st(oid); R.check("G3 changing a quantity keeps the other lines' states", s3[1:3] == base[1:3] and q1("select qty from hq.order_lines where uid=%s", (U[ROCK],)) == 2, (s3, q("select qty, uid::text from hq.order_lines where order_id=%s order by line_no", (oid,))))
    # G4 remove the line that was packed from the shelf: the piece goes back
    await open_form(K, oid); await press(K, '#odHost [data-del="1"]'); await asyncio.sleep(0.4)
    if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]'); await asyncio.sleep(0.3)
    await save_form(K); s4 = st(oid)
    R.check("G4 removing a line packed from the shelf puts the piece back", len(s4) == 3 and stock(BOWL) == b0 and not any(x[0].startswith("Bowl") for x in s4), (s4, stock(BOWL), b0))
    R.check("G4 the Done mark on the mushroom survived all four form saves", any(x[0].startswith("Mushroom") and x[1] == "printed" for x in s4), s4)
    # ---- two people
    oid2 = await new_order(K, "ZZ Test Pair"); V = {l["item"]: l["uid"] for l in lines(oid2)}
    L = await rig.page("Kelly")          # Kelly's screen is loaded now and will be out of date
    await L.evaluate("window.__noRefresh = true")
    await open_form(L, oid2)             # Kelly opens the form first
    await tick(K, V[ROCK]); await menu(K, V[MUSH], '[data-ls="printed"]')   # Kristen works the order
    k = st(oid2); print("after Kristen:", k)
    await L.fill('[data-f="order_number"]', "T-2002"); await save_form(L)
    msg = await L.evaluate("(document.querySelector('#odHost')||{innerText:''}).innerText.slice(0,400)"); tl = await toast(L)
    after = st(oid2); saved = q1("select order_number from hq.orders where id=%s", (oid2,)) == "T-2002"
    print("Kelly's save: saved =", saved, "| toast:", tl, "| form says:", " ".join(msg.split())[:200])
    R.check("D3 Kelly saves a form opened before Kristen's marks: Kristen's packed and Done marks are still in the database", after == k, (after, k))
    R.check("D3 ...and Kelly either saved her change or was told plainly why not", saved or "changed" in (tl + msg).lower() or "reopen" in (tl + msg).lower(), (saved, tl, msg[:200]))
    await L.keyboard.press("Escape"); await asyncio.sleep(0.3)
    if await L.locator('#odHost [data-act="cancel"]').count(): await press(L, '#odHost [data-act="cancel"]'); await asyncio.sleep(0.4)
    if await L.locator('.obmodal [data-yes]').count(): await press(L, '.obmodal [data-yes]'); await asyncio.sleep(0.3)
    # D4 a third order: Kelly's board is out of date, Kristen ticks, Kelly changes the order status from her board
    oid3 = await new_order(K, "ZZ Test Status"); W = {l["item"]: l["uid"] for l in lines(oid3)}
    await press(L, "#refreshBtn"); await settle(L); await asyncio.sleep(0.5)       # Kelly sees the new order, nothing packed
    await tick(K, W[ROCK]); await tick(K, W[BOWL]); await menu(K, W[MUSH], '[data-ls="print"]'); k3 = st(oid3)
    seen = await line_class(L, W[ROCK]); await set_status(L, oid3, "Packing"); a3 = st(oid3)
    print("Kelly saw the rock as:", seen, "| status now:", q1("select status from hq.orders where id=%s", (oid3,)), "| toast:", await toast(L))
    R.check("D4 Kelly changes the status from an out-of-date board: Kristen's two ticks and her Needs printing are still in the database", a3 == k3, (a3, k3))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3], "L:", L.log["errors"][:3], L.log["console"][:3]); R.done("D/G"); await rig.stop()
asyncio.run(main())
