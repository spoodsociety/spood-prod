import asyncio, datetime
from rigdb import *
BOWL, ROCK, MUSH = "Bowl Feeder (Small, Taro Purple)", "Cosmic Space Rock (Small, Space Grey)", "Mushroom Hide (Small, Cherry)"
def inv(name):
    r = q("select in_stock, owed from hq.inventory_rows() where item = %s", (name,)); return (r[0]["in_stock"], r[0]["owed"]) if r else None
def stock(name): return inv(name)[0]
def free_up(item, n=2):
    # the copy of live changes every day: real open orders can hold every shelf piece of a test item. Call before the first page opens.
    i, o = inv(item); short = n - (i - o)
    if short > 0: q("select hq.record_move(%s, (select sku from hq.variants where inventory_name = %s), 'adjust', %s, 'testbed', 'test bed: free pieces for made-up orders', 'testbed', 'hq')", ("testbed-free-" + item, item, short))
    return max(short, 0)
def lines(oid): return q("select l.uid::text uid, l.line_no, l.text, l.qty, v.inventory_name item, l.match, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st from hq.order_lines l left join hq.variants v on v.id = l.variant_id where l.order_id = %s order by l.line_no", (oid,))
def line(oid, item): return [x for x in lines(oid) if x["item"] == item][0]
def order(cust): 
    r = q("select id, status, version, deleted_at from hq.orders where customer = %s order by created_at", (cust,)); return r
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
async def new_order(p, cust, items=(("Cosmic Space Rock", "Small", None), ("Bowl Feeder", None, None), ("Mushroom Hide", None, "Cherry")), days=3):
    await press(p, "#binNew"); await asyncio.sleep(0.6); await fill_head(p, cust, days=days)
    for n, s, c in items: await add_item(p, n, s, c)
    await save_form(p); o = order(cust); return o[-1]["id"] if o else None
async def line_class(p, uid): return await p.evaluate("u => { const l = document.querySelector(`.nline[data-line=\"${u}\"]`); return l ? l.className : null; }", uid)
async def tick(p, uid): 
    ok = await press(p, f'input.npack[data-pack="{uid}"]'); await settle(p); return ok
async def menu(p, uid, sel):
    if await p.locator(f'.nline[data-line="{uid}"] .nmenu').count() == 0: await press(p, f'button.ntext[data-binopen="{uid}"]'); await asyncio.sleep(0.3)
    await press(p, f'.nline[data-line="{uid}"] .nmenu {sel}'); await settle(p)
async def set_status(p, oid, status, confirm=True):
    await press(p, f'[data-stopen="{oid}"]'); await asyncio.sleep(0.3); await press(p, f'.nstatmenu [data-ost="{status}"]'); await asyncio.sleep(0.4)
    if confirm and await p.locator('.obmodal [data-yes]').count(): await press(p, '.obmodal [data-yes]')
    await settle(p); await asyncio.sleep(0.4)
async def toast(p): return await p.evaluate("document.querySelector('#toast').hidden ? '' : document.querySelector('#toast').textContent")
async def reload(p, tab="bins"):
    await p.reload(); await p.wait_for_function("window.__calls && window.__calls.some(c => c.fn === 'read_orders' && c.ms != null)"); await asyncio.sleep(1.2); await p.click(f'nav.tabs button[data-tab="{tab}"]'); await asyncio.sleep(0.5)
def ledger_ok():
    # every item's shelf count is never below zero
    return q("select item, in_stock from hq.inventory_rows() where in_stock < 0")
def plan(): return q1("select value from hq.app_state where key='printplan2/main'")
def batch_of(piece):
    hit = [(lane, b) for lane, bs in plan()["lanes"].items() for b in bs if any(i.get("pieceId") == piece for i in b.get("items", []))]
    live = [x for x in hit if x[1]["state"] != "done"]
    return (live or hit or [(None, None)])[-1]
def free_printer():
    return next(k for k, bs in sorted(plan()["lanes"].items()) if not any(b["state"] in ("printing", "review") for b in bs))
async def view(p, v):
    await press(p, f'#pqHost [data-act="setView"][data-view="{v}"]'); await asyncio.sleep(0.5)
async def batch_act(p, act, bid):
    ok = await press(p, f'#pqHost [data-act="{act}"][data-batch="{bid}"]'); await settle(p); await asyncio.sleep(0.4); return ok
def batch_by_id(bid):
    for lane, bs in plan()["lanes"].items():
        for b in bs:
            if b["id"] == bid: return lane, b
    return None, None
async def pick_printer(p, printer):
    # the dock: pick a printer (a second tap would let go, so only when it is not picked already)
    if await p.locator(f'#dock .dp[data-printer="{printer}"][aria-pressed="true"]').count() == 0: await press(p, f'#dock .dp[data-printer="{printer}"]'); await asyncio.sleep(0.25)
async def saved(p):
    # a plan change is saved a quarter of a second after the press
    await asyncio.sleep(0.5); await settle(p); await asyncio.sleep(0.3)
async def assign(p, uid, printer):
    # one piece onto a plate of its own on that printer, left queued; the printer is let go afterwards
    await view(p, "needs"); sel = f'#pqHost #orders .pq-add:not(.all)[data-act="add"][data-ids="{uid}"]'
    if await p.locator(sel).count() == 0: return False
    await pick_printer(p, printer)
    if await p.locator('#dock [data-act="newPlate"]').count(): await press(p, '#dock [data-act="newPlate"]'); await asyncio.sleep(0.2)
    await press(p, sel); await saved(p); await press(p, f'#dock .dp[data-printer="{printer}"]'); await asyncio.sleep(0.2); return True
async def go_tab(p, tab):
    await p.keyboard.press("Escape"); await asyncio.sleep(0.25)
    await p.click(f'nav.tabs button[data-tab="{tab}"]'); await asyncio.sleep(0.6)
def inv_id(name): return q1("select id from hq.inventory_rows() where item = %s", (name,))
async def open_tile(p, name):
    await go_tab(p, "inventory"); await p.fill("#invHost #q", name.split(" (")[0]); await asyncio.sleep(0.5)
    ok = await press(p, f'#invHost [data-v="{inv_id(name)}"]'); await asyncio.sleep(0.5); return ok
async def set_count(p, name, n):
    await open_tile(p, name)
    if await p.locator("#invHost #pcount").count() == 0 and await p.locator("#invHost #pedit").count(): await press(p, "#invHost #pedit"); await asyncio.sleep(0.4)
    if await p.locator("#invHost #pcount").count() == 0: return "no count box"
    await p.fill("#invHost #pcount", str(n)); await asyncio.sleep(0.3); await press(p, "#invHost #psave"); await settle(p); await asyncio.sleep(0.4); return "ok"
def api_alloc(oid, item):
    o = q1("select hq.read_orders('all', %s)", (oid,)); o = o[0] if isinstance(o, list) else (o.get("orders") or [o])[0]
    l = next(x for x in o["lines"] if (x.get("text") or "").startswith(item.split(" (")[0])); return {k: l.get(k) for k in ("alloc", "print_state", "print_src", "packed", "packed_from", "kind")}
async def screen_vs_db(p):
    scr = await p.evaluate("[...document.querySelectorAll('.nline[data-line]')].map(l => [l.dataset.line, l.className, (l.querySelector('input.npack') || {}).checked ?? null])")
    db = {r["uid"]: r for r in q("select l.uid::text uid, l.print_state ps, l.packed from hq.order_lines l join hq.orders o on o.id = l.order_id where o.status <> 'Done' and o.deleted_at is null")}
    bad = []
    for uid, cls, checked in scr:
        d = db.get(uid)
        if not d: bad.append((uid[:8], "on screen, not an open line in the database")); continue
        if ("s-packed" in cls) != d["packed"] or (checked is not None and checked != d["packed"]): bad.append((uid[:8], "packed", d["packed"], cls, checked))
        elif d["ps"] == "printed" and not d["packed"] and "s-done" not in cls: bad.append((uid[:8], "Done in the database", cls))
        elif d["ps"] == "printing" and "s-printing" not in cls and "printing" not in cls: bad.append((uid[:8], "Printing in the database", cls))
    missing = [u[:8] for u in db if u not in {s[0] for s in scr}]
    return bad, missing
