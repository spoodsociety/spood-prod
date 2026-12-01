-- "Small Magnetic" is a size (Frankie, Nov 30 2026).
-- The magnetic enclosure is larger inside than the latch one, so a floor, floor wrap or background insert made for it is a
-- different size from the Small that fits the latch enclosure. It is recorded as what it is: one more size of the item, with its
-- own shelf count, its own need to print, and its own print time, filament and magnets (all of which already live on the size).
--
-- 1. The 18 floors, wraps and background inserts get the size "Small Magnetic" (code small-magnetic).
-- 2. Each of them gets that size in every color its Small is in, as its own Inventory row at 0. No existing row, name or count changes.
-- 3. The one thing the app has to know beyond "it is a size": which size goes with which enclosure. The size made for a door of an
--    enclosure carries the enclosure's size, a dash, and the door: small-magnetic is the Small for the Magnetic door.
--    hq.fit_check uses that to flag, on an open order, a piece that is the wrong one for the order's enclosure
--    ("Enclosure is Magnetic" / "Enclosure is Latch"). Worked out when the order is read (order_json), nothing stored, never blocks.
-- 4. A line whose words say "Small" agrees with a Small Magnetic pick (line_check): the customer's listing only knows Small.
-- 5. Size dropdowns list Small Magnetic right after Small (catalog_options).
-- An item becomes "sized to the door" by having this size. There is no separate setting.

do $mig$
declare
  ids text[] := array[
    'celestial-bat-floor-insert','floor-insert-checkered','floor-insert-wavy-checkered','floor-insert-heart-web','floor-insert-moon-star',
    'floor-insert-sandy-floor','floor-insert-snow','floor-insert-starburst','floor-insert-yeti-snow-floor-wrap',
    'bigfoot-background-insert','bigfoot-wrap-insert','celestial-bat-back-panel-insert','celestial-bat-cloud-wrap-insert',
    'celestial-bat-cloud-wrap-substrate-small','cosmic-background-insert','space-rock-wrap-floor','space-rock-wrap-substrate',
    'yeti-background-insert'];
  d text; d2 text; n_sizes integer; n_rows integer;
begin
  if (select count(*) from hq.products p where p.id = any(ids) and not p.archived
        and exists (select 1 from hq.product_sizes s where s.product_id = p.id and s.code = 'small' and not s.archived)) <> 18 then
    raise exception 'small magnetic: the 18 items are not all in the catalog with a Small size';
  end if;
  if not exists (select 1 from hq.variants e where e.product_id = 'enclosure' and e.size_code = 'small' and e.option_code = 'magnetic' and not e.archived) then
    raise exception 'small magnetic: the Small Magnetic enclosure is not in the catalog';
  end if;

  -- ---------- 1. the size ----------
  insert into hq.product_sizes (product_id, code, name)
  select p.id, 'small-magnetic', 'Small Magnetic' from hq.products p where p.id = any(ids)
  on conflict (product_id, code) do nothing;
  get diagnostics n_sizes = row_count;

  -- ---------- 2. the same colors as Small, each its own Inventory row ----------
  insert into hq.variants (sku, product_id, size_code, color_scheme_id, option_code, notion_inventory_id, inventory_name)
  select concat_ws('-', b.product_id, 'small-magnetic', nullif(b.color_scheme_id, 'standard')), b.product_id, 'small-magnetic', b.color_scheme_id, 'standard',
         replace(gen_random_uuid()::text, '-', ''), hq.variant_name(b.product_id, 'small-magnetic', b.color_scheme_id, 'standard')
  from hq.variants b
  where b.product_id = any(ids) and b.size_code = 'small' and b.option_code = 'standard' and not b.archived and b.notion_inventory_id is not null
    and not exists (select 1 from hq.variants t where t.product_id = b.product_id and t.size_code = 'small-magnetic'
                      and t.color_scheme_id = b.color_scheme_id and t.option_code = 'standard')
  order by b.id;
  get diagnostics n_rows = row_count;

  -- ---------- 4. "Small" in the order's words agrees with a size made for a door of Small ----------
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'line_check';
  if position($s$v.size_code not like said || '-%'$s$ in d) = 0 then
    d2 := replace(d, $s$and not (said = 'small' and v.size_code = 'standard')$s$,
                     $s$and not (said = 'small' and v.size_code = 'standard') and v.size_code not like said || '-%'$s$);
    if d2 = d then raise exception 'line_check: place for the size word not found'; end if;
    execute d2;
  end if;

  -- ---------- 5. size dropdowns: Small, then the sizes made for its doors, then the rest ----------
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'catalog_options';
  if position($s$s.code like 'small-%' desc$s$ in d) = 0 then
    d2 := replace(d, $s$order by s.code = 'small' desc, s.code = 'standard' desc, s.code), '[]')$s$,
                     $s$order by s.code = 'small' desc, s.code like 'small-%' desc, s.code = 'standard' desc, s.code), '[]')$s$);
    if d2 = d then raise exception 'catalog_options: place for the size order not found'; end if;
    execute d2;
  end if;

  insert into hq.app_log (op_id, kind, data, by_user)
  values ('small-magnetic-20261130', 'size_small_magnetic',
          jsonb_build_object('rule', 'Small Magnetic is a size: floors, wraps and background inserts for the magnetic enclosure (Frankie, Nov 30 2026)',
                             'items', to_jsonb(ids), 'sizes_added', n_sizes, 'rows_added', n_rows), 'migration')
  on conflict do nothing;
end $mig$;

-- ---------- 3. the wrong piece for the order's enclosure ----------
create or replace function hq.fit_check(p_order text, p_variant bigint)
returns text language sql stable set search_path to '' as $fn$
  select 'Enclosure is ' || case d.door when 'standard' then 'Latch' else initcap(replace(d.door, '-', ' ')) end
  from hq.variants v
  join hq.orders o on o.id = p_order and o.status <> 'Done' and o.deleted_at is null
  cross join lateral (
    -- the order's enclosure this piece's size belongs to: the same size, or that size made for one of its doors (small-magnetic)
    select ev.size_code as base, min(ev.option_code) as door, count(distinct ev.option_code) as n
    from hq.order_lines el join hq.variants ev on ev.id = el.variant_id
    where el.order_id = p_order and ev.product_id = 'enclosure'
      and (v.size_code = ev.size_code
           or exists (select 1 from hq.variants x where x.product_id = 'enclosure' and x.size_code = ev.size_code and x.option_code <> 'standard'
                        and not x.archived and v.size_code = ev.size_code || '-' || x.option_code))
    group by ev.size_code) d
  cross join lateral (select case d.door when 'standard' then d.base else d.base || '-' || d.door end as code) want
  where v.id = p_variant and v.product_id <> 'enclosure' and d.n = 1   -- two enclosures of that size on different doors: nobody can say which piece goes where
    and v.size_code <> want.code
    and exists (select 1 from hq.product_sizes s where s.product_id = v.product_id and s.code = want.code and not s.archived)   -- only an item made in that size
  limit 1
$fn$;
revoke all on function hq.fit_check(text, bigint) from public, anon;
grant execute on function hq.fit_check(text, bigint) to authenticated, service_role;

do $mig$
declare d text; d2 text;
begin
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'order_json';
  if position('fit_check' in d) = 0 then
    d2 := replace(d, $s$'conflict', l.conflict,$s$, $s$'conflict', coalesce(l.conflict, hq.fit_check(l.order_id, l.variant_id)),$s$);
    if d2 = d then raise exception 'order_json: place for the enclosure flag not found'; end if;
    execute d2;
  end if;
end $mig$;
