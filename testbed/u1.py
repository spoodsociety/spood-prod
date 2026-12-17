# u1: an Express order carries a lightning bolt in its Express badge on Bin View and Print Plan (Dec 16).
import asyncio, os
from rigdb import *
from flows import *

def seed():
    mk = lambda n, name, ship: q1("""select hq.save_order(jsonb_build_object('op_id',%s::text,'customer',%s::text,'platform',jsonb_build_array('Shopify'),'ship_by',(current_date + 3)::text,'ship_type',%s::text,'status','Not started',
      'lines', jsonb_build_array(jsonb_build_object('qty',1,'text','Acorn Hide'), jsonb_build_object('qty',1,'text','Enclosure (Small)'))), 'trial','hq') ->> 'id'""", ('zz-u1-seed-' + n, name, ship))
    return mk('1', 'ZZ Fast', 'Express'), mk('2', 'ZZ Slow', 'Standard')

BADGE = """(id) => { const b = document.querySelector(`.ncard[data-ob="${id}"] .ncard-t .np-red`); if (!b) return null; const s = b.querySelector('svg.xbolt'); const r = s ? s.getBoundingClientRect() : null; const br = b.getBoundingClientRect();
  return { text: b.textContent.trim(), bolt: !!s, w: r && r.width, h: r && r.height, bh: br.height, fill: s && getComputedStyle(s).fill, color: getComputedStyle(b).color, inside: r && r.left >= br.left && r.right <= br.right && r.top >= br.top - 1 && r.bottom <= br.bottom + 1 }; }"""

async def main():
    R = Report(); rig = await Rig().start(); fast, slow = seed()
    p = await rig.page("Kristen")
    b = await p.evaluate(BADGE, fast); print("   badge:", b, flush=True)
    R.check("U1 the Express order's badge has the bolt and the word", bool(b) and b["bolt"] and b["text"] == "Express", str(b))
    R.check("U2 the bolt is small, inside the badge, and takes the badge's text color", bool(b) and 6 <= b["w"] <= 14 and 6 <= b["h"] <= 14 and b["inside"] and b["fill"] == b["color"], str(b))
    R.check("U3 a Standard order has no badge and no bolt", await p.evaluate(BADGE, slow) is None)
    n = await p.locator("svg.xbolt").count(); ex = q1("select count(*) from hq.orders where deleted_at is null and ship_type ilike '%%express%%' and status not in ('Done','Cancelled')")
    print("   bolts on the board:", n, "open express orders in the copy:", ex, flush=True)
    R.check("U4 every bolt on the board sits in an Express badge", n == await p.locator(".np-red svg.xbolt, .pchip.express svg.xbolt").count() and n >= 2, str(n))
    if os.environ.get("SHOTS"):
        await p.locator(f'.ncard[data-ob="{fast}"]').screenshot(path=os.environ["SHOTS"] + "_card.png")
        await p.emulate_media(color_scheme="dark"); await asyncio.sleep(0.4)
        await p.locator(f'.ncard[data-ob="{fast}"]').screenshot(path=os.environ["SHOTS"] + "_card_dark.png")
        await p.emulate_media(color_scheme="light")
    await press(p, '[data-binlay="rows"]'); await asyncio.sleep(0.5)
    b2 = await p.evaluate(BADGE, fast)
    R.check("U5 rows layout shows the bolt", bool(b2) and b2["bolt"], str(b2))
    # Compact is by piece, not by order: it has no order badges, so no bolt is expected there.
    await p.click('nav.tabs button[data-tab="print"]'); await asyncio.sleep(1.0)
    pc = await p.evaluate("""() => [...document.querySelectorAll('.pchip.express, .pqcard .np-red')].map(e => ({ t: e.textContent.trim(), bolt: !!e.querySelector('svg.xbolt'), vis: e.getBoundingClientRect().width > 0 }))""")
    print("   print plan express chips:", pc, flush=True)
    R.check("U6 every Express chip on Print Plan has the bolt", all(x["bolt"] and x["t"] == "Express" for x in pc), str(pc))
    R.check("U7 no page error", not p.log["errors"], str(p.log["errors"]))
    if os.environ.get("SHOTS") and any(x["vis"] for x in pc): await p.locator('.pchip.express, .pqcard .np-red').first.screenshot(path=os.environ["SHOTS"] + "_plan.png")
    R.done("u1"); await rig.stop()

asyncio.run(main())
