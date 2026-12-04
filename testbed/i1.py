import asyncio
from flows import *
R = Report(); ONE_M = (("Mushroom Hide", None, "Cherry"),)
def S(oid, i=0): l = lines(oid)[i]; return (l["ps"], l["src"], l["packed"], l["pf"], l["st"])
async def main():
    rig = await Rig().start(); P = await rig.page("Kelly", viewport=(390, 844))
    # phone-sized screen: the same flow with real presses
    b0 = stock(BOWL); oid = await new_order(P, "ZZ Phone Order"); R.check("I1 phone: an order entered on a phone-sized screen is saved with its three lines", oid and len(lines(oid)) == 3, await P.evaluate("(document.querySelector('#odHost .savebar .errors')||{innerText:''}).innerText"))
    if oid:
        U = {l["item"]: l["uid"] for l in lines(oid)}
        h1 = await tick(P, U[BOWL]); R.check("I1 phone: the tick lands and the bowl is packed from the shelf", h1 and line(oid, BOWL)["packed"] and stock(BOWL) == b0 - 1, (h1, line(oid, BOWL), stock(BOWL)))
        await menu(P, U[MUSH], '[data-ls="printed"]'); R.check("I1 phone: Done from the line menu is saved", line(oid, MUSH)["ps"] == "printed", line(oid, MUSH))
        h2 = await tick(P, U[MUSH]); R.check("I1 phone: that line ticks packed", h2 and line(oid, MUSH)["packed"], (h2, line(oid, MUSH)))
        h3 = await tick(P, U[BOWL]); R.check("I1 phone: untick puts the bowl back", h3 and not line(oid, BOWL)["packed"] and stock(BOWL) == b0, (h3, stock(BOWL)))
        await set_status(P, oid, "Packing"); R.check("I1 phone: status change saves and keeps the marks", q1("select status from hq.orders where id=%s", (oid,)) == "Packing" and line(oid, MUSH)["packed"], (q1("select status from hq.orders where id=%s", (oid,)), await toast(P)))
    # take from another order
    K = await rig.page("Kristen"); a = await new_order(K, "ZZ Give", ONE_M, days=6); b = await new_order(K, "ZZ Take", ONE_M, days=1); ua, ub = lines(a)[0]["uid"], lines(b)[0]["uid"]
    await menu(K, ua, '[data-ls="printed"]'); await menu(K, ub, "[data-take]"); await asyncio.sleep(0.6)
    print("   take dialog:", await K.evaluate("(() => { const m = document.querySelector('.obmodal'); return m ? m.innerText.replace(/\\s+/g, ' ').slice(0, 260) + ' :: ' + [...m.querySelectorAll('button')].map(b => b.textContent.trim().slice(0, 24) + '[' + Object.keys(b.dataset).join(',') + ']').join(' | ') : 'no dialog'; })()"))
    cand = await K.evaluate("(() => { const m = document.querySelector('.obmodal'); if (!m) return null; const b = [...m.querySelectorAll('button')].find(b => !('no' in b.dataset) && !('close' in b.dataset)); if (!b) return null; b.setAttribute('data-testpick', '1'); return b.textContent.trim().slice(0, 40); })()")
    if cand:
        await press(K, '.obmodal [data-testpick]'); await asyncio.sleep(0.4)
        if await K.locator('.obmodal [data-yes]').count(): await press(K, '.obmodal [data-yes]')
        await settle(K); await asyncio.sleep(0.5); print("   after take: giver", S(a), "| taker", S(b), "| toast:", await toast(K))
        R.check("I2 Take from another order: the taker's line is Done and the giver's goes back to needing a print", S(b)[0] == "printed" and S(a)[0] in ("print", "nostock", ""), (S(a), S(b)))
        R.check("I2 ...and both screens' lines match the database", (await screen_vs_db(K))[0] == [], (await screen_vs_db(K))[0][:4])
    else: R.check("I2 Take from another order offers the other order's printed piece", False, "no candidate button")
    print("errors P:", P.log["errors"][:3], P.log["console"][:3], "K:", K.log["errors"][:3], K.log["console"][:3]); R.done("I"); await rig.stop()
asyncio.run(main())
