import asyncio
from flows import *
R = Report(); WHITE = "Bowl Feeder (Small, White)"; ALIEN = "Alien Figure (Small, GITD Green)"
ONE_M = (("Mushroom Hide", None, "Cherry"),); ONE_A = (("Alien Figure", None, "GITD Green"),)
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    # F1 a shelf count saved in Inventory
    r = await set_count(K, MUSH, 1); print("count box:", r, "| panel:", " ".join((await K.evaluate("(document.querySelector('#invHost .panel, #invHost .vpanel, #invHost aside')||{innerText:''}).innerText")).split())[:160])
    R.check("F1 a count of 1 saved in Inventory is 1 in the database", stock(MUSH) == 1, stock(MUSH))
    mv = q("select m.kind, m.qty_change, m.counted, m.by_user from hq.inventory_movements m join hq.variants v on v.id = m.variant_id where v.inventory_name = %s order by m.id desc limit 1", (MUSH,)); print("   movement:", mv)
    # F3 the later order packs the only piece, then a sooner order arrives
    await go_tab(K, "bins"); a = await new_order(K, "ZZ Alloc Later", ONE_M, days=6); ua = lines(a)[0]["uid"]
    R.check("F3 the order gets the piece from the shelf (tick box shown)", "s-shelf" in (await line_class(K, ua) or "") and await K.locator(f'input.npack[data-pack="{ua}"]:not(:disabled)').count() == 1, (await line_class(K, ua), api_alloc(a, MUSH)))
    await tick(K, ua); b = await new_order(K, "ZZ Alloc Sooner", ONE_M, days=1); ub = lines(b)[0]["uid"]; la = lines(a)[0]
    R.check("F3 a sooner order arriving does not take back a piece already packed", la["packed"] and la["st"] == 1 and stock(MUSH) == 0 and "s-packed" in (await line_class(K, ua) or ""), (la, stock(MUSH)))
    R.check("F3 the sooner order shows Needs printing", "s-print" in (await line_class(K, ub) or ""), (await line_class(K, ub), api_alloc(b, MUSH)))
    # F2 a shelf piece stays with the order it was given to; a sooner order that arrives later is flagged (Dec 12)
    await set_count(K, ALIEN, 1); await go_tab(K, "bins"); c = await new_order(K, "ZZ Ship Day 6", ONE_A, days=6); uc = lines(c)[0]["uid"]; c1 = await line_class(K, uc)
    d = await new_order(K, "ZZ Ship Day 1", ONE_A, days=1); ud = lines(d)[0]["uid"]; await press(K, "#refreshBtn"); await settle(K)
    held = lambda u: K.evaluate("u => { const f = document.querySelector(`.nline[data-line=\"${u}\"] [data-held]`); return f ? f.textContent : '' }", u)
    R.check("F2 one piece on the shelf, two orders: the order that was given the piece keeps it when a sooner order arrives", "s-shelf" in (c1 or "") and "s-shelf" in (await line_class(K, uc) or "") and "s-print" in (await line_class(K, ud) or "") and q1("select shelf_held from hq.order_lines where uid = %s", (uc,)) == 1, (c1, await line_class(K, uc), await line_class(K, ud)))
    R.check("F2 the sooner order's line says who holds the piece, and the holder's line says nothing", await held(ud) == "On shelf for ZZ Ship Day 6" and await held(uc) == "", (await held(ud), await held(uc)))
    await menu(K, uc, '[data-ls="nostock"]'); await press(K, "#refreshBtn"); await settle(K)
    R.check("F2 Change to print on the holder frees the piece: the sooner order gets it and the flag goes", "s-shelf" in (await line_class(K, ud) or "") and "s-print" in (await line_class(K, uc) or "") and await held(ud) == "" and await held(uc) == "", (await line_class(K, ud), await line_class(K, uc), await held(ud)))
    await tick(K, ud); R.check("F2 packing it takes the last piece; the shelf is 0, not below", stock(ALIEN) == 0 and lines(d)[0]["packed"], (stock(ALIEN), lines(d)[0]))
    # F4 the panel is the counter only; Bin View's "Adjust inventory" lands on it (Dec 17)
    await menu(K, uc, '[data-invadj]'); await asyncio.sleep(0.8)
    pan = await K.evaluate("() => ({ open: !document.querySelector('#invHost #panel').hidden, count: !!document.querySelector('#invHost #pcount'), adjust: !!document.querySelector('#invHost #adjForm, #invHost [data-pmode]'), tab: document.querySelector('nav.tabs button[aria-current=\"page\"], nav.tabs button[aria-selected=\"true\"], nav.tabs button.on')?.dataset.tab || '', focus: document.activeElement && document.activeElement.id })")
    R.check("F4 Adjust inventory from a bin line opens that piece's counter, with no Adjust form or tab", pan["open"] and pan["count"] and not pan["adjust"] and pan["focus"] == "pcount" and await K.evaluate("document.querySelector('#invHost #panel h3').textContent") != "", str(pan))
    await press(K, "#invHost #close"); await asyncio.sleep(0.3)
    w0 = stock(WHITE); await open_tile(K, WHITE)
    R.check("F4 a tile opens the counter only", await K.locator("#invHost #pcount").count() == 1 and await K.locator("#invHost #adjForm, #invHost [data-pmode]").count() == 0)
    await press(K, '#invHost [data-pstep="-1"]'); await asyncio.sleep(0.2); await press(K, "#invHost #psave"); await settle(K); await asyncio.sleep(0.4)
    R.check("F4 one less on the counter, saved, takes one off the shelf", stock(WHITE) == w0 - 1, (w0, stock(WHITE)))
    # F5 a count typed while someone else packs one
    L = await rig.page("Kelly"); await go_tab(K, "bins"); e = await new_order(K, "ZZ Count Race", (("Bowl Feeder", None, "White"),)); ue = lines(e)[0]["uid"]; await press(L, "#refreshBtn"); await settle(L)
    w1 = stock(WHITE); await open_tile(K, WHITE)
    await K.fill("#invHost #pcount", str(w1 + 5)); await asyncio.sleep(0.3)
    await tick(L, ue); mid = stock(WHITE)
    await press(K, "#invHost #psave"); await settle(K); await asyncio.sleep(0.6); msg = (await toast(K)); end = stock(WHITE)
    print("   count race: before", w1, "| after Kelly packed one:", mid, "| Kristen typed", w1 + 5, "| ends at", end, "| toast:", msg, "| packed line:", lines(e)[0]["packed"], lines(e)[0]["st"])
    R.check("F5 a count typed before someone packed one: not saved over the newer number without saying so", (end == mid and len(msg) > 3) or end == w1 + 5 - 1, (w1, mid, end, msg))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3]); R.done("F"); await rig.stop()
asyncio.run(main())
