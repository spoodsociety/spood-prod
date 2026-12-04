import asyncio
from flows import *
R = Report()
async def main():
    rig = await Rig().start(); p = await rig.page("Kristen")
    m0 = stock(MUSH); oid = await new_order(p, "ZZ Test Plan"); U = {l["item"]: l["uid"] for l in lines(oid)}; u = U[MUSH]
    await p.click('nav.tabs button[data-tab="print"]'); await asyncio.sleep(0.8); await view(p, "needs")
    pr = free_printer(); print("free printer:", pr)
    sel = p.locator(f'#pqHost select[data-act="pick"][data-piece="{u}"]'); R.check("C1 the new order's mushroom is listed under Needs printing", await sel.count() == 1)
    await sel.evaluate("e => e.scrollIntoView({block:'center'})"); await sel.select_option(pr); await asyncio.sleep(0.4)
    await press(p, "#commitBtn"); await asyncio.sleep(0.5)
    await settle(p); await asyncio.sleep(0.5)
    lane, b = batch_of(u); l = line(oid, MUSH)
    R.check("C1 commit: the piece is in a queued batch on that printer in the database", b and lane == pr and b["state"] == "queued", (lane, b and b["state"]))
    print("line after commit:", (l["ps"], l["src"]))
    R.check("C1 commit: a queued piece leaves the line as it was until the printer starts", (l["ps"], l["src"]) == ("", None), (l["ps"], l["src"]))
    if not b: R.done("C"); await rig.stop(); return
    bid = b["id"]; await view(p, "queues")
    for act, want, lw in [("startBatch", "printing", ("printing", "plan")), ("finishPrinting", "review", None), ("finalize", "done", ("printed", "plan"))]:
        if await p.locator(f'#pqHost [data-act="{act}"][data-batch="{bid}"]').count() == 0:
            R.check(f"C2 {act} button is there", False, await p.evaluate("b => [...document.querySelectorAll(`#pqHost [data-batch=\"${b}\"]`)].map(x => x.dataset.act + ':' + x.textContent.trim().slice(0,20))", bid)); break
        await batch_act(p, act, bid); _, b = batch_of(u); l = line(oid, MUSH)
        if b is None: b = next((x for bs in plan()["lanes"].values() for x in bs if x["id"] == bid), None)
        R.check(f"C2 {act}: batch is '{want}' in the database", b and b["state"] == want, b and b["state"])
        print(f"   line after {act}:", (l["ps"], l["src"]), "| modal:", await p.evaluate("(document.querySelector('.obmodal')||{innerText:''}).innerText.slice(0,120)"))
        if lw: R.check(f"C2 {act}: the order line is {lw}", (l["ps"], l["src"]) == lw, (l["ps"], l["src"]))
    R.check("C2 a piece printed for an order does not raise the shelf count", stock(MUSH) == m0, (m0, stock(MUSH)))
    await p.click('nav.tabs button[data-tab="bins"]'); await asyncio.sleep(0.6)
    cls = await line_class(p, u); R.check("C3 Bin View shows the line Done with a tick box", "s-done" in (cls or "") and await p.locator(f'input.npack[data-pack="{u}"]:not(:disabled)').count() == 1, cls)
    await tick(p, u); l = line(oid, MUSH)
    R.check("C3 tick: packed from a print, shelf untouched", (l["packed"], l["pf"], l["st"]) == (True, "print", 0) and stock(MUSH) == m0, (l, stock(MUSH)))
    await press(p, "#refreshBtn"); await settle(p); await asyncio.sleep(21); await settle(p)
    l = line(oid, MUSH); cls = await line_class(p, u)
    R.check("C3 after the 20 second refresh the line is still packed and Done, on screen and in the database", l["packed"] and l["ps"] == "printed" and "s-packed" in (cls or ""), (l["ps"], l["packed"], cls))
    lane, b = batch_of(u); print("batch now:", lane, b and b["state"])
    print("page errors:", p.log["errors"][:4], p.log["console"][:4], "toast:", await toast(p)); R.done("C"); await rig.stop()
asyncio.run(main())
