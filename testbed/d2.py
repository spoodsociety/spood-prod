import asyncio
from flows import *
R = Report(); WHITE = "Bowl Feeder (Small, White)"
TWO = (("Bowl Feeder", None, None), ("Bowl Feeder", None, "White"))
SIX = tuple(("Bowl Feeder", None, c) for c in (None, "White", None, "White", None, "White"))
def st(oid): return [(l["packed"], l["pf"], l["st"]) for l in lines(oid)]
async def boxes(p, oid): return await p.evaluate("o => [...document.querySelectorAll(`.ncard[data-ob=\"${o}\"] input.npack`)].map(b => b.checked)", oid)
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); L = await rig.page("Kelly")
    t0, w0 = stock(BOWL), stock(WHITE)
    # D5 same box, two people, Kelly's board out of date
    o5 = await new_order(K, "ZZ Twice", TWO); u = [l["uid"] for l in lines(o5)]; await press(L, "#refreshBtn"); await settle(L)
    await tick(K, u[0]); seen = await line_class(L, u[0]); hit = await tick(L, u[0]); l = lines(o5)[0]
    print("Kelly saw:", seen, "| hit:", hit, "| her board after:", await line_class(L, u[0]), "| toast:", await toast(L))
    R.check("D5 Kelly ticks a box Kristen ticked a second ago: packed once, one piece off the shelf", l["packed"] and l["st"] == 1 and stock(WHITE) == w0 - 1, (l["packed"], l["st"], stock(WHITE), w0))
    R.check("D5 Kelly's board ends up showing it packed", "s-packed" in (await line_class(L, u[0]) or ""), await line_class(L, u[0]))
    # D6 different lines at the same moment
    o6 = await new_order(K, "ZZ Same Time", TWO); v = [l["uid"] for l in lines(o6)]; await press(L, "#refreshBtn"); await settle(L)
    await asyncio.gather(press(K, f'input.npack[data-pack="{v[0]}"]'), press(L, f'input.npack[data-pack="{v[1]}"]')); await settle(K); await settle(L)
    R.check("D6 two people tick two lines of one order at the same moment: both packed in the database", [x[0] for x in st(o6)] == [True, True], st(o6))
    await press(K, "#refreshBtn"); await settle(K); await press(L, "#refreshBtn"); await settle(L)
    R.check("D6 both screens show both packed after a refresh", await boxes(K, o6) == [True, True] and await boxes(L, o6) == [True, True], (await boxes(K, o6), await boxes(L, o6)))
    # D8 six quick ticks on a slow connection
    o8 = await new_order(K, "ZZ Fast Six", SIX); w = [l["uid"] for l in lines(o8)]; tb, wb = stock(BOWL), stock(WHITE)
    await K.evaluate("window.__delay = 900")
    for x in w: await press(K, f'input.npack[data-pack="{x}"]', hold=0.05); await asyncio.sleep(0.12)
    await settle(K, 20); await asyncio.sleep(1.0)
    R.check("D8 six ticks 0.2 s apart on a slow connection: all six packed in the database", [x[0] for x in st(o8)] == [True] * 6, st(o8))
    R.check("D8 the shelf went down by exactly six", (tb - stock(BOWL)) + (wb - stock(WHITE)) == 6, (tb, stock(BOWL), wb, stock(WHITE)))
    R.check("D8 the screen shows six ticks and no error", await boxes(K, o8) == [True] * 6 and await K.locator(f'.ncard[data-ob="{o8}"] .lerr').count() == 0, await boxes(K, o8))
    # D9 tick and untick the same box quickly on a slow connection
    o9 = await new_order(K, "ZZ Double Tap", TWO); z = [l["uid"] for l in lines(o9)]
    await press(K, f'input.npack[data-pack="{z[0]}"]'); await asyncio.sleep(0.25); await press(K, f'input.npack[data-pack="{z[0]}"]'); await settle(K, 20); await asyncio.sleep(1.2)
    d, s = lines(o9)[0]["packed"], (await boxes(K, o9))[0]
    R.check("D9 a double tap on one box: the screen and the database agree afterwards", d == s, ("database", d, "screen", s, await K.evaluate("o => [...document.querySelectorAll(`.ncard[data-ob=\"${o}\"] .lerr`)].map(e => e.textContent)", o9)))
    await K.evaluate("window.__delay = 120")
    # D10 no connection
    await K.evaluate("window.__offline = true"); bb = stock(WHITE); await press(K, f'input.npack[data-pack="{z[1]}"]'); await settle(K); await asyncio.sleep(0.6)
    err = await K.evaluate("u => (document.querySelector(`.nline[data-line=\"${u}\"] .lerr`) || {textContent: ''}).textContent", z[1]); bx = (await boxes(K, o9))[1]
    R.check("D10 a tick with no connection: nothing saved, the box goes back, and the line says why", lines(o9)[1]["packed"] is False and stock(WHITE) == bb and bx is False and len(err) > 3, (bx, err, await toast(K)))
    print("   offline message:", err, "| toast:", await toast(K))
    await K.evaluate("window.__offline = false"); await tick(K, z[1])
    R.check("D10 back online, the same tick saves", lines(o9)[1]["packed"] and stock(WHITE) == bb - 1, (lines(o9)[1], stock(WHITE)))
    # D11 the database refuses
    await K.evaluate("window.__fail.set_line_state = { message: 'TEST: the database said no', once: true }"); await press(K, f'input.npack[data-pack="{z[1]}"]'); await settle(K); await asyncio.sleep(0.5)
    err = await K.evaluate("u => (document.querySelector(`.nline[data-line=\"${u}\"] .lerr`) || {textContent: ''}).textContent", z[1])
    R.check("D11 an untick the database refuses: still packed in both places and the error is on the line", lines(o9)[1]["packed"] and (await boxes(K, o9))[1] is True and "said no" in err, (err, await boxes(K, o9)))
    R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors K:", K.log["errors"][:3], [c for c in K.log["console"] if "TEST" not in c and "Failed to" not in c][:3], "L:", L.log["errors"][:3]); R.done("D"); await rig.stop()
asyncio.run(main())
