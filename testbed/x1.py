# x1: the next-status hint ("→ Ready to Pack") never covers the status or the platform chips on a Bin card (Dec 17).
import asyncio, os
from rigdb import *
from flows import *

OVER = """() => { const out = []; document.querySelectorAll('.ncard').forEach(c => { const h = c.querySelector('.nstatrow > .nsthint'); if (!h) return; const a = h.getBoundingClientRect();
  c.querySelectorAll('.nstatrow > .np').forEach(n => { const b = n.getBoundingClientRect(); if (a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5) out.push(c.querySelector('.nedit').textContent.trim() + ' / ' + n.textContent.trim() + ' / ' + h.textContent.trim()); });
  const card = c.getBoundingClientRect(); if (a.right > card.right + 0.5) out.push('outside card: ' + c.querySelector('.nedit').textContent.trim()); }); return { over: out, hints: document.querySelectorAll('.nstatrow > .nsthint').length, text: [...new Set([...document.querySelectorAll('.nstatrow > .nsthint')].map(h => h.textContent.trim()))] }; }"""

async def main():
    R = Report(); rig = await Rig().start(); free_up(MUSH, 2)
    oid = q1("""select hq.save_order(jsonb_build_object('op_id','zz-x1-seed-1','customer','ZZ Ready','platform',jsonb_build_array('Shopify','TikTok'),'ship_by',(current_date + 1)::text,'status','Not started',
      'lines', jsonb_build_array(jsonb_build_object('qty',1,'text',%s::text))), 'trial','hq') ->> 'id'""", (MUSH,))
    for w, name in ((1500, "desktop"), (390, "phone"), (820, "tablet")):
        p = await rig.page("Kristen", viewport=(w, 900)); await asyncio.sleep(0.5)
        for lay in ("columns", "rows"):
            if await p.locator(f'[data-binlay="{lay}"]').count(): await press(p, f'[data-binlay="{lay}"]'); await asyncio.sleep(0.5)
            d = await p.evaluate(OVER); print(f"   {name} {lay}: hints {d['hints']} {d['text']} overlaps {d['over'][:3]}", flush=True)
            R.check(f"X1 {name}, {lay}: no hint covers a status or platform chip, or leaves its card", d["hints"] >= 1 and not d["over"], str(d["over"][:4]))
        mine = await p.evaluate("""(id) => { const c = document.querySelector(`.ncard[data-ob="${id}"]`); const h = c && c.querySelector('.nstatrow > .nsthint'); return h ? h.textContent.trim() : null; }""", oid)
        if name == "phone" and os.environ.get("SHOTS") and await p.locator(f'.ncard[data-ob="{oid}"]').count(): await p.locator(f'.ncard[data-ob="{oid}"]').screenshot(path=os.environ["SHOTS"] + "_card.png")
        if name == "desktop":
            R.check("X2 the made-up order with every piece on the shelf offers Ready to Pack", mine is not None and "Ready to Pack" in mine, str(mine))
            if mine: await press(p, f'.ncard[data-ob="{oid}"] .nstatrow > .nsthint'); await settle(p); R.check("X3 the hint still works when pressed", q1("select status from hq.orders where id = %s", (oid,)) == "Ready to Pack", str(q1("select status from hq.orders where id = %s", (oid,)))); q("update hq.orders set status = 'Not started' where id = %s", (oid,))
    R.check("X4 no page error", not p.log["errors"], str(p.log["errors"]))
    R.done("x1"); await rig.stop()

asyncio.run(main())
