# Print Plan styles, Dec 12 2026: the dock, the add buttons and the stats line. Usage: patch_css.py <index.html> [next]
import sys
PATH = sys.argv[1]; NEXT = len(sys.argv) > 2
L = open(PATH, encoding="utf-8").read().split("\n")
def at(prefix):
    hits = [i for i, x in enumerate(L) if x.startswith(prefix)]; assert len(hits) == 1, (prefix, len(hits)); return hits[0]
def sub(prefix, old, new): i = at(prefix); assert L[i].count(old) == 1, (prefix, old); L[i] = L[i].replace(old, new)
sub("#pqHost .top{", "align-items:flex-end", "align-items:center")
L[at("#pqHost .item select{")] = "#pqHost .item .pq-add{grid-column:2;grid-row:1/span 2}"
del L[at("#pqHost select.set{")]
sub("#pqHost .ghead,#pqHost .grp>summary{", "70px 150px;", "70px 64px;")
L[at("#pqHost .compact select{")] = "#pqHost .compact .pq-add{min-height:32px;min-width:56px;padding:0 6px;font-size:.84rem}"
a = at("#pqHost .commit{"); assert L[a + 1].startswith("@media (max-width:620px){#pqHost .commit label") and L[a + 2].startswith("#pqHost .pcounts{") and L[a + 3].startswith("#pqHost .pc{")
L[a:a + 4] = r'''#pqHost .pqstats{display:flex;flex-wrap:wrap;gap:2px 16px;align-items:baseline;font-size:.88rem;color:var(--muted)}
#pqHost .pqstats b{font:800 1.1rem var(--display);color:var(--fg);font-variant-numeric:tabular-nums}
#pqHost .pqstats .warn,#pqHost .pqstats .warn b{color:var(--warn)}
#pqHost .pnotes{display:flex;flex-wrap:wrap;gap:0 10px}
#pqHost .ohead>.pq-add{align-self:center}
#pqHost .pq-add{flex:none;min-width:58px;min-height:38px;padding:0 10px;border:1.5px solid var(--field-line);background:var(--field);color:var(--fg);border-radius:999px;font:800 .95rem var(--body);cursor:pointer;white-space:nowrap}
#pqHost.armed .pq-add{border-color:var(--tc);color:var(--tc)}
#pqHost .pq-add.shelf,#pqHost.armed .pq-add.shelf{border-color:transparent;background:none;color:var(--muted);opacity:.7}
#pqHost .pq-add.on,#pqHost.armed .pq-add.on{background:color-mix(in srgb,var(--pc) 80%,#000);border-color:transparent;color:#fff;font-size:.8rem}
#pqHost .gadd,#pqHost .cadd{display:flex;justify-content:flex-end}
#pqHost .dock{position:sticky;bottom:calc(10px + env(safe-area-inset-bottom,0px));z-index:5;background:var(--surface);border-radius:24px;padding:10px 12px;display:flex;flex-direction:column;gap:8px;box-shadow:var(--bub),0 18px 36px var(--drop)}
#pqHost.armed .dock{box-shadow:inset 0 4px 0 var(--tc),var(--bub),0 18px 36px var(--drop)}
#pqHost .dock.flash .dprinters{animation:pqflash .9s}
@keyframes pqflash{0%,60%{box-shadow:0 0 0 3px var(--accent)}100%{box-shadow:0 0 0 3px transparent}}
#pqHost .dprinters{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;border-radius:999px}
#pqHost .dp{min-width:0;min-height:42px;padding:0 8px;border:1.5px solid var(--pc);background:transparent;color:var(--pc);border-radius:999px;font:700 .88rem var(--body);cursor:pointer;display:inline-flex;gap:6px;align-items:center;justify-content:center;white-space:nowrap;overflow:hidden}
#pqHost .dp i{font:600 max(12px,.72rem) var(--body);opacity:.85}
#pqHost .dp[aria-pressed="true"]{background:color-mix(in srgb,var(--pc) 80%,#000);border-color:transparent;color:#fff}
#pqHost .dhead{display:flex;gap:8px;align-items:center}
#pqHost .dhead .pq-btn.accent{min-width:104px}
#pqHost .dsum{flex:1;min-width:0;min-height:42px;border:0;background:var(--n-col);color:var(--fg);border-radius:999px;padding:0 14px;display:flex;gap:10px;align-items:center;font:600 .9rem var(--body);cursor:pointer;white-space:nowrap;overflow:hidden;text-align:left}
#pqHost .dsum b{color:var(--tc)}
#pqHost .dsum .dname{overflow:hidden;text-overflow:ellipsis;min-width:0}
#pqHost .dsum i{margin-left:auto;font-style:normal;color:var(--muted)}
#pqHost .dsum.off{color:var(--muted);cursor:default}
#pqHost .dbody{display:flex;flex-direction:column;gap:6px;max-height:46vh;overflow:auto;padding:2px}
#pqHost .dr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;align-items:center;padding:4px 2px;border-bottom:1px dashed var(--line);font-size:.9rem}
#pqHost .dn{display:flex;flex-direction:column;min-width:0}
#pqHost .dq{display:inline-flex;gap:4px;align-items:center}
#pqHost .dq button{width:38px;height:38px;border-radius:999px;border:1px solid var(--field-line);background:var(--field);color:var(--fg);font:800 1rem var(--body);cursor:pointer}
#pqHost .dq button:disabled{opacity:.35;cursor:not-allowed}
#pqHost .dq button.dx{border-color:transparent;background:none;color:var(--muted)}
#pqHost .dq input{width:3.4em;text-align:center;padding:6px 4px;border-radius:12px}
#pqHost .df{display:flex;justify-content:space-between;gap:10px;align-items:center;width:100%;min-height:42px;padding:4px 10px;border:0;border-bottom:1px dashed var(--line);background:none;color:inherit;font:inherit;font-size:.9rem;text-align:left;cursor:pointer}
#pqHost .df:hover,#pqHost .df:last-child{background:var(--n-col);border-radius:12px}
#pqHost #dFind{width:100%}
@media (max-width:620px){#pqHost .dp .w,#pqHost .dp i{display:none}#pqHost .dp.run b::after{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:currentColor;margin-left:5px;vertical-align:middle}#pqHost .dhead .pq-btn.mini{padding:0 10px;min-height:40px}#pqHost .dsum .dname,#pqHost .dsum b,#pqHost .dsum .w{display:none}#pqHost .dsum{padding:0 12px;gap:6px}#pqHost .dhead .pq-btn.accent{min-width:96px}}
body:has(#tab-print:not([hidden])) .toast{bottom:auto;top:calc(10px + env(safe-area-inset-top,0px))}'''.split("\n")
if NEXT:
    L[at("#pqHost .pqline>select{")] = "#pqHost .pqline>.pq-add{grid-column:3;grid-row:1;align-self:start;min-height:34px}"
    sub("@media (pointer:coarse),(max-width:620px){#pqHost .pqline>select", "#pqHost .pqline>select,#pqHost .pqcard .allto select{min-height:40px}", "#pqHost .pqline>.pq-add{min-height:40px}")
else:
    L[at("#pqHost .newstock{"):at("#pqHost .newstock{") + 1] = ["#pqHost .newstock{align-self:flex-start}", "#pqHost .lanehist{align-self:flex-start}"]
open(PATH, "w", encoding="utf-8").write("\n".join(L)); print("styles patched", PATH)
