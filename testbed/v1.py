# v1: the Inventory details panel lists the open orders a piece is committed to, the orders holding it in their bins, and the orders still needing one (Dec 16).
import asyncio, os
from rigdb import *
from flows import *

def mk(n, name, qty, days):
    return q1("""select hq.save_order(jsonb_build_object('op_id',%s::text,'customer',%s::text,'platform',jsonb_build_array('Etsy'),'ship_by',(current_date + %s::int)::text,'status','Not started',
      'lines', jsonb_build_array(jsonb_build_object('qty',%s::int,'text',%s::text))), 'trial','hq') ->> 'id'""", ('zz-v1-seed-' + n, name, days, qty, MUSH))

LISTS = """() => { const out = {}; document.querySelectorAll('#invHost #panel .pcom').forEach(d => { out[d.querySelector('b').textContent] = [...d.querySelectorAll('li')].map(li => li.textContent.replace(/\\s+/g, ' ').trim()); });
  const facts = {}; document.querySelectorAll('#invHost #panel .fact').forEach(f => { facts[f.querySelector('span').textContent] = Number(f.querySelector('b').textContent); }); return { lists: out, facts }; }"""
def total(rows): 
    import re
    return sum(int(m.group(1)) if (m := re.search(r"×(\d+)", r)) else 1 for r in rows)

async def main():
    R = Report(); rig = await Rig().start(); free_up(MUSH, 1)
    a = mk('1', 'ZZ Shelf', 1, 1); b = mk('2', 'ZZ Bin', 1, 2); c = mk('3', 'ZZ Need', 40, 9)
    q("update hq.order_lines set print_state = 'printed' where order_id = %s", (b,))
    vid = inv_id(MUSH)
    p = await rig.page("Kristen", tab="inventory"); await asyncio.sleep(0.6)
    await p.evaluate("""(id) => { const t = document.querySelector(`#invHost .tile[data-v="${id}"]`); t.scrollIntoView({block:'center'}); }""", vid)
    await press(p, f'#invHost .tile[data-v="{vid}"]'); await asyncio.sleep(0.6)
    d = await p.evaluate(LISTS); L, F = d["lists"], d["facts"]; print("   lists:", {k: [x for x in v if 'ZZ' in x] + [f"(+{len([x for x in v if 'ZZ' not in x])} real)"] for k, v in L.items()}, "\n   facts:", F, flush=True)
    com, bins, need = L.get("Committed to orders", []), L.get("In order bins", []), L.get("Orders still needing one", [])
    R.check("V1 the order dealt a shelf piece is under Committed", any(x.startswith("ZZ Shelf") for x in com), str(com)[:300])
    R.check("V2 the order with a printed piece is under In order bins, and nowhere else", any(x.startswith("ZZ Bin") for x in bins) and not any(x.startswith("ZZ Bin") for x in com + need), str(bins)[:300])
    R.check("V3 the order that cannot be covered is under Orders still needing one, with its ship date", any(x.startswith("ZZ Need") and "ships" in x for x in need), str(need)[:300])
    R.check("V4 Committed list adds up to the Committed number", total(com) == F["Committed to orders"], f"{total(com)} vs {F}")
    R.check("V5 In order bins list adds up to the In order bins number", total(bins) == F.get("In order bins", 0), f"{total(bins)} vs {F}")
    R.check("V6 Still needing list adds up to the Short number", total(need) == F.get("Short for orders", 0), f"{total(need)} vs {F}")
    R.check("V7 no page error", not p.log["errors"], str(p.log["errors"]))
    if os.environ.get("SHOTS"): await p.locator("#invHost #panel").screenshot(path=os.environ["SHOTS"] + "_panel.png")
    # an item no open order touches shows no lists
    quiet = q1("select r.id from hq.inventory_rows() r where r.in_stock > 0 and coalesce(r.owed,0) = 0 and not exists (select 1 from hq.order_lines l join hq.orders o on o.id = l.order_id join hq.variants v on v.id = l.variant_id where v.inventory_name = r.item and o.status <> 'Done' and o.deleted_at is null and not l.packed) limit 1")
    await press(p, "#invHost #close"); await asyncio.sleep(0.3)
    await p.evaluate("""(id) => { const t = document.querySelector(`#invHost .tile[data-v="${id}"]`); if (t) t.scrollIntoView({block:'center'}); }""", quiet)
    await press(p, f'#invHost .tile[data-v="{quiet}"]'); await asyncio.sleep(0.5)
    d2 = await p.evaluate(LISTS)
    R.check("V8 a piece no open order uses shows no lists", d2["lists"] == {} and "Committed to orders" in d2["facts"], str(d2)[:300])
    R.done("v1"); await rig.stop()

asyncio.run(main())
