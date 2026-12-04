import asyncio
from rigdb import *
async def main():
    rig = await Rig().start(); p = await rig.page("Kristen")
    print("cards:", await p.locator(".ncard").count(), "lines:", await p.locator(".nline").count())
    print("calls:", await p.evaluate("window.__calls.map(c => c.fn + ':' + (c.error || 'ok') + ':' + c.ms).join(' ')"))
    print("errors:", p.log["errors"][:5], p.log["console"][:5])
    print("db open orders:", q1("select count(*) from hq.orders where status <> 'Done' and deleted_at is null"))
    await rig.stop()
asyncio.run(main())
