# Small Magnetic: floors, wraps and backgrounds for a magnetic enclosure are their own size with their own count.
import asyncio
from flows import *
R = Report(); BG = "Bigfoot Background Insert"
def names(oid): return [l["item"] for l in lines(oid)]
async def head(p, cust, door, days=3):
    await press(p, "#binNew"); await asyncio.sleep(0.6); await fill_head(p, cust, days=days); await press(p, '#odHost [data-enc="small"]'); await asyncio.sleep(0.4)
    doors = await p.evaluate("[...document.querySelectorAll('#odHost [data-door]')].map(b => b.dataset.door)")
    await press(p, f'#odHost [data-door="{door}"]'); await asyncio.sleep(0.4); return doors
async def flags(p, oid): return await p.evaluate("o => [...document.querySelectorAll(`.ncard[data-ob=\"${o}\"] .bvmiss`)].map(e => e.textContent)", oid)
async def main():
    rig = await Rig().start(); K = await rig.page("Kristen"); s_small = stock(BG + " (Latch, Small)")
    doors = await head(K, "ZZ Magnetic", "magnetic"); print("door choices:", doors)
    await add_item(K, BG); await add_item(K, "Mushroom Hide", None, "Cherry")
    print("form lines:", await K.evaluate("[...document.querySelectorAll('#odHost select[data-lf=\"size_code\"]')].map(s => s.dataset.l + ':' + s.options[s.selectedIndex].textContent.trim())"))
    await save_form(K); o = order("ZZ Magnetic"); m = o[-1]["id"] if o else None
    R.check("M1 a magnetic order is saved", bool(m), await K.evaluate("(document.querySelector('#odHost .savebar .errors')||{innerText:''}).innerText"))
    if not m: R.done("M"); await rig.stop(); return
    n = names(m); print("lines:", n)
    R.check("M1 on a magnetic enclosure the background insert is saved as Small Magnetic and the hide stays Small", BG + " (Magnetic, Small)" in n and MUSH in n and any("Magnetic" in (x or "") and "Enclosure" in (x or "") for x in n), n)
    um = next(l["uid"] for l in lines(m) if l["item"] == BG + " (Magnetic, Small)")
    R.check("M1 the latch-size pieces on the shelf are not offered to it: it reads Needs printing", "s-print" in (await line_class(K, um) or "") and stock(BG + " (Latch, Small)") == s_small, (await line_class(K, um), s_small))
    R.check("M1 nothing is flagged on that order", await flags(K, m) == [], await flags(K, m))
    await head(K, "ZZ Latch", "standard"); await add_item(K, BG); await save_form(K); l = order("ZZ Latch")[-1]["id"]; nl = names(l); ul = next(x["uid"] for x in lines(l) if (x["item"] or "").startswith(BG))
    R.check("M2 on a latch enclosure the same piece is saved as Small", BG + " (Latch, Small)" in nl, nl)
    await set_count(K, BG + " (Magnetic, Small)", 1); await go_tab(K, "bins"); await press(K, "#refreshBtn"); await settle(K)
    R.check("M3 one Small Magnetic piece counted in: the magnetic order gets it, and the Small count is untouched", "s-shelf" in (await line_class(K, um) or "") and stock(BG + " (Latch, Small)") == s_small and stock(BG + " (Magnetic, Small)") == 1, (await line_class(K, um), stock(BG + " (Latch, Small)"), stock(BG + " (Magnetic, Small)")))
    await tick(K, um); R.check("M3 packed: the Small Magnetic count goes to 0, Small unchanged", stock(BG + " (Magnetic, Small)") == 0 and stock(BG + " (Latch, Small)") == s_small, (stock(BG + " (Magnetic, Small)"), stock(BG + " (Latch, Small)")))
    # M4 the wrong piece for the enclosure is flagged, never changed, and fixed by picking the size
    await head(K, "ZZ Wrong Fit", "magnetic"); await add_item(K, BG, size="Small"); await save_form(K); w = order("ZZ Wrong Fit")[-1]["id"]; fl = await flags(K, w)
    R.check("M4 a Small piece on a magnetic order saves as entered and is flagged Enclosure is Magnetic", BG + " (Latch, Small)" in names(w) and any("Magnetic" in x for x in fl), (names(w), fl))
    await press(K, f'.ncard[data-ob="{w}"] [data-obedit]'); await asyncio.sleep(0.8); await K.fill('[data-f="state"]', "ZZ"); await K.keyboard.press("Tab"); await save_form(K)
    R.check("M4 opening and saving that order sizes the piece for the enclosure (Dec 5)", BG + " (Magnetic, Small)" in names(w), names(w))
    await press(K, f'.ncard[data-ob="{w}"] [data-obedit]'); await asyncio.sleep(0.8); i = await K.evaluate("[...document.querySelectorAll('#odHost select[data-lf=\"size_code\"]')].find(s => [...s.options].some(o => o.textContent.trim() === 'Small Magnetic')).dataset.l")
    await K.select_option(f'#odHost select[data-l="{i}"][data-lf="size_code"]', label="Small Magnetic"); await asyncio.sleep(0.4); await save_form(K)
    R.check("M4 picking Small Magnetic on the line clears the flag", BG + " (Magnetic, Small)" in names(w) and not any("Magnetic" in x for x in await flags(K, w)), (names(w), await flags(K, w)))
    real = await K.evaluate("[...document.querySelectorAll('.ncard .bvmiss')].filter(e => /Enclosure is/.test(e.textContent)).length"); print("real open lines flagged on the board:", real)
    want = sum(1 for o in q1("select hq.read_orders('open')") for l in o["lines"] if "Enclosure is" in (l.get("conflict") or ""))
    R.check("M5 every real open line the database flags for its enclosure shows the flag on Bin View (none is fine)", real == want, (real, want))
    bad, _ = await screen_vs_db(K); R.check("M the board matches the database", not bad, bad[:4]); R.check("no shelf count below zero", not ledger_ok(), ledger_ok())
    print("errors:", K.log["errors"][:3], K.log["console"][:3]); R.done("M"); await rig.stop()
asyncio.run(main())
