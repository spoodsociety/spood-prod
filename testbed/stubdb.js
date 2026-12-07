// Stand-in for supabase-js that sends every call to the local database server. No rules live here.
const NAME = "__NAME__"; const calls = (window.__calls = []); window.__delay = 120; window.__fail = {}; window.__offline = false;
export function createClient() {
  return { channel(name) { const bc = new BroadcastChannel("stub-" + name); const hs = []; bc.onmessage = (e) => { if (window.__nolive) return; hs.filter((h) => h.event === e.data.event).forEach((h) => h.cb(e.data)); };
      const ch = { on(type, f, cb) { hs.push({ event: f.event, cb }); return ch; }, subscribe(cb) { setTimeout(() => cb && cb(window.__nolive ? "CHANNEL_ERROR" : "SUBSCRIBED"), 0); return ch; }, send(m) { (window.__pings = window.__pings || []).push(m); bc.postMessage(m); return Promise.resolve("ok"); } }; return ch; },
    auth: { getSession: async () => ({ data: { session: { user: { email: NAME.toLowerCase() + "@example.com", user_metadata: { name: NAME } } } } }), onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; }, signOut: async () => ({}) },
    async rpc(fn, args) {
      const rec = { fn, args: JSON.parse(JSON.stringify(args || {})), at: Date.now() }; calls.push(rec); let out;
      try {
        if (window.__offline) throw new TypeError("Failed to fetch");
        const h = { "Content-Type": "application/json", "x-delay": String(window.__delay), "x-user": NAME.toLowerCase() + "@example.com" };
        const f = window.__fail[fn]; if (f) { h["x-fail"] = f.message || "boom"; if (f.once) delete window.__fail[fn]; }
        const r = await fetch("/__rpc/" + fn, { method: "POST", headers: h, body: JSON.stringify(args || {}) }); const j = await r.json();
        out = r.ok ? { data: j, error: null } : { data: null, error: j };
      } catch (e) { out = { data: null, error: { message: "TypeError: Failed to fetch", details: String(e), hint: "", code: "" } }; }
      rec.ms = Date.now() - rec.at; rec.error = out.error && out.error.message; rec.data = out.data; return out; } };
}
