-- Dec 14, 2026. Frankie: "can you make the version a link to the change history".
-- The card's "v5" opens the order's saves, newest first. hq.order_history already keeps each save's before and after
-- (save_order, rematch_open_lines, data fixes made from a session); nothing read it from the app. This is the read.
-- Read only: no table, trigger or existing function changes. A deleted order still answers, so its history can be read.
create or replace function hq.read_order_history(p_id text)
 returns jsonb
 language sql
 stable security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
  select jsonb_build_object(
    'id', o.id, 'version', o.version, 'created_at', o.created_at,
    'rows', coalesce((select jsonb_agg(jsonb_build_object('id', h.id, 'at', h.at, 'by_user', h.by_user, 'source', h.source, 'before', h.before, 'after', h.after) order by h.id)
                      from hq.order_history h where h.order_id = o.id), '[]'::jsonb))
  from hq.orders o
  where o.id = lower(p_id)
$function$;
revoke all on function hq.read_order_history(text) from public, anon;
grant execute on function hq.read_order_history(text) to authenticated;
