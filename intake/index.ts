import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";

// Spood Production: turns a sale waiting in the "sales not entered" box into an order with every piece filled in.
// The mapping rules are rules.js (the same file the Etsy Read Test page runs), kept in hq_private.intake_rules so a rule
// change needs no redeploy. Routes (all need x-sync-key):
//   /intake/run        read the box; make an order for each sale the rules read in full; leave the rest with the reason
//   /intake/run?dry=1  the same reading, nothing written
//   /intake/map        POST {sources:[...]}: how the rules read those sales; nothing read from or written to the box

const db = createClient(Deno.env.get("SUPABASE_URL") ?? "", Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "", { db: { schema: "hq" }, auth: { persistSession: false } });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

// deno-lint-ignore no-explicit-any
type Any = any;

async function rules(): Promise<Any> {
  const { data, error } = await db.rpc("intake_rules_get");
  if (error) throw new Error("rules read: " + error.message);
  if (!data || !data.source) throw new Error("no mapping rules are loaded");
  const g = globalThis as Any;
  delete g.SpoodRead;
  new Function(data.source)();
  if (!g.SpoodRead || typeof g.SpoodRead.readItem !== "function") throw new Error("the mapping rules did not load");
  return { R: g.SpoodRead, loaded: { version: data.version, md5: data.md5 } };
}

function mapSale(R: Any, s: Any) {
  const lines: Any[] = [], problems: string[] = [], said: string[] = [], colls: string[] = [], checks: string[] = [];
  const items = Array.isArray(s.items) ? s.items : [];
  items.forEach((it: Any, i: number) => {
    const title = String(R.decode(it.title ?? "")).slice(0, 90);
    const tx = { t: it.title ?? "", l: it.listing_id ?? "", q: it.qty, o: Array.isArray(it.variations) ? it.variations : [] };
    said.push([title, ...tx.o.map((v: Any) => R.decode(v[1])), it.personalization ? R.decode(it.personalization) : ""].filter(Boolean).join(" - ") + ((+it.qty || 1) > 1 ? " x" + it.qty : ""));
    const c = R.collection(tx); if (c && !colls.includes(c)) colls.push(c);
    for (const l of R.readItem(tx)) {
      if (l.flag === "norule" || l.flag === "owner") problems.push(`Item ${i + 1} (${title.slice(0, 60)}): ${l.why}`);
      // What the rule could not line up with the sale's own details goes on the order as a flag (Frankie, Dec 17).
      for (const c of (Array.isArray(l.check) ? l.check : [])) checks.push((items.length > 1 ? `Item ${i + 1}: ` : "") + String(c).slice(0, 160));
      const note = [l.note, l.flag === "guess" ? "Not confirmed: " + l.why : ""].filter(Boolean).join(" · ");
      lines.push({ qty: l.qty, text: l.text, note: note || null, item_no: i + 1 });
    }
    if (it.personalization && String(it.personalization).trim()) checks.push((items.length > 1 ? `Item ${i + 1}: ` : "") + "Buyer typed: " + String(R.decode(it.personalization)).trim().slice(0, 160));
  });
  if (s.note && String(s.note).trim()) checks.push("Buyer left a note");
  if (!items.length) problems.push("The sale has no items");
  const order = {
    customer: s.buyer ?? "", order_date: s.order_date ?? "", ship_by: s.ship_by ?? "", state: s.state ?? "",
    ship_type: /express|priority|expedit/i.test(s.shipping ?? "") ? "Express" : "Standard",
    notes: said.join("\n"), summary: s.note ?? "", collections: colls, lines, rules: R.VERSION,
    important: checks.length ? checks.map((c) => "Check: " + c).join("\n") : null,
  };
  return { order, problems, checks };
}

const who = (s: Any) => ({ platform: s.platform, number: s.number, buyer: s.buyer });

async function run(dry: boolean) {
  const { R, loaded } = await rules();
  const pend = await db.rpc("intake_pending");
  if (pend.error) throw new Error("box read: " + pend.error.message);
  const out: Any = { rules: R.VERSION, loaded, dry, seen: 0, created: [], left: [] };
  for (const s of (pend.data ?? []) as Any[]) {
    out.seen++;
    const m = mapSale(R, s);
    if (m.problems.length) {
      if (!dry) await db.rpc("intake_set_problems", { p_source_id: s.id, p_problems: m.problems });
      out.left.push({ ...who(s), why: m.problems }); continue;
    }
    if (dry) { out.created.push({ ...who(s), lines: m.order.lines, collections: m.order.collections, ship_type: m.order.ship_type, checks: m.checks }); continue; }
    const r = await db.rpc("intake_create_order", { p_source_id: s.id, p_order: m.order, p_by: "nightly" });
    if (r.error) out.left.push({ ...who(s), why: [r.error.message] });
    else if (!r.data?.ok) out.left.push({ ...who(s), why: [r.data?.problem ?? r.data?.skipped ?? "not created"] });
    else out.created.push({ ...who(s), order_id: r.data.order_id, lines: m.order.lines.length, buyer_note: !!s.note, checks: m.checks, not_confirmed: m.order.lines.filter((l: Any) => /Not confirmed/.test(l.note ?? "")).length });
  }
  if (!dry) { const lg = await db.rpc("intake_log", { p_kind: "intake_run", p_data: out }); if (lg.error) out.log_error = lg.error.message; }
  return out;
}

Deno.serve(async (req: Request) => {
  let route = "";
  try {
    const url = new URL(req.url);
    route = url.pathname.replace(/\/+$/, "").split("/").pop() ?? "";
    const k = await db.rpc("etsy_sync_key");
    const given = req.headers.get("x-sync-key") ?? "";
    if (k.error || !k.data || given.length < 32 || given !== k.data) return json({ error: "Not allowed." }, 401);
    if (route === "run") return json(await run(url.searchParams.get("dry") === "1"));
    if (route === "map") {
      const body = await req.json().catch(() => ({}));
      const { R, loaded } = await rules();
      return json({ rules: R.VERSION, loaded, sales: ((body?.sources ?? []) as Any[]).map((s) => ({ ...who(s), ...mapSale(R, s) })) });
    }
    return json({ error: "Not found." }, 404);
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    if (route === "run") { try { await db.rpc("intake_log", { p_kind: "intake_run_failed", p_data: { problem: msg } }); } catch (_) { /* nothing else to tell */ } }
    return json({ error: msg }, 500);
  }
});
