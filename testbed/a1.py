import asyncio, sys, datetime
from rigdb import *
R = Report()
def inv(name): 
    r = q("select in_stock, owed from hq.inventory_rows() where item = %s", (name,)); return (r[0]["in_stock"], r[0]["owed"]) if r else None
def lines(oid): return q("select l.uid::text uid, l.line_no, l.text, l.qty, v.inventory_name item, l.match, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st, l.conflict from hq.order_lines l left join hq.variants v on v.id = l.variant_id where l.order_id = %s order by l.line_no", (oid,))
def moves(name): return q1("select count(*) from hq.inventory_movements m join hq.variants v on v.id = m.variant_id where v.inventory_name = %s", (name,))
BOWL, ROCK, MUSH = "Bowl Feeder (Small, Taro Purple)", "Cosmic Space Rock (Small, Space Grey)", "Mushroom Hide (Small, Cherry)"
async def add_item(p, name, size=None, color=None):
    n = await p.locator('#odHost input[data-lf="qty"]').count()
    await p.click("#addItem"); await p.keyboard.type(name, delay=12); await asyncio.sleep(0.6); await press(p, ".ta-list > *"); await asyncio.sleep(0.5)
    if size: await p.select_option(f'select[data-l="{n}"][data-lf="size_code"]', label=size); await asyncio.sleep(0.3)
    if color: await p.select_option(f'select[data-l="{n}"][data-lf="c1"]', label=color); await asyncio.sleep(0.3)
async def fill_head(p, cust, plat="TikTok", days=3):
    await p.fill('[data-f="customer"]', cust); await press(p, f'[data-plat="{plat}"]'); await asyncio.sleep(0.2)
    await p.fill('[data-f="ship_by"]', (datetime.date.today() + datetime.timedelta(days=days)).isoformat()); await asyncio.sleep(0.2)
async def save_form(p):
    await press(p, '#odHost button.btn.accent[data-act="save"]'); await settle(p); await asyncio.sleep(0.5)
async def line_class(p, uid): return await p.evaluate("u => { const l = document.querySelector(`.nline[data-line=\"${u}\"]`); return l ? l.className : null; }", uid)
async def main():
    rig = await Rig().start(); p = await rig.page("Kristen")
    b0, r0, m0 = inv(BOWL), inv(ROCK), inv(MUSH); print("stock before  bowl, rock, mushroom:", b0, r0, m0)
    # ---- A1 enter an order
    await press(p, "#binNew"); await asyncio.sleep(0.6); await fill_head(p, "ZZ Test One")
    await add_item(p, "Cosmic Space Rock", size="Small"); await add_item(p, "Bowl Feeder"); await add_item(p, "Mushroom Hide", color="Cherry")
    await save_form(p)
    o = q("select id, status, platform::text, ship_by::text, version, collections::text from hq.orders where customer = 'ZZ Test One'")
    R.check("A1 the order is in the database once", len(o) == 1, o)
    if not o: print("form errors:", await p.evaluate("document.querySelector('#odHost').innerText.slice(0,600)")); R.done("A"); await rig.stop(); return
    oid = o[0]["id"]; L = lines(oid); print("order:", o[0]); [print("  ", l) for l in L]
    R.check("A1 three lines, each matched to the item picked", [l["item"] for l in L] == [ROCK, BOWL, MUSH] and all(l["match"] == "item" for l in L), [(l["item"], l["match"]) for l in L])
    R.check("A1 Bowl Feeder got the Cosmic default color (Taro Purple)", L[1]["item"] == BOWL)
    R.check("A1 the order's card is on Bin View with 3 lines", await p.locator(f'.ncard[data-ob="{oid}"] .nline').count() == 3)
    U = {l["item"]: l["uid"] for l in L}
    cls = {k: await line_class(p, u) for k, u in U.items()}; print("line classes:", cls)
    R.check("A1 new order took nothing from the shelf", inv(BOWL)[0] == b0[0] and all(l["st"] == 0 for l in L), (inv(BOWL), [l["st"] for l in L]))
    # ---- A2 tick packed on a piece that is on the shelf
    await press(p, f'input.npack[data-pack="{U[BOWL]}"]'); await settle(p)
    l = [x for x in lines(oid) if x["item"] == BOWL][0]
    R.check("A2 tick: line is packed from the shelf in the database", l["packed"] and l["pf"] == "shelf" and l["st"] == 1, l)
    R.check("A2 tick: shelf count went down by one", inv(BOWL)[0] == b0[0] - 1, inv(BOWL))
    R.check("A2 tick: screen shows the line packed", "s-packed" in (await line_class(p, U[BOWL]) or ""), await line_class(p, U[BOWL]))
    await p.reload(); await p.wait_for_function("window.__calls && window.__calls.some(c => c.fn === 'read_orders' && c.ms != null)"); await asyncio.sleep(1.2); await p.click('nav.tabs button[data-tab="bins"]'); await asyncio.sleep(0.5)
    R.check("A2 after a full reload the line is still packed", "s-packed" in (await line_class(p, U[BOWL]) or ""), await line_class(p, U[BOWL]))
    await press(p, f'input.npack[data-pack="{U[BOWL]}"]'); await settle(p)
    l = [x for x in lines(oid) if x["item"] == BOWL][0]
    R.check("A2 untick: line unpacked and the piece is back on the shelf", (not l["packed"]) and l["st"] == 0 and inv(BOWL)[0] == b0[0], (l, inv(BOWL)))
    # ---- A3 line menu states on a piece with none on the shelf
    await press(p, f'button.ntext[data-binopen="{U[MUSH]}"]'); await asyncio.sleep(0.3)
    opts = await p.evaluate("u => [...document.querySelectorAll(`.nline[data-line=\"${u}\"] .nmenu [data-ls], .nline[data-line=\"${u}\"] .nmenu button`)].map(b => (b.dataset.ls || '-') + ':' + b.textContent.trim().slice(0, 30))", U[MUSH]); print("menu:", opts)
    for ls, want in [("print", ("print", "bin")), ("printed", ("printed", "bin")), ("", ("", None))]:
        if await p.locator(f'.nline[data-line="{U[MUSH]}"] .nmenu').count() == 0: await press(p, f'button.ntext[data-binopen="{U[MUSH]}"]'); await asyncio.sleep(0.3)
        sel = f'.nline[data-line="{U[MUSH]}"] .nmenu [data-ls="{ls}"]'
        if await p.locator(sel).count() == 0: R.check(f"A3 menu has state '{ls}'", False, opts); continue
        await press(p, sel); await settle(p)
        l = [x for x in lines(oid) if x["item"] == MUSH][0]
        R.check(f"A3 menu '{ls or 'automatic'}' is saved as {want}", (l["ps"], l["src"]) == want, (l["ps"], l["src"]))
        await press(p, "#refreshBtn"); await settle(p)
        l2 = [x for x in lines(oid) if x["item"] == MUSH][0]
        R.check(f"A3 '{ls or 'automatic'}' still there after a refresh", (l2["ps"], l2["src"]) == (l["ps"], l["src"]) , (l2["ps"], l2["src"]))
    R.check("A3 no stock moved for the mushroom", inv(MUSH)[0] == m0[0] and moves(MUSH) == 0 or inv(MUSH)[0] == m0[0], inv(MUSH))
    print("page errors:", p.log["errors"][:4], [c for c in p.log["console"]][:4]); print("toast:", await p.evaluate("document.querySelector('#toast').hidden ? '' : document.querySelector('#toast').textContent"))
    R.done("A part 1"); await rig.stop()
asyncio.run(main())
