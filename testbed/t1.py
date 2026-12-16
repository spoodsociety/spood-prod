# t1: lines read in from a sale stay grouped by purchased item in Bin View, with a thin divider between the groups (Dec 16).
# Needs migrations/20261216_line_item_no.sql on the local copy.
import asyncio, json, os
from rigdb import *
from flows import *

def seed():
    oid = q1("""select hq.save_order(jsonb_build_object('op_id','zz-t1-seed-1','customer','ZZ Grouped','platform',jsonb_build_array('Etsy'),'ship_by',(current_date + 3)::text,'status','Not started',
      'lines', jsonb_build_array(
        jsonb_build_object('qty',1,'text','Acorn Hide','item_no',1),
        jsonb_build_object('qty',1,'text','Mushroom Ledge (Red + White)','item_no',1),
        jsonb_build_object('qty',1,'text','Bigfoot Hide (Small)','item_no',2),
        jsonb_build_object('qty',1,'text','Enclosure (Small)','item_no',2),
        jsonb_build_object('qty',3,'text','Silk Cocoon Hide','item_no',3),
        jsonb_build_object('qty',1,'text','Starter Kit'))), 'trial','hq') ->> 'id'""")
    plain = q1("""select hq.save_order(jsonb_build_object('op_id','zz-t1-seed-2','customer','ZZ Plain','platform',jsonb_build_array('TikTok'),'ship_by',(current_date + 3)::text,'status','Not started',
      'lines', jsonb_build_array(
        jsonb_build_object('qty',1,'text','Acorn Hide'),
        jsonb_build_object('qty',1,'text','Enclosure (Small)'),
        jsonb_build_object('qty',1,'text','Bigfoot Hide (Small)'))), 'trial','hq') ->> 'id'""")
    return oid, plain

SEQ = """(id) => [...document.querySelectorAll(`.ncard[data-ob="${id}"] .nlines > *`)].map(e => e.classList.contains('nsplit') ? '|' : (e.querySelector('.ntext') || e).textContent.trim())"""

async def main():
    R = Report(); rig = await Rig().start(); oid, plain = seed()
    p = await rig.page("Kristen")
    seq = await p.evaluate(SEQ, oid)
    print("   grouped card:", seq, flush=True)
    names = [x for x in seq if x != '|']
    R.check("T1 a divider sits between each purchased item and before the hand-typed line", seq.count('|') == 3 and seq[2] == '|' and seq[5] == '|' and seq[7] == '|', str(seq))
    R.check("T2 the pieces of one item are together, the enclosure line first in its group", len(names) == 6 and names[0].startswith('Acorn') and names[1].startswith('Mushroom') and 'Enclosure' in names[2] and names[3].startswith('Bigfoot') and 'Silk Cocoon' in names[4] and names[5].startswith('Starter'), str(names))
    seq2 = await p.evaluate(SEQ, plain); n2 = [x for x in seq2 if x != '|']
    R.check("T3 an order with no item numbers reads as before: no divider, enclosure line first", '|' not in seq2 and 'Enclosure' in n2[0] and n2[1].startswith('Acorn') and n2[2].startswith('Bigfoot'), str(seq2))
    total = await p.locator(".nsplit").count()
    R.check("T4 no other card on the board has a divider", total == 3, str(total))
    box = await p.evaluate("""(id) => { const s = document.querySelector(`.ncard[data-ob="${id}"] .nsplit`); const r = s.getBoundingClientRect(); const c = getComputedStyle(s); return { h: r.height, w: r.width, top: c.borderTopWidth, col: c.borderTopColor }; }""", oid)
    R.check("T5 the divider is one thin line", box["h"] <= 1.5 and box["w"] > 40 and box["top"] == "1px", str(box))
    if os.environ.get("SHOTS"):
        await p.locator(f'.ncard[data-ob="{oid}"]').screenshot(path=os.environ["SHOTS"] + "_card.png")

    # a tick still lands on the right line and nothing else changes
    silk = [x for x in lines(oid) if x["text"] == "Silk Cocoon Hide"][0]
    before = await p.evaluate(SEQ, oid)
    await tick(p, silk["uid"]); await settle(p)
    R.check("T6 a tick on a grouped line is saved to that line", line(oid, "Silk Cocoon Hide")["packed"] is True, str(line(oid, "Silk Cocoon Hide")))
    R.check("T7 the card keeps its order after the tick", await p.evaluate(SEQ, oid) == before)
    await tick(p, silk["uid"]); await settle(p)

    # a form save, which sends no item numbers, keeps them
    await press(p, f'[data-obedit="{oid}"]'); await asyncio.sleep(0.6)
    await save_form(p); await settle(p)
    nos = [r["item_no"] for r in q("select item_no from hq.order_lines where order_id = %s order by line_no", (oid,))]
    R.check("T8 saving the order form keeps every line's item number", nos == [1, 1, 2, 2, 3, None], str(nos))
    R.check("T9 the card reads the same after the form save", [x for x in await p.evaluate(SEQ, oid) if x != '|'] == names, str(await p.evaluate(SEQ, oid)))

    # the other layouts
    await press(p, '[data-binlay="rows"]'); await asyncio.sleep(0.5)
    R.check("T10 Rows shows the same dividers", (await p.evaluate(SEQ, oid)).count('|') == 3, str(await p.evaluate(SEQ, oid)))
    await press(p, '[data-binlay="compact"]'); await asyncio.sleep(0.5)
    R.check("T11 Compact opens", await p.locator("#binList .ctab").count() >= 1)
    await press(p, '[data-binlay="cols"]'); await asyncio.sleep(0.5)

    # a phone-width screen and a second person see the same
    k = await rig.page("Kelly", viewport=(390, 800))
    R.check("T12 a phone-width screen shows the same groups", await k.evaluate(SEQ, oid) == await p.evaluate(SEQ, oid), str(await k.evaluate(SEQ, oid)))
    if os.environ.get("SHOTS"):
        await k.locator(f'.ncard[data-ob="{oid}"]').screenshot(path=os.environ["SHOTS"] + "_phone.png")
    R.check("T13 no page errors", not p.log["errors"] and not k.log["errors"], str(p.log["errors"][:3] + k.log["errors"][:3]))
    R.done("t1"); await rig.stop()
asyncio.run(main())
