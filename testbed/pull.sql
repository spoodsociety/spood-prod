-- Read-only. Run each query on live (hkllbpipcfzzppbgkzrh) with the Supabase connector's execute_sql.
-- Each result is saved to a file by the session; parse.py turns it into the JSON that build.py reads.

-- 1. schema  ->  ddl_raw.json
select jsonb_build_object(
 'seqs', (select jsonb_agg(jsonb_build_object('n', c.relname, 'last', (select last_value from pg_sequences s where s.schemaname='hq' and s.sequencename=c.relname))) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='hq' and c.relkind='S'),
 'tables', (select jsonb_agg(jsonb_build_object('n', c.relname, 'cols', (select jsonb_agg(jsonb_build_object('n', a.attname, 't', format_type(a.atttypid,a.atttypmod), 'nn', a.attnotnull, 'def', pg_get_expr(d.adbin,d.adrelid), 'ident', a.attidentity, 'gen', a.attgenerated) order by a.attnum) from pg_attribute a left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum where a.attrelid=c.oid and a.attnum>0 and not a.attisdropped))) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='hq' and c.relkind='r'),
 'cons', (select jsonb_agg(jsonb_build_object('t', k.conrelid::regclass::text, 'n', k.conname, 'k', k.contype, 'def', pg_get_constraintdef(k.oid)) order by case k.contype when 'p' then 0 when 'u' then 1 when 'f' then 3 else 2 end) from pg_constraint k join pg_namespace n on n.oid=k.connamespace where n.nspname='hq' and k.conrelid<>0),
 'idx', (select jsonb_agg(pg_get_indexdef(i.indexrelid)) from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='hq' and not exists (select 1 from pg_constraint k where k.conindid=i.indexrelid)),
 'views', (select jsonb_agg(jsonb_build_object('n', c.relname, 'def', pg_get_viewdef(c.oid, true)) order by c.oid) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='hq' and c.relkind='v'),
 'funcs', (select jsonb_agg(pg_get_functiondef(p.oid) order by p.oid) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='hq' and p.prokind in ('f','p')),
 'trigs', (select jsonb_agg(pg_get_triggerdef(t.oid) order by t.tgname) from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='hq' and not t.tgisinternal)
) ddl;

-- 2. every table except orders, their lines, the histories and the waitlist  ->  data_rest.json
select jsonb_build_object(
'colors',(select jsonb_agg(to_jsonb(x)) from hq.colors x),'products',(select jsonb_agg(to_jsonb(x)) from hq.products x),'variants',(select jsonb_agg(to_jsonb(x)) from hq.variants x),'app_state',(select jsonb_agg(to_jsonb(x)) from hq.app_state x),'daily_log',(select jsonb_agg(to_jsonb(x)) from hq.daily_log x),'plan_stock',(select jsonb_agg(to_jsonb(x)) from hq.plan_stock x),'print_runs',(select jsonb_agg(to_jsonb(x)) from hq.print_runs x),'collections',(select jsonb_agg(to_jsonb(x)) from hq.collections x),'line_aliases',(select jsonb_agg(to_jsonb(x)) from hq.line_aliases x),'allowed_users',(select jsonb_agg(to_jsonb(x)) from hq.allowed_users x),'color_schemes',(select jsonb_agg(to_jsonb(x)) from hq.color_schemes x),'product_sizes',(select jsonb_agg(to_jsonb(x)) from hq.product_sizes x),'source_orders',(select jsonb_agg(to_jsonb(x)) from hq.source_orders x),'website_daily',(select jsonb_agg(to_jsonb(x)) from hq.website_daily x),'kit_components',(select jsonb_agg(to_jsonb(x)) from hq.kit_components x),'order_name_map',(select jsonb_agg(to_jsonb(x)) from hq.order_name_map x),'product_colors',(select jsonb_agg(to_jsonb(x)) from hq.product_colors x),'voucher_tracker',(select jsonb_agg(to_jsonb(x)) from hq.voucher_tracker x),'collection_pieces',(select jsonb_agg(to_jsonb(x)) from hq.collection_pieces x),'order_stock_moves',(select jsonb_agg(to_jsonb(x)) from hq.order_stock_moves x),'inventory_movements',(select jsonb_agg(to_jsonb(x)) from hq.inventory_movements x),'product_alias_proposals',(select jsonb_agg(to_jsonb(x)) from hq.product_alias_proposals x)) data;

-- 3. orders and their lines  ->  data_orders.json
select jsonb_build_object('orders', (select jsonb_agg(to_jsonb(x)) from hq.orders x), 'order_lines', (select jsonb_agg(to_jsonb(x)) from hq.order_lines x)) data;

-- Proof that the local copy is live: run on both and compare. (Left out: app_ops, order_history, saved_ops, app_log,
-- waitlist. read_orders('all') differs for that reason; the open orders are identical.)
select md5(string_agg(md5(pg_get_functiondef(p.oid)), ',' order by p.proname, pg_get_function_identity_arguments(p.oid))) functions, count(*) n,
       (select md5(jsonb_agg(to_jsonb(r) - 'updated_at' order by r.id)::text) from hq.inventory_rows() r) inventory,
       md5(hq.read_orders('open')::text) open_orders, md5(hq.catalog_options()::text) catalog, md5(hq.read_collections()::text) collections,
       (select md5(value::text) from hq.app_state where key='printplan2/main') plan
from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='hq' and p.prokind in ('f','p');
