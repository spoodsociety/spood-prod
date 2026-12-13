import asyncio, json
from flows import *
# An item change keeps the marks (Dec 12). Needs migrations/20261212_item_change_keeps_marks.sql on the local copy.
R = Report()
WHITE, LAV, PINK = "Bowl Feeder (Small, White)", "Bowl Feeder (Small, Lavender (Matte))", "Mushroom Hide (Small, Pink)"
def L(uid):
    return q("""select v.inventory_name item, l.print_state ps, l.print_src src, l.packed, l.packed_from pf, l.shelf_taken st, mv.inventory_name was
                from hq.order_lines l left join hq.variants v on v.id = l.variant_id left join hq.variants mv on mv.id = l.mark_variant_id where l.uid = %s""", (uid,))[0]
def flag(oid, uid):
    o = q1("select hq.read_orders('all', %s)", (oid,)); o = o[0] if isinstance(o, list) else (o.get("orders") or [o])[0]
    return next(x for x in o["lines"] if x["uid"] == uid).get("conflict") or ""
async def open_form(p, oid):
    await press(p, f'.ncard[data-ob="{oid}"] [data-obedit]'); await asyncio.sleep(0.8)
async def recolor(p, oid, uid, color):
    await open_form(p, oid); n = q1("select line_no from hq.order_lines where uid = %s", (uid,)) - 1
    await p.select_option(f'#odHost select[data-l="{n}"][data-lf="c1"]', label=color); await asyncio.sleep(0.4); await save_form(p)
async def card_text(p, oid): return await p.evaluate("o => (document.querySelector(`.ncard[data-ob=\"${o}\"]`) || {innerText: ''}).innerText", oid)
async def to_bins(p): await p.click('nav.tabs button[data-tab="bins"]'); await asyncio.sleep(0.6)
async def print_it(p, uid, upto):
    await p.click('nav.tabs button[data-tab="print"]'); await asyncio.sleep(0.8); pr = free_printer(); ok = await assign(p, uid, pr)
    _, b = batch_of(uid)
    if not (ok and b): return None
    await view(p, "queues")
    for act in ("startBatch", "finishPrinting", "finalize")[:upto]: await batch_act(p, act, b["id"])
    await to_bins(p); return b["id"]
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen")
    b0, w0, l0 = stock(BOWL), stock(WHITE), stock(LAV)
    print("shelf at the start: Taro Purple", b0, "White", w0, "Lavender", l0)

    # ---- a Done made by hand, and a second person changing the color from a form opened earlier (the Dec 7 case)
    oid = await new_order(K, "ZZ Test Keep"); U = {l["item"]: l["uid"] for l in lines(oid)}; mush, bowl, rock = U[MUSH], U[BOWL], U[ROCK]
    Ke = await rig.page("Kelly"); await Ke.evaluate("window.__noRefresh = true"); await open_form(Ke, oid)
    await menu(K, mush, '[data-ls="printed"]'); a = L(mush)
    R.check("K0 Kristen marks the mushroom Done", (a["ps"], a["src"]) == ("printed", "bin"), a)
    n = q1("select line_no from hq.order_lines where uid = %s", (mush,)) - 1
    await Ke.select_option(f'#odHost select[data-l="{n}"][data-lf="c1"]', label="Pink"); await asyncio.sleep(0.4); await save_form(Ke); a = L(mush); f = flag(oid, mush)
    R.check("K1 Kelly changes its color in a form opened before the Done: the line is the new item", a["item"] == PINK, (a, await toast(Ke)))
    R.check("K1 ...the Done is still there", (a["ps"], a["src"], a["packed"]) == ("printed", "bin", False), a)
    R.check("K1 ...and the line is flagged with the item it was", a["was"] == MUSH and f.startswith("Was " + MUSH), (a["was"], f))
    await press(K, "#refreshBtn"); await settle(K); await asyncio.sleep(0.6); cls = await line_class(K, mush); txt = await card_text(K, oid)
    R.check("K1 Bin View shows the line Done and says what it was", "s-done" in (cls or "") and ("Was " + MUSH) in txt, (cls, " ".join(txt.split())[:300]))
    await Ke.close()
    # the flag goes when a person sets the line again
    await tick(K, mush); a = L(mush); f = flag(oid, mush)
    R.check("K2 ticking it packed keeps the Done and clears the flag", a["packed"] and a["ps"] == "printed" and a["was"] is None and "Was " not in f, (a, f))

    # ---- a line packed from the shelf
    await tick(K, bowl); a = L(bowl)
    R.check("K3 the bowl is packed from the shelf", a["packed"] and a["st"] == 1 and stock(BOWL) == b0 - 1, (a, stock(BOWL)))
    await recolor(K, oid, bowl, "White"); a = L(bowl); f = flag(oid, bowl)
    R.check("K3 color changed to one that is on the shelf: still packed, flagged", a["item"] == WHITE and a["packed"] and a["was"] == BOWL and f.startswith("Was " + BOWL), (a, f))
    R.check("K3 ...the old color's piece is back on the shelf and the new color's came off", stock(BOWL) == b0 and stock(WHITE) == w0 - 1 and (a["st"], a["pf"]) == (1, "shelf"), (stock(BOWL), b0, stock(WHITE), w0, a))
    await recolor(K, oid, bowl, "Lavender (Matte)"); a = L(bowl)
    R.check("K4 changed to a color with none on the shelf: still packed, nothing taken, no count below zero", a["item"] == LAV and a["packed"] and a["st"] == 0 and stock(WHITE) == w0 and stock(LAV) == l0 and not ledger_ok(), (a, stock(WHITE), stock(LAV)))
    R.check("K4 ...the flag still names the first item", a["was"] == BOWL, a)
    await recolor(K, oid, bowl, "Taro Purple"); a = L(bowl); f = flag(oid, bowl)
    R.check("K5 changed back to the first color: packed, flag gone, the shelf as it was after the tick", a["item"] == BOWL and a["packed"] and a["was"] is None and "Was " not in f and stock(BOWL) == b0 - 1 and (a["st"], a["pf"]) == (1, "shelf"), (a, f, stock(BOWL)))

    # ---- Needs printing pressed by a person
    await menu(K, rock, ':is([data-ls="print"], [data-ls="nostock"])'); a = L(rock); was_ps = a["ps"]  # the menu says "Change to print" when the copy of live has a free rock for this order
    R.check("K6 the rock is set to Needs printing by hand", was_ps in ("print", "nostock"), a)
    await recolor(K, oid, rock, "Light Pink"); a = L(rock)
    R.check("K6 color changed: Needs printing stays, flagged", a["item"] != ROCK and a["ps"] == was_ps and a["was"] == ROCK, a)
    await menu(K, rock, '[data-ls="printed"]'); a = L(rock)
    R.check("K6 pressing Done on it clears the flag", a["ps"] == "printed" and a["was"] is None, a)

    # ---- a line with no mark is just changed
    oid2 = await new_order(K, "ZZ Test Keep Plain"); V = {l["item"]: l["uid"] for l in lines(oid2)}
    await recolor(K, oid2, V[MUSH], "Pink"); a = L(V[MUSH])
    R.check("K7 a line with no mark: item changed, no state, no flag", a["item"] == PINK and (a["ps"], a["packed"], a["was"]) == ("", False, None) and "Was " not in flag(oid2, V[MUSH]), a)

    # ---- the plan: a finalized print stays Done; a print still on the printer is let go (Dec 5 rule)
    oid3 = await new_order(K, "ZZ Test Keep Plan"); W = {l["item"]: l["uid"] for l in lines(oid3)}
    bid = await print_it(K, W[MUSH], 3); a = L(W[MUSH])
    R.check("K8 a mushroom printed and finalized for the order is Done by the plan", bid and (a["ps"], a["src"]) == ("printed", "plan"), (bid, a))
    await recolor(K, oid3, W[MUSH], "Pink"); a = L(W[MUSH]); f = flag(oid3, W[MUSH])
    R.check("K8 color changed: still Done, flagged", a["item"] == PINK and a["ps"] == "printed" and a["was"] == MUSH and f.startswith("Was " + MUSH), (a, f))
    oid4 = await new_order(K, "ZZ Test Keep Printing"); X = {l["item"]: l["uid"] for l in lines(oid4)}
    bid4 = await print_it(K, X[MUSH], 1); a = L(X[MUSH])
    R.check("K9 a mushroom is printing for the order", bid4 and (a["ps"], a["src"]) == ("printing", "plan"), (bid4, a))
    await recolor(K, oid4, X[MUSH], "Pink"); a = L(X[MUSH]); _, b = batch_by_id(bid4)
    R.check("K9 color changed while printing: the old color's print is let go as a stock print, the line needs printing again, no flag",
            a["item"] == PINK and a["ps"] == "" and a["was"] is None and b and b["state"] == "printing" and all(not i.get("pieceId") for i in b["items"]), (a, b and [(i.get("pieceId"), i["spec"].get("color")) for i in b["items"]]))
    a = L(W[MUSH]); R.check("K9 ...and the finalized Done on the other order was not touched by that plan change", a["ps"] == "printed" and a["was"] == MUSH, a)

    # ---- a shipped order corrected afterwards moves no stock and keeps its ticks
    await tick(K, rock); await set_status(K, oid, "Done"); st = q1("select status from hq.orders where id = %s", (oid,)); sb, sw = stock(BOWL), stock(WHITE)
    o = q1("select hq.order_json(%s)", (oid,)); white_id = q1("select id from hq.variants where inventory_name = %s", (WHITE,))
    for l in o["lines"]:
        if l["uid"] == bowl: l["variant_id"] = white_id; l.pop("notion_inventory_id", None)
    o["op_id"] = "r1-done-order-fix"; res = q1("select hq.save_order(%s::jsonb, 'Kristen', 'hq')", (json.dumps(o),)); a = L(bowl)
    R.check("K10 the order is Done", st == "Done", st)
    R.check("K10 its bowl's color corrected afterwards: still packed, no stock moved", a["item"] == WHITE and a["packed"] and stock(BOWL) == sb and stock(WHITE) == sw, (a, stock(BOWL), sb, stock(WHITE), sw, res))

    bad, missing = await screen_vs_db(K)
    await press(K, "#refreshBtn"); await settle(K); await asyncio.sleep(0.8); bad, missing = await screen_vs_db(K)
    R.check("Bin View agrees with the database on every open line", not bad and not missing, (bad[:5], missing[:5]))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], K.log["console"][:3]); R.done("K"); await rig.stop()
asyncio.run(main())
