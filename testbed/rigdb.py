import asyncio, json, sys, subprocess, os, psycopg
from psycopg.rows import dict_row
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ADMIN = "host=127.0.0.1 port=54329 user=postgres dbname=postgres"; RUN = "host=127.0.0.1 port=54329 user=postgres dbname=spood_run"
def reset():
    with psycopg.connect(ADMIN, autocommit=True) as c:
        c.execute("select pg_terminate_backend(pid) from pg_stat_activity where datname in ('spood_run','spood_base') and pid <> pg_backend_pid()")
        c.execute("drop database if exists spood_run"); c.execute("create database spood_run template spood_base"); c.execute("alter database spood_run set timezone='UTC'")
def q(sql, params=None):
    with psycopg.connect(RUN, row_factory=dict_row, autocommit=True) as c:
        cur = c.execute(sql, params); return cur.fetchall() if cur.description else []
def q1(sql, params=None):
    r = q(sql, params); return (list(r[0].values())[0] if r else None)
class Rig:
    async def start(self, repo=None, port=8770, fresh=True):
        repo = repo or os.path.dirname(HERE)
        if fresh: reset()
        self.port = port; self.srv = subprocess.Popen([sys.executable, os.path.join(HERE, "dbserve.py"), repo, HERE, str(port), "spood_run"], stdout=subprocess.DEVNULL, stderr=open(os.path.join(HERE, "srv_err.txt"), "w"), stdin=subprocess.DEVNULL); await asyncio.sleep(0.8)
        self.pw = await async_playwright().start(); self.br = await self.pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"]); self.stub = open(os.path.join(HERE, "stubdb.js")).read(); return self
    async def page(self, name="Kristen", path=None, viewport=(1500, 950), tab="bins"):
        path = path or os.environ.get("APP_PATH", "/")
        ctx = await self.br.new_context(viewport={"width": viewport[0], "height": viewport[1]}); page = await ctx.new_page(); page.log = {"errors": [], "console": []}
        page.on("pageerror", lambda e: page.log["errors"].append(str(e))); page.on("console", lambda m: page.log["console"].append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        body = self.stub.replace("__NAME__", name)
        await page.route("**/cdn.jsdelivr.net/**", lambda r: r.fulfill(status=200, content_type="application/javascript", body=body))
        await page.goto(f"http://127.0.0.1:{self.port}{path}"); await page.wait_for_function("window.__calls && window.__calls.some(c => c.fn === 'read_orders' && c.ms != null)", timeout=20000); await asyncio.sleep(1.0)
        if tab: await page.click(f'nav.tabs button[data-tab="{tab}"]'); await asyncio.sleep(0.4)
        return page
    async def stop(self):
        await self.br.close(); await self.pw.stop(); self.srv.terminate()
# real mouse press on an element (scrolled to the middle first), the way a finger or mouse does it
async def press(page, sel, hold=0.06, nth=0):
    loc = page.locator(sel).nth(nth)
    if await page.locator(sel).count() <= nth: print('   (no such control: ' + sel[:90] + ')', flush=True); return False
    await loc.evaluate("e => e.scrollIntoView({block:'center', inline:'center'})"); await asyncio.sleep(0.05)
    b = await loc.bounding_box()
    if not b: return False
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    hit = await page.evaluate("([x,y,s,n]) => { const t = document.elementFromPoint(x,y); const want = document.querySelectorAll(s)[n]; return !!t && (t === want || want.contains(t) || t.contains(want)); }", [x, y, sel, nth])
    await page.mouse.move(x, y); await page.mouse.down(); await asyncio.sleep(hold); await page.mouse.up(); return hit
async def settle(page, t=6.0):
    # wait until no call is in flight
    for _ in range(int(t / 0.1)):
        if await page.evaluate("window.__calls.every(c => c.ms != null)"): break
        await asyncio.sleep(0.1)
    await asyncio.sleep(0.35)
class Report:
    def __init__(self): self.rows = []
    def check(self, name, cond, detail=""):
        self.rows.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (("  :: " + str(detail)[:400]) if (detail != "" and not cond) else ""), flush=True)
    def done(self, label): print(f"== {label}: {sum(1 for _, v in self.rows if v)} of {len(self.rows)} passed", flush=True)
