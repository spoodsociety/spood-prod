# w1: Confirm on an order in review opens a popup with the sale beside the pieces it was entered as; Confirm there clears the review (Dec 17).
import asyncio, json, os
from rigdb import *
from flows import *

def seed():
    oid = q1("""select hq.save_order(jsonb_build_object('op_id','zz-w1-seed-1','customer','ZZ Review','platform',jsonb_build_array('Shopify'),'order_number','ZZ9001','ship_by',(current_date + 3)::text,'ship_type','Express','status','Not started',
      'important', E'Check: Option not read: Floor Type: Floor Insert',
      'lines', jsonb_build_array(
        jsonb_build_object('qty',1,'text','Enclosure (Small)','item_no',1),
        jsonb_build_object('qty',1,'text','Acorn Hide','item_no',1),
        jsonb_build_object('qty',1,'text','Mushroom Ledge (Red + White)','item_no',1,'note','Not confirmed: test'),
        jsonb_build_object('qty',3,'text','Silk Cocoon Hide','item_no',2,'note','Mix of Both (3pk)'),
        jsonb_build_object('qty',1,'text','Starter Kit'))), 'trial','hq') ->> 'id'""")
    sid = q1("""select (hq.ingest_source(jsonb_build_object('platform','Shopify','number','ZZ9001','buyer','ZZ Review','state','AL','order_date',current_date::text,'ship_by',(current_date + 3)::text,'note','Please pack it carefully',
      'items', jsonb_build_array(
        jsonb_build_object('qty',1,'title','Woodland Whimsy Jumping Spider Enclosure Kit','variations',jsonb_build_array(jsonb_build_array('Enclosure Size','4x4x8 - Latch Door'),jsonb_build_array('Floor Type','Floor Insert'))),
        jsonb_build_object('qty',1,'title','Silk Cocoon Hides for Jumping Spiders','variations',jsonb_build_array(jsonb_build_array('Quantity','Set of 3'),jsonb_build_array('Magnet Placement','Mix of Both (3pk)'))))), 'trial') ->> 'id')""")
    if sid is None: sid = q1("select id from hq.source_orders where number = 'ZZ9001'")
    if q1("select order_id from hq.source_orders where number = 'ZZ9001'") is None: q("select hq.link_source(%s::bigint, %s::text, 'trial')", (sid, oid))  # a sale with the order's number attaches itself
    return oid

GRID = """() => { const c = document.querySelector('#modalHost .rvcard'); if (!c) return null; const cells = [...c.querySelectorAll('.rvgrid > .rvc')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()); const rows = []; for (let i = 0; i < cells.length; i += 2) rows.push([cells[i], cells[i + 1]]);
  const g = c.querySelector('.rvgrid').getBoundingClientRect(); const h = [...c.querySelectorAll('.rvh')].map(e => e.getBoundingClientRect());
  return { title: c.querySelector('h3').textContent, heads: [...c.querySelectorAll('.rvh')].map(e => e.textContent), rows, flag: (c.querySelector('.nimp') || {}).innerText || '', buyer: (c.querySelector('.rvbuyer') || {}).innerText || '', bolt: !!c.querySelector('.rvsub svg.xbolt'),
    side: h.length === 2 && Math.abs(h[0].top - h[1].top) < 1 && h[1].left > h[0].left + 40, fits: g.right <= innerWidth + 1, buttons: [...c.querySelectorAll('.row button')].map(b => b.textContent) }; }"""

async def main():
    R = Report(); rig = await Rig().start(); oid = seed()
    R.check("W0 the made-up order is waiting for review", q1("select review from hq.orders where id = %s", (oid,)) == "pending")
    p = await rig.page("Kristen")
    btn = await p.evaluate("""(id) => { const b = document.querySelector(`[data-review="${id}"]`); return b && b.textContent; }""", oid)
    one = await p.evaluate("""(id) => document.querySelector(`.ncard[data-ob="${id}"] .nsrchead`).innerText.match(/Review/g).length""", oid)
    R.check("W1 the card has one Review button and no second Review label", btn == "Review" and one == 1, f"{btn} {one}")
    await press(p, f'[data-review="{oid}"]'); await asyncio.sleep(0.5)
    g = await p.evaluate(GRID); print("   popup:", json.dumps(g)[:900], flush=True)
    R.check("W2 pressing it opens the popup and does not confirm yet", bool(g) and q1("select review from hq.orders where id = %s", (oid,)) == "pending")
    R.check("W3 the feed and In Production sit side by side, named", bool(g) and g["heads"] == ["Shopify feed", "In Production"] and g["side"] and g["fits"], str(g and (g["heads"], g["side"], g["fits"])))
    r = g["rows"] if g else []
    R.check("W4 row 1: the kit with its options beside its three pieces", len(r) >= 1 and "Woodland Whimsy" in r[0][0] and "4x4x8 - Latch Door" in r[0][0] and "Floor Insert" in r[0][0] and all(x in r[0][1] for x in ("Enclosure", "Acorn Hide", "Mushroom Ledge")) and "Silk" not in r[0][1], str(r[:1]))
    R.check("W5 row 2: the cocoon set beside 3 × Silk Cocoon Hide with its note", len(r) >= 2 and "Set of 3" in r[1][0] and "3 × Silk Cocoon Hide" in r[1][1] and "Mix of Both" in r[1][1], str(r[1:2]))
    R.check("W6 a line that came from no sale item is in its own row", len(r) == 3 and "Starter Kit" in r[2][1] and "Added by hand" in r[2][0], str(r[2:]))
    R.check("W7 the flag, the buyer's note and Express show", bool(g) and "Option not read" in g["flag"] and "pack it carefully" in g["buyer"] and g["buyer"].startswith("Buyer note") and g["bolt"], str(g and (g["flag"], g["buyer"], g["bolt"])))
    R.check("W8 buttons are Cancel, Edit, Confirm", bool(g) and g["buttons"] == ["Cancel", "Edit", "Confirm"], str(g and g["buttons"]))
    if os.environ.get("SHOTS"): await p.locator("#modalHost .rvcard").screenshot(path=os.environ["SHOTS"] + "_popup.png")
    await press(p, "#modalHost .rvcard [data-no]"); await asyncio.sleep(0.4)
    R.check("W9 Cancel closes it and the order is still in review", await p.locator("#modalHost .rvcard").count() == 0 and q1("select review from hq.orders where id = %s", (oid,)) == "pending")
    await press(p, f'[data-review="{oid}"]'); await asyncio.sleep(0.4); await press(p, "#modalHost .rvcard [data-rvedit]"); await asyncio.sleep(0.7)
    R.check("W10 Edit opens the order form, still in review", await p.locator("#odHost [data-f='customer']").count() == 1 and q1("select review from hq.orders where id = %s", (oid,)) == "pending")
    await p.keyboard.press("Escape"); await asyncio.sleep(0.5)
    if await p.locator("#modalHost [data-yes]").count(): await press(p, "#modalHost [data-yes]"); await asyncio.sleep(0.4)
    v0 = q1("select version from hq.orders where id = %s", (oid,)); n0 = len(lines(oid))
    await press(p, f'[data-review="{oid}"]'); await asyncio.sleep(0.4); await press(p, "#modalHost .rvcard [data-yes]"); await settle(p)
    rv = q("select review, review_by from hq.orders where id = %s", (oid,))[0]
    R.check("W11 Confirm in the popup clears the review, with who confirmed", rv["review"] != "pending" and bool(rv["review_by"]), str(rv))
    R.check("W12 the card no longer asks, and no line changed", await p.locator(f'[data-review="{oid}"]').count() == 0 and len(lines(oid)) == n0, str(len(lines(oid))))
    R.check("W13 no page error", not p.log["errors"], str(p.log["errors"]))
    # phone width
    ph = await rig.page("Kristen", viewport=(390, 800)); q("update hq.orders set review = 'pending' where id = %s", (oid,)); await ph.reload(); await asyncio.sleep(2.5)
    if await ph.locator(f'[data-review="{oid}"]').count():
        await press(ph, f'[data-review="{oid}"]'); await asyncio.sleep(0.5); g2 = await ph.evaluate(GRID)
        R.check("W14 on a phone the two columns still sit side by side and fit", bool(g2) and g2["side"] and g2["fits"], str(g2 and (g2["side"], g2["fits"])))
        if os.environ.get("SHOTS"): await ph.screenshot(path=os.environ["SHOTS"] + "_phone.png")
    else: R.check("W14 on a phone the two columns still sit side by side and fit", False, "card not found")
    R.done("w1"); await rig.stop()

asyncio.run(main())
