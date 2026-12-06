# Door in the variation name: a piece made for a door of the enclosure reads "Magnetic, Small"; its plain twin reads "Latch, Small".
# The same wording on Bin View, Inventory and the Print Plan; an item with no door size keeps its name; no count or match moves.
import asyncio
from flows import *
R = Report(); BG = "Bigfoot Background Insert"; MAG = BG + " (Magnetic, Small)"; LAT = BG + " (Latch, Small)"
async def head(p, cust, door, days=3):
    await press(p, "#binNew"); await asyncio.sleep(0.6); await fill_head(p, cust, days=days); await press(p, '#odHost [data-enc="small"]'); await asyncio.sleep(0.4)
    await press(p, f'#odHost [data-door="{door}"]'); await asyncio.sleep(0.4)
async def line_text(p, uid): return await p.evaluate("u => { const l = document.querySelector(`.nline[data-line=\"${u}\"] .ntext`); return l ? l.textContent.trim() : null; }", uid)
async def tile_text(p, name):
    await go_tab(p, "inventory"); await p.fill("#invHost #q", name.split(" (")[0]); await asyncio.sleep(0.6)
    return await p.evaluate("i => { const t = document.querySelector(`#invHost [data-v=\"${i}\"] .tl`); return t ? t.textContent.trim() : null; }", inv_id(name))
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    # the catalog
    bad = q("""select v.inventory_name n from hq.variants v where
                 (v.size_code like '%%-magnetic' and v.inventory_name not like '%% (Magnetic, Small%%')
              or (exists (select 1 from hq.product_sizes s where s.product_id = v.product_id and s.code = v.size_code || '-magnetic') and v.inventory_name not like '%% (Latch, Small%%')
              or (v.product_id <> 'enclosure' and not exists (select 1 from hq.product_sizes s where s.product_id = v.product_id and (s.code = v.size_code || '-magnetic' or v.size_code = s.code || '-magnetic')) and (v.inventory_name like '%%Latch%%' or v.inventory_name like '%%(Magnetic%%'))""")
    R.check("P1 every door-size variation is named door first, its twin is Latch, and no other item carries a door word", not bad, [b["n"] for b in bad][:5])
    R.check("P1 the enclosure keeps its own names", q1("select count(*) from hq.variants where product_id = 'enclosure' and inventory_name in ('Enclosure (Small)', 'Enclosure (Small, Magnetic)')") == 2, q("select inventory_name from hq.variants where product_id = 'enclosure'"))
    R.check("P1 no two live items share a name", q1("select count(*) from (select hq.name_key(inventory_name) from hq.variants where not archived group by 1 having count(*) > 1) d") == 0)
    # an order: Bin View shows the database's name
    await head(K, "ZZ Door Name", "magnetic"); await add_item(K, BG); await add_item(K, "Mushroom Hide", None, "Cherry"); await save_form(K)
    o = order("ZZ Door Name"); m = o[-1]["id"] if o else None; R.check("P2 a magnetic order is saved", bool(m))
    if not m: R.done("P"); await rig.stop(); return
    ls = lines(m); n = [l["item"] for l in ls]; um = next((l["uid"] for l in ls if l["item"] == MAG), None)
    R.check("P2 the background insert is the magnetic piece under its new name, the hide stays Small", MAG in n and MUSH in n, n)
    R.check("P2 Bin View reads the same name", um and MAG in (await line_text(K, um) or ""), await line_text(K, um) if um else n)
    await head(K, "ZZ Door Latch", "standard"); await add_item(K, BG); await save_form(K); l = order("ZZ Door Latch")[-1]["id"]; ll = lines(l); ul = next((x["uid"] for x in ll if x["item"] == LAT), None)
    R.check("P2 on a latch order the piece is the latch one, and Bin View says so", ul and LAT in (await line_text(K, ul) or ""), [x["item"] for x in ll])
    # words people type still find the right piece
    for said, want in (("Bigfoot Background Insert", LAT), ("Bigfoot Background Insert (Small)", LAT), ("Bigfoot Background Insert (Small Magnetic)", MAG), ("Bigfoot Background Insert Magnetic Small", MAG), (MAG, MAG), (LAT, LAT), ("Bigfoot Background Insert (Large)", BG + " (Large)")):
        got = q1("select v.inventory_name from hq.line_variant(%s) lv join hq.variants v on v.id = lv.variant_id", (said,)); R.check(f"P3 \"{said}\" finds {want}", got == want, got)
    # Inventory
    tm, tl, tg, th = await tile_text(K, MAG), await tile_text(K, LAT), await tile_text(K, BG + " (Large)"), await tile_text(K, MUSH)
    R.check("P4 Inventory: the magnetic tile reads Magnetic, Small", (tm or "").startswith("Magnetic, Small"), tm)
    R.check("P4 Inventory: the latch tile reads Latch, Small", (tl or "").startswith("Latch, Small"), tl)
    R.check("P4 Inventory: Large and an item with no door size read as before", (tg or "").startswith("Large") and "Latch" not in (th or "") and "Small" in (th or ""), (tg, th))
    # Print Plan
    await go_tab(K, "print"); await view(K, "needs"); await asyncio.sleep(0.5)
    row = lambda u: K.evaluate("u => { const s = document.querySelector(`#pqHost select[data-act=\"pick\"][data-piece=\"${u}\"]`); const c = s && (s.closest('.gpc') || s.parentElement); const g = s && (s.closest('[data-group]') || s.closest('.grow') || s.closest('.gcard') || c.parentElement.parentElement); return s ? (c.textContent + ' || ' + g.textContent).replace(/\\s+/g, ' ') : null; }", u)
    pm, pl = await row(um), await row(ul)
    R.check("P5 Print Plan: the magnetic piece reads Magnetic, Small", "Magnetic, Small" in (pm or "") and "Small Magnetic" not in (pm or "").split("||")[0], (pm or "")[:300])
    R.check("P5 Print Plan: the latch piece reads Latch, Small", "Latch, Small" in (pl or ""), (pl or "")[:300])
    body = await K.evaluate("document.querySelector('#pqHost').textContent"); R.check("P5 Print Plan: nothing on the screen still reads Small Magnetic", "Small Magnetic" not in body, body[max(0, body.find("Small Magnetic") - 80):body.find("Small Magnetic") + 60] if "Small Magnetic" in body else "")
    ok = await assign(K, um, free_printer()); lane, b = batch_of(um) if ok else (None, None)
    spec = next((i["spec"] for i in (b or {}).get("items", []) if i.get("pieceId") == um), {}); await view(K, "queues"); await asyncio.sleep(0.5); body = await K.evaluate("document.querySelector('#pqHost').textContent")
    R.check("P5 the magnetic piece goes on a printer: the plan keeps the stored size, the queue reads Magnetic, Small", ok and spec.get("size") == "Small Magnetic" and "Magnetic, Small" in body and "Small Magnetic" not in body, (ok, spec))
    await view(K, "restock"); await asyncio.sleep(0.5); rb = await K.evaluate("document.querySelector('#pqHost').textContent"); R.check("P5 Restock reads door first too", "Small Magnetic" not in rb and "Latch, Small" in rb, rb[:200]);
    import os
    if os.environ.get("SHOTS"): await K.screenshot(path=os.environ["SHOTS"] + "_plan.png"); await tile_text(K, MAG); await K.screenshot(path=os.environ["SHOTS"] + "_inv.png"); await go_tab(K, "bins"); await K.evaluate("u => document.querySelector(`.nline[data-line=\"${u}\"]`).scrollIntoView({block:'center'})", um); await asyncio.sleep(0.4); await K.screenshot(path=os.environ["SHOTS"] + "_bin.png")
    # the size is unchanged underneath: counts apart, same stored size
    R.check("P6 the stored size is still Small Magnetic", q1("select size from hq.inventory_rows() where item = %s", (MAG,)) == "Small Magnetic" and q1("select size from hq.inventory_rows() where item = %s", (LAT,)) == "Small")
    # taking the door size away from an item, and giving it back
    q("update hq.product_sizes set archived = true where product_id = 'bigfoot-wrap-insert' and code = 'small-magnetic'")
    R.check("P7 an item that stops having a door size reads plain Small again", q1("select inventory_name from hq.variants where product_id = 'bigfoot-wrap-insert' and size_code = 'small'") == "Bigfoot Wrap Insert (Small)", q("select inventory_name from hq.variants where product_id = 'bigfoot-wrap-insert'"))
    q("update hq.product_sizes set archived = false where product_id = 'bigfoot-wrap-insert' and code = 'small-magnetic'")
    R.check("P7 and reads Latch, Small when it has one again", q1("select inventory_name from hq.variants where product_id = 'bigfoot-wrap-insert' and size_code = 'small'") == "Bigfoot Wrap Insert (Latch, Small)")
    q("insert into hq.product_sizes (product_id, code, name) values ('bigfoot-hide', 'small-magnetic', 'Small Magnetic')")
    R.check("P7 giving another item the size Small Magnetic renames its Small to Latch, Small", q1("select inventory_name from hq.variants where product_id = 'bigfoot-hide' and size_code = 'small'") == "Bigfoot Hide (Latch, Small)", q("select inventory_name from hq.variants where product_id = 'bigfoot-hide'"))
    q("delete from hq.product_sizes where product_id = 'bigfoot-hide' and code = 'small-magnetic'")
    R.check("P7 and removing it puts the name back", q1("select inventory_name from hq.variants where product_id = 'bigfoot-hide' and size_code = 'small'") == "Bigfoot Hide (Small)")
    await go_tab(K, "bins"); await press(K, "#refreshBtn"); await settle(K)
    bad, _ = await screen_vs_db(K); R.check("P the board matches the database", not bad, bad[:4]); R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors:", K.log["errors"][:3], K.log["console"][:3]); R.check("P no page errors", not K.log["errors"], K.log["errors"][:3]); R.done("P"); await rig.stop()
asyncio.run(main())
