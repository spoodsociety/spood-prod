import asyncio, json, re
from flows import *
R = Report()
def live(pr=None): return [(k, b) for k, bs in plan()["lanes"].items() for b in bs if b["state"] != "done" and (pr is None or k == str(pr))]
def queued(pr=None): return [(k, b) for k, b in live(pr) if b["state"] == "queued"]
def ver(): return q1("select version from hq.app_state where key='printplan2/main'")
def ps(uid): r = q("select print_state ps, print_src src from hq.order_lines where uid::text = %s", (uid,))[0]; return (r["ps"], r["src"])
def pcs(b): return sorted(i["pieceId"] for i in b["items"] if i.get("pieceId"))
add = lambda u: f'#pqHost #orders .pq-add:not(.all)[data-act="add"][data-ids="{u}"]'; tick = lambda u: f'#pqHost #orders .pq-add.on:not(.all)[data-ids="{u}"]'
async def box(p, sel):
    await p.locator(sel).evaluate("e => e.scrollIntoView({block:'center'})"); await asyncio.sleep(0.15); return await p.locator(sel).bounding_box()
async def tap(p, sel, hold=0.05):
    # a press where the control already is: no scrolling in between, the way a second quick tap lands
    b = await p.locator(sel).first.bounding_box(); await p.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2); await p.mouse.down(); await asyncio.sleep(hold); await p.mouse.up()
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    o1 = await new_order(K, "ZZ Dock One"); U = {l["item"]: l["uid"] for l in lines(o1)}; a, c, w = U[MUSH], U[ROCK], U[BOWL]
    o2 = await new_order(K, "ZZ Dock Two", items=(("Mushroom Hide", None, "Cherry"), ("Cosmic Space Rock", "Small", None), ("Bowl Feeder", None, None))); V = {l["item"]: l["uid"] for l in lines(o2)}; a2, c2, w2 = V[MUSH], V[ROCK], V[BOWL]
    await go_tab(K, "print"); await view(K, "needs"); frees = [k for k, bs in sorted(plan()["lanes"].items()) if not any(b["state"] in ("printing", "review", "queued") for b in bs)]; X, Y = frees[0], frees[1]; print("printers:", X, Y)
    R.check("S0 the made-up pieces are listed with an add button and no printer dropdown", all([await K.locator(add(u)).count() == 1 for u in (a, c, w, a2, c2, w2)]) and await K.locator('#pqHost select[data-act="pick"]').count() == 0)

    v0 = ver(); await press(K, add(a)); await saved(K)
    R.check("S1 a + with no printer picked saves nothing and the dock asks for a printer", ver() == v0 and await K.evaluate("document.querySelector('#dock').classList.contains('flash')") and not queued())

    await press(K, f'#dock .dp[data-printer="{X}"]'); await asyncio.sleep(0.7); b0 = await box(K, add(a)); await tap(K, add(a)); await saved(K); lane, b = batch_of(a)
    R.check("S2 pick a printer, +: the piece is in a queued batch on that printer in the database", b and lane == X and b["state"] == "queued" and pcs(b) == [a], (lane, b and b["state"]))
    b1 = await K.locator(tick(a)).bounding_box() if await K.locator(tick(a)).count() else None
    R.check("S2 the piece stays listed, ticked with its printer, and the button is where it was", b1 and (await K.locator(tick(a)).inner_text()).strip() == f"✓ P{X}" and all(abs(b0[k] - b1[k]) < 1.5 for k in ("x", "y", "width", "height")), (b0, b1))
    R.check("S2 a queued piece leaves its line as it was", ps(a) == ("", None), ps(a)); bid = b["id"]

    await box(K, add(c)); await tap(K, add(c)); await asyncio.sleep(0.12); await tap(K, f'#pqHost #orders .pq-add:not(.all)[data-ids="{c}"]'); await saved(K); _, b = batch_by_id(bid)
    R.check("S3 a double tap on + adds the piece once and leaves it added", b and pcs(b) == sorted([a, c]) and await K.locator(tick(c)).count() == 1, b and pcs(b))
    await asyncio.sleep(0.7); await tap(K, tick(c)); await saved(K); _, b = batch_by_id(bid)
    R.check("S4 a tap on the tick takes the piece back off; it is listed with + again", b and pcs(b) == [a] and await K.locator(add(c)).count() == 1, b and pcs(b))

    for u in (c, w, a2): await press(K, add(u), hold=0.03)
    await saved(K); _, b = batch_by_id(bid)
    R.check("S5 three adds in a row with no wait all land on the same plate", b and pcs(b) == sorted([a, c, w, a2]) and len(queued()) == 1, (b and pcs(b), len(queued())))

    await press(K, '#dock .dsum'); await asyncio.sleep(0.3); rows = await K.evaluate("[...document.querySelectorAll('#dock .dr')].map(r => r.querySelector('.dn').innerText.replace(/\\n/g, ' | ') + ' = ' + r.querySelector('input').value)"); print("   plate:", rows)
    R.check("S6 the plate lists one row per item with its count", len(rows) == 3 and any(r.endswith("= 2") for r in rows), rows)
    await K.click("#dFind"); await K.keyboard.type("space rock grey", delay=12); await asyncio.sleep(0.4); found = await K.evaluate("[...document.querySelectorAll('#dFound .df')].map(x => x.innerText.replace(/\\n/g,' | '))"); print("   found:", found)
    hit = next((i for i, t in enumerate(found) if t.startswith("Cosmic Space Rock · Small Space Grey")), len(found) - 1)  # the search also lists the Space Rock Wraps since Dec 12: pick the rock by name, not by place
    need = int(re.search(r"(\d+) to print", found[hit]).group(1)) if found and "to print" in found[hit] else 0; rocks = lambda: [i for i in batch_by_id(bid)[1]["items"] if i["spec"]["name"] == "Cosmic Space Rock"]; orders = lambda: [i for i in rocks() if i.get("pieceId")]; n0, o0 = len(rocks()), len(orders())
    await press(K, f'#dFound .df:nth-child({hit + 1})'); await saved(K); new = rocks()[-1]
    R.check("S6 search: a tap adds one print of that item; it goes to an open order when one still needs it, otherwise to stock on the Inventory row", found and "Cosmic Space Rock" in found[hit] and len(rocks()) == n0 + 1 and bool(new.get("pieceId")) == (need > 0) and new["spec"].get("inv") == inv_id(ROCK), (need, new.get("pieceId"), new["spec"]))
    await K.fill("#dFind", ""); await asyncio.sleep(0.3); left = max(0, need - 1); want = len(rocks()) + left + 2; o1n = len(orders())
    rk = '#dock .dq '; await K.fill(rk + 'input[aria-label="How many Cosmic Space Rock"]', str(want)); await K.keyboard.press("Tab"); await saved(K)
    R.check("S6 a typed count fills the open orders first, then stock", len(rocks()) == want and len(orders()) == o1n + left, (want, len(rocks()), len(orders()), o1n, left)); o2n = len(orders())
    await press(K, rk + 'button[aria-label="One fewer Cosmic Space Rock"]'); await saved(K); await press(K, rk + 'button[aria-label="One fewer Cosmic Space Rock"]'); await saved(K)
    R.check("S6 minus takes stock pieces off before any order's piece", len(rocks()) == want - 2 and len(orders()) == o2n, (len(rocks()), len(orders()), o2n))
    await press(K, rk + 'button[aria-label="Remove Cosmic Space Rock"]'); await saved(K); _, b = batch_by_id(bid)
    R.check("S6 the cross takes the item off the plate; the others stay", pcs(b) == sorted([a, w, a2]), pcs(b))
    await press(K, '#dock .dsum'); await asyncio.sleep(0.3)

    await press(K, "#undoBtn"); await saved(K); _, b = batch_by_id(bid); R.check("S7 Undo puts the last change back", b and c in pcs(b) and any(i["spec"]["name"] == "Cosmic Space Rock" for i in b["items"]), b and pcs(b))
    await view(K, "compact"); await view(K, "needs"); R.check("S7 after a change of view the queued pieces are no longer listed", await K.locator(f'#pqHost #orders .pq-add:not(.all)[data-ids="{a}"]').count() == 0)

    # two people at once: Kelly's change lands while Kristen's adds are still on their way
    L = await rig.page("Kelly", tab="print"); await view(L, "needs"); await press(L, f'#dock .dp[data-printer="{Y}"]'); await asyncio.sleep(0.4)
    await press(K, '#dock [data-act="plateStart"]'); await saved(K); _, b = batch_by_id(bid)
    R.check("S8 Printing: the batch is printing, its lines read Printing, the dock lets go of the printer", b["state"] == "printing" and all(ps(u) == ("printing", "plan") for u in pcs(b)) and await K.evaluate("!document.querySelector('#dock .dp[aria-pressed=\"true\"]')"), (b["state"], [ps(u) for u in pcs(b)]))
    await go_tab(K, "bins"); o3 = await new_order(K, "ZZ Dock Three"); W = {l["item"]: l["uid"] for l in lines(o3)}; a3, c3, w3 = W[MUSH], W[ROCK], W[BOWL]
    await go_tab(K, "print"); await view(K, "needs"); await press(L, "#refreshBtn"); await settle(L); await asyncio.sleep(0.6)
    await K.evaluate("window.__delay = 2500"); await press(K, f'#dock .dp[data-printer="{X}"]'); await asyncio.sleep(0.7)
    if await K.locator('#dock [data-act="newPlate"]').count(): await press(K, '#dock [data-act="newPlate"]'); await asyncio.sleep(0.2)
    await press(K, add(a3), hold=0.03); await press(K, add(c3), hold=0.03); await press(L, add(w3)); await saved(L); await asyncio.sleep(4.5); await settle(K, 10); await asyncio.sleep(0.6); await K.evaluate("window.__delay = 120")
    qx, qy = queued(X), queued(Y); print("   X:", [(b["id"], pcs(b)) for _, b in qx], "Y:", [(b["id"], pcs(b)) for _, b in qy])
    R.check("S9 two people: Kristen's two pieces are together on one plate on her printer", len(qx) == 1 and pcs(qx[0][1]) == sorted([a3, c3]), [(b["id"], pcs(b)) for _, b in qx])
    R.check("S9 two people: Kelly's piece is on its own plate on hers, untouched", len(qy) == 1 and pcs(qy[0][1]) == [w3] and qy[0][1]["id"] != qx[0][1]["id"] if qx and qy else False, [(b["id"], pcs(b)) for _, b in qy])
    R.check("S9 Kristen's screen shows both pieces ticked and two on the plate", await K.locator(tick(a3)).count() == 1 and await K.locator(tick(c3)).count() == 1 and "2 pieces" in await K.inner_text("#dock .dsum"), await K.inner_text("#dock .dsum"))
    await press(K, '#dock [data-act="plateStart"]'); await saved(K); qx2 = live(X)
    R.check("S9 Printing after that starts her plate", any(b["state"] == "printing" and pcs(b) == sorted([a3, c3]) for _, b in qx2), [(b["id"], b["state"]) for _, b in qx2])

    # Printer queues: add to a batch that is already printing, then finish and finalize as before
    await view(K, "queues"); bx = next(b for _, b in live(X) if pcs(b) == sorted([a3, c3]))
    R.check("S10 finished batches are behind History", await K.locator('#pqHost .batch.done').count() == 0 and await K.locator('#pqHost .lanehist').count() >= 1)
    await press(K, f'#pqHost [data-act="armBatch"][data-batch="{bx["id"]}"]'); await asyncio.sleep(0.4); await K.click("#dFind"); await K.keyboard.type("mushroom hide cherry", delay=12); await asyncio.sleep(0.4); await K.keyboard.press("Enter"); await saved(K); _, b = batch_by_id(bx["id"])
    R.check("S10 + Add on a printing batch, search, Enter: the print joins that batch", b["state"] == "printing" and len(b["items"]) == 3 and b["items"][-1]["spec"]["name"] == "Mushroom Hide", [(i.get("pieceId"), i["spec"]["name"]) for i in b["items"]])
    await press(K, '#dock [data-act="disarm"]'); await asyncio.sleep(0.3); m0 = stock(MUSH)
    for act, want in [("finishPrinting", "review"), ("finalize", "done")]:
        await batch_act(K, act, bx["id"]); _, b = batch_by_id(bx["id"]); R.check(f"S10 {act}: batch is {want}", b and b["state"] == want, b and b["state"])
    R.check("S10 the order lines are Done", ps(a3)[0] == "printed" and ps(c3)[0] == "printed", (ps(a3), ps(c3)))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("page errors:", K.log["errors"][:4], L.log["errors"][:4], K.log["console"][:4]); R.check("no page errors on either screen", not K.log["errors"] and not L.log["errors"], (K.log["errors"][:3], L.log["errors"][:3]))
    R.done("S"); await rig.stop()
asyncio.run(main())
