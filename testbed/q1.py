# Pieces follow the enclosure: opening an order sizes its floors, wraps and backgrounds for the order's enclosure, saved lines too.
# A packed line, a Done line and a size a person picked in the form are left alone and stay flagged.
import asyncio
from flows import *
R = Report(); BG = "Bigfoot Background Insert"; MAG = BG + " (Magnetic, Small)"; LAT = BG + " (Latch, Small)"
FLAGGED = """select l.uid::text uid, l.order_id oid, l.variant_id vid, v.product_id pid, v.color_scheme_id cs, l.print_state ps, l.packed,
                    (select count(*) from hq.app_state a, jsonb_path_query(a.value, '$.lanes.*[*]') b, jsonb_array_elements(b->'items') it
                      where a.key = 'printplan2/main' and b->>'state' <> 'done' and split_part(it->>'pieceId', '#', 1) = l.uid::text) queued
             from hq.order_lines l join hq.orders o on o.id = l.order_id join hq.variants v on v.id = l.variant_id
             where o.status <> 'Done' and o.deleted_at is null and hq.fit_check(l.order_id, l.variant_id) is not null"""
def now(uid): return (q("select v.inventory_name item, v.size_code size, l.print_state ps, l.print_src src, l.packed, hq.fit_check(l.order_id, l.variant_id) fit from hq.order_lines l join hq.variants v on v.id = l.variant_id where l.uid = %s", (uid,)) or [None])[0]
def in_plan(uid): return q("select b->>'state' st, it->'spec'->>'size' size from hq.app_state a, jsonb_path_query(a.value, '$.lanes.*[*]') b, jsonb_array_elements(b->'items') it where a.key = 'printplan2/main' and split_part(it->>'pieceId', '#', 1) = %s", (uid,))
async def head(p, cust, door, days=3):
    await press(p, "#binNew"); await asyncio.sleep(0.6); await fill_head(p, cust, days=days); await press(p, '#odHost [data-enc="small"]'); await asyncio.sleep(0.4)
    await press(p, f'#odHost [data-door="{door}"]'); await asyncio.sleep(0.4)
async def open_form(p, oid): await press(p, f'.ncard[data-ob="{oid}"] [data-obedit]'); await asyncio.sleep(0.9)
async def sizes(p): return await p.evaluate("[...document.querySelectorAll('#odHost select[data-lf=\"size_code\"]')].map(s => s.options[s.selectedIndex].textContent.trim())")
async def touch_save(p): await p.fill('[data-f="state"]', "ZZ"); await p.keyboard.press("Tab"); await asyncio.sleep(0.2); await save_form(p)
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); real = q(FLAGGED); stock0 = {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}
    print("real flagged lines:", [(r["ps"], r["packed"], r["queued"]) for r in real])
    # Q1 a saved latch-size piece on a magnetic order: made with the size picked by hand, which is kept in that form
    await head(K, "ZZ Follow", "magnetic"); await add_item(K, BG, size="Small"); await add_item(K, "Mushroom Hide", None, "Cherry"); await save_form(K); o = order("ZZ Follow")[-1]["id"]
    u = next(l["uid"] for l in lines(o) if (l["item"] or "").startswith(BG))
    R.check("Q1 a size picked by hand in the form is kept on save, and flagged", now(u)["item"] == LAT and "Magnetic" in (now(u)["fit"] or ""), now(u))
    await open_form(K, o); t = await toast(K); sz = await sizes(K)
    R.check("Q1 opening the order sizes the piece for the enclosure and says so", "Small Magnetic" in sz and "1 piece sized for the Magnetic enclosure" in t, (sz, t))
    await save_form(K); n = now(u)
    R.check("Q1 saved: the line is the magnetic piece, needs printing, no flag; the hide stays Small", n["item"] == MAG and n["fit"] is None and MUSH in [l["item"] for l in lines(o)] and "s-print " in ((await line_class(K, u) or "") + " "), (n, await line_class(K, u)))
    await open_form(K, o); t2 = await toast(K); await touch_save(K)
    R.check("Q1 opening it again changes nothing", now(u)["item"] == MAG and "sized for" not in t2, (now(u), t2))
    # Q2 a latch order is not touched
    await head(K, "ZZ Follow Latch", "standard"); await add_item(K, BG); await save_form(K); ol = order("ZZ Follow Latch")[-1]["id"]; ul = next(l["uid"] for l in lines(ol) if (l["item"] or "").startswith(BG))
    await open_form(K, ol); await touch_save(K); R.check("Q2 a piece on a latch order stays latch size", now(ul)["item"] == LAT and now(ul)["fit"] is None, now(ul))
    # Q3 Done and packed lines are left alone
    await head(K, "ZZ Follow Done", "magnetic"); await add_item(K, BG, size="Small"); await save_form(K); od = order("ZZ Follow Done")[-1]["id"]; ud = next(l["uid"] for l in lines(od) if (l["item"] or "").startswith(BG))
    await menu(K, ud, '[data-ls="nostock"]'); await menu(K, ud, '[data-ls="printed"]'); await settle(K); await open_form(K, od); td = await toast(K); await touch_save(K); n = now(ud)
    R.check("Q3 a Done line keeps its size and its Done, and stays flagged", n["item"] == LAT and n["ps"] == "printed" and "Magnetic" in (n["fit"] or "") and "sized for" not in td, (n, td))
    await tick(K, ud); await open_form(K, od); await touch_save(K); n = now(ud)
    R.check("Q3 a packed line keeps its size and stays packed", n["item"] == LAT and n["packed"], n)
    # Q5 a latch-size piece already on a printer for a magnetic order
    await head(K, "ZZ Follow Printing", "magnetic"); await add_item(K, BG, size="Small"); await save_form(K); op = order("ZZ Follow Printing")[-1]["id"]; up = next(l["uid"] for l in lines(op) if (l["item"] or "").startswith(BG))
    await menu(K, up, '[data-ls="nostock"]'); await go_tab(K, "print"); pr = free_printer(); ok = await assign(K, up, pr); lane, b = batch_of(up); await view(K, "queues"); await batch_act(K, "startBatch", b["id"]) if b else None
    R.check("Q5 set up: the latch-size piece is printing for the order", ok and now(up)["ps"] == "printing", (ok, now(up), b and b["state"]))
    await go_tab(K, "bins"); await open_form(K, op); await touch_save(K); n = now(up); pl = in_plan(up); lane2, b2 = batch_by_id(b["id"]) if b else (None, None)
    print("   printing case after:", n, "plan pieces for the line:", pl, "batch:", b2 and (b2["state"], [(i.get("pieceId"), i["spec"].get("size")) for i in b2["items"]]))
    R.check("Q5 the line is now the magnetic piece and no longer reads Printing", n["item"] == MAG and n["ps"] != "printing" and n["fit"] is None, n)
    R.check("Q5 the latch-size print is no longer tied to the line", not [p for p in pl if p["st"] != "done"], pl)
    st = [i for i in (b2 or {}).get("items", []) if not i.get("pieceId")]
    R.check("Q5 it stays on the printer as a stock print of the latch piece", b2 and b2["state"] == "printing" and len(st) == 1 and st[0]["spec"].get("size") == "Small" and st[0]["spec"].get("inv") == inv_id(LAT), b2 and b2["items"])
    await go_tab(K, "bins"); await press(K, "#refreshBtn"); await settle(K); R.check("Q5 Bin View shows the line as the magnetic piece, needing printing", "s-print " in ((await line_class(K, up) or "") + " "), await line_class(K, up))
    s0 = stock(LAT); await go_tab(K, "print"); await view(K, "queues"); await batch_act(K, "finishPrinting", b["id"]); await batch_act(K, "finalize", b["id"]); n = now(up)
    R.check("Q5 finalized: the latch piece goes on the latch shelf count, and the magnetic line is still to print", stock(LAT) == s0 + 1 and n["ps"] != "printed" and n["item"] == MAG, (s0, stock(LAT), n))
    ok2 = await assign(K, up, free_printer()); lane3, b3 = batch_of(up) if ok2 else (None, None); sp = next((i["spec"] for i in (b3 or {}).get("items", []) if i.get("pieceId") == up), {})
    R.check("Q5 the line can go on a printer again, as the magnetic piece", ok2 and sp.get("size") == "Small Magnetic", (ok2, sp))
    # Q6 a latch-size piece queued, not started
    await go_tab(K, "bins"); await head(K, "ZZ Follow Queued", "magnetic"); await add_item(K, BG, size="Small"); await save_form(K); oq = order("ZZ Follow Queued")[-1]["id"]; uq = next(l["uid"] for l in lines(oq) if (l["item"] or "").startswith(BG))
    await menu(K, uq, '[data-ls="nostock"]'); await go_tab(K, "print"); okq = await assign(K, uq, free_printer()); laneq, bq = batch_of(uq)
    R.check("Q6 set up: the latch-size piece is queued", okq and bq and bq["state"] == "queued", (okq, bq and bq["state"]))
    await go_tab(K, "bins"); await open_form(K, oq); await touch_save(K); n = now(uq)
    R.check("Q6 the line is the magnetic piece and the queued latch piece is off the queue", n["item"] == MAG and not in_plan(uq) and batch_by_id(bq["id"])[1] is None, (n, in_plan(uq)))
    await go_tab(K, "print"); await asyncio.sleep(1.5); okq2 = await assign(K, uq, free_printer()); R.check("Q6 it can be queued again in the magnetic size", okq2 and any(p["size"] == "Small Magnetic" for p in in_plan(uq)), (okq2, in_plan(uq)))
    logs = q("select data from hq.app_log where kind = 'plan_piece_released'"); R.check("Q the released pieces are logged", len(logs) == 2, logs)
    # Q4 the real open orders that are flagged today
    seen = set()
    for r in real:
        if r["oid"] in seen: continue
        seen.add(r["oid"]); mine = [x for x in real if x["oid"] == r["oid"]]; before = {l["uid"]: l for l in lines(r["oid"])}
        await go_tab(K, "bins"); await open_form(K, r["oid"]); await touch_save(K)
        errs = await K.evaluate("[...document.querySelectorAll('#odHost .savebar .errors span:not(.sub)')].map(e => e.textContent)") if await K.locator("#odHost .savebar").count() else []
        for x in mine:
            n = now(x["uid"]); keep = x["packed"] or x["ps"] == "printed"
            if keep: R.check(f"Q4 real line ({x['ps'] or 'auto'}, packed {x['packed']}): left alone, still flagged", n["size"] == "small" and n["fit"] is not None and n["packed"] == x["packed"] and n["ps"] == x["ps"], (n, errs))
            else:
                R.check(f"Q4 real line ({x['ps'] or 'auto'}, {x['queued']} on a printer): now the magnetic size, no flag", n["size"] == "small-magnetic" and n["fit"] is None, (n, errs))
                print("   after:", n, "plan:", in_plan(x["uid"]))
                if x["queued"]: R.check("Q4 the latch-size piece that was on a printer is no longer tied to this line, and the line needs printing", not [p for p in in_plan(x["uid"]) if p["st"] != "done"] and n["ps"] in ("", "print", "nostock"), (n, in_plan(x["uid"])))
        others = [(b["item"], a["item"]) for uid, b in before.items() for a in lines(r["oid"]) if a["uid"] == uid and uid not in {x["uid"] for x in mine} and a["item"] != b["item"]]
        R.check("Q4 no other line of that order changed its item", not others, others[:3])
    stock1 = {r["id"]: r["in_stock"] for r in q("select id, in_stock from hq.inventory_rows()")}; moved = [(k, stock0.get(k), v) for k, v in stock1.items() if stock0.get(k) != v]
    print("shelf counts that moved:", [(q1("select item from hq.inventory_rows() where id = %s", (k,)), a, b) for k, a, b in moved])
    await go_tab(K, "bins"); await press(K, "#refreshBtn"); await settle(K)
    bad, _ = await screen_vs_db(K); R.check("Q the board matches the database", not bad, bad[:4]); R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors:", K.log["errors"][:3], K.log["console"][:3]); R.check("Q no page errors", not K.log["errors"], K.log["errors"][:3]); R.done("Q"); await rig.stop()
asyncio.run(main())
