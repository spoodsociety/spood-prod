# Serves the app's files and answers its function calls from the local database, the way Supabase's API does.
import http.server, socketserver, os, sys, json, time, threading, psycopg
from psycopg.rows import dict_row
ROOT, HERE, PORT, DB = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
DSN = f"host=127.0.0.1 port=54329 user=postgres dbname={DB}"
SIG = {}
def sig(fn):
    if fn not in SIG:
        with psycopg.connect(DSN) as c:
            r = c.execute("select p.proargnames, (select array_agg(format_type(t, null) order by o) from unnest(p.proargtypes::oid[]) with ordinality x(t, o)) types, p.proretset, format_type(p.prorettype, null) ret from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = %s", (fn,)).fetchall()
        SIG[fn] = r[0] if len(r) == 1 else None
    return SIG[fn]
def call(fn, args, user):
    s = sig(fn)
    if not s: return 404, {"code": "PGRST202", "message": f"Could not find the function hq.{fn} in the schema cache"}
    names, types, retset, ret = s; names = (names or [])[: len(types or [])]; tmap = dict(zip(names, types or []))
    parts, vals = [], []
    for k, v in args.items():
        if k not in tmap: return 404, {"code": "PGRST202", "message": f"Could not find the function hq.{fn}({', '.join(args)}) in the schema cache"}
        t = tmap[k]
        if v is not None and not t.endswith("[]") and (t in ("jsonb", "json") or isinstance(v, (dict, list))): v = json.dumps(v)
        parts.append(f'"{k}" := %s::{t}'); vals.append(v)
    inner = f"hq.{fn}({', '.join(parts)})"
    sql = f"select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from {inner} t" if retset else (f"select {inner}" if ret == "void" else f"select to_jsonb({inner})")
    try:
        with psycopg.connect(DSN) as c:
            c.execute("select set_config('request.jwt.claims', %s, true), set_config('statement_timeout', '8000', true)", (json.dumps({"sub": "00000000-0000-4000-8000-000000000001", "role": "authenticated", "email": user}),))
            r = c.execute(sql, vals).fetchone()[0]
        return 200, (None if ret == "void" else r)
    except psycopg.Error as e:
        d = e.diag
        return 400, {"code": e.sqlstate, "message": d.message_primary, "details": d.message_detail, "hint": d.message_hint}
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = path.split('?')[0]
        if p.startswith('/__h/'): return os.path.join(HERE, p[len('/__h/'):])
        return os.path.join(ROOT, p.lstrip('/')) if not p.endswith('/') else os.path.join(ROOT, p.lstrip('/'), 'index.html')
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0); body = json.loads(self.rfile.read(n) or b'{}')
        fn = self.path.split('/__rpc/')[-1].split('?')[0]
        time.sleep(float(self.headers.get('x-delay') or 0) / 1000)
        if self.headers.get('x-fail'): code, out = 500, {"code": "XX000", "message": self.headers.get('x-fail')}
        else: code, out = call(fn, body, self.headers.get('x-user') or 'tester@example.com')
        b = json.dumps(out).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def end_headers(self): self.send_header('Cache-Control', 'no-store'); super().end_headers()
    def log_message(self, *a): pass
socketserver.ThreadingTCPServer.allow_reuse_address = True; socketserver.ThreadingTCPServer.daemon_threads = True
socketserver.ThreadingTCPServer(('127.0.0.1', PORT), H).serve_forever()
