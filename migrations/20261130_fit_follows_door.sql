-- Floors, wraps and background inserts are sized to the enclosure's door (Frankie, Nov 30 2026).
-- The magnetic enclosure is larger inside than the latch one, so a Small floor, wrap or background made for one does not fit the other.
--
-- 1. hq.products.fit_by_door: the item is made once per door its size of enclosure comes with. Carried by catalog_options and
--    read_item, saved by save_item (Items: "Fit follows door").
-- 2. The other-door piece is a variation of the same item, on the option the enclosure already uses:
--    "Checkered Floor (Small, Black + White, Magnetic)". Its own shelf count, its own need to print. The latch piece is the plain one,
--    so every existing item, name and count stays as it is.
-- 3. hq.fit_variant makes that variation from the latch one. hq.pick_variant hands it over (and makes it when asked to) for any door the
--    catalog has an enclosure in, at that size. Nothing names "small" or "magnetic": the enclosure's own variations decide.
-- 4. hq.fit_check: on an open order, a piece whose door differs from the order's enclosure of the same size is flagged
--    "Enclosure is Magnetic" / "Enclosure is Latch". Worked out when the order is read (order_json), so it cannot go stale and
--    nothing is rewritten. It flags; it never blocks and never changes a line.
-- 5. The 18 floors, wraps and background inserts are switched on.
alter table hq.products add column if not exists fit_by_door boolean not null default false;

create or replace function hq.fit_variant(p_variant bigint, p_option text, p_by text default null)
returns bigint language plpgsql set search_path to '' as $fn$
declare
  b hq.variants; pr hq.products; x hq.variants; v_id bigint;
  v_opt text := coalesce(nullif(trim(p_option), ''), 'standard');
begin
  select * into b from hq.variants where id = p_variant;
  if b.id is null then raise exception 'fit_variant: item % not found', p_variant; end if;
  if b.option_code = v_opt then return b.id; end if;
  if b.option_code <> 'standard' then raise exception 'fit_variant: start from the plain item, not "%"', b.inventory_name; end if;
  select * into pr from hq.products where id = b.product_id;
  if not pr.fit_by_door then raise exception '% is not sized to the enclosure door', pr.name; end if;
  if not exists (select 1 from hq.variants e where e.product_id = 'enclosure' and e.size_code = b.size_code and e.option_code = v_opt and not e.archived) then
    raise exception 'No % enclosure in that size', initcap(replace(v_opt, '-', ' '));
  end if;
  select * into x from hq.variants v
   where v.product_id = b.product_id and v.size_code = b.size_code and v.color_scheme_id = b.color_scheme_id and v.option_code = v_opt;
  if x.id is not null then
    if x.archived then update hq.variants set archived = false where id = x.id; end if;
    return x.id;
  end if;
  insert into hq.variants (sku, product_id, size_code, color_scheme_id, option_code, notion_inventory_id, inventory_name)
  values (b.sku || '-' || v_opt, b.product_id, b.size_code, b.color_scheme_id, v_opt, replace(gen_random_uuid()::text, '-', ''),
          hq.variant_name(b.product_id, b.size_code, b.color_scheme_id, v_opt))
  returning id into v_id;
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('fit-' || replace(gen_random_uuid()::text, '-', ''), 'variant_fit',
          jsonb_build_object('from', b.id, 'variant_id', v_id, 'option', v_opt, 'sku', b.sku || '-' || v_opt), p_by);
  return v_id;
end $fn$;
revoke all on function hq.fit_variant(bigint, text, text) from public, anon, authenticated;

create or replace function hq.fit_check(p_order text, p_variant bigint)
returns text language sql stable set search_path to '' as $fn$
  select 'Enclosure is ' || case d.door when 'standard' then 'Latch' else initcap(replace(d.door, '-', ' ')) end
  from hq.variants v
  join hq.products p on p.id = v.product_id and p.fit_by_door
  join hq.orders o on o.id = p_order and o.status <> 'Done' and o.deleted_at is null
  cross join lateral (
    select min(ev.option_code) door, count(distinct ev.option_code) n
    from hq.order_lines el join hq.variants ev on ev.id = el.variant_id
    where el.order_id = p_order and ev.product_id = 'enclosure' and ev.size_code = v.size_code) d
  where v.id = p_variant and d.n = 1 and d.door <> v.option_code
$fn$;
revoke all on function hq.fit_check(text, bigint) from public, anon;
grant execute on function hq.fit_check(text, bigint) to authenticated, service_role;

do $mig$
declare d text; d2 text;
begin
  -- ---------- the functions that carry the setting (one exact place each; stop if any is not as expected) ----------
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'catalog_options';
  if position('fit_by_door' in d) = 0 then
    d2 := replace(d, $s$'color_required', p.color_required,$s$, $s$'color_required', p.color_required, 'fit_by_door', p.fit_by_door,$s$);
    if d2 = d then raise exception 'catalog_options: place for fit_by_door not found'; end if;
    execute d2;
  end if;
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'read_item';
  if position('fit_by_door' in d) = 0 then
    d2 := replace(d, $s$'color_required', p.color_required,$s$, $s$'color_required', p.color_required, 'fit_by_door', p.fit_by_door,$s$);
    if d2 = d then raise exception 'read_item: place for fit_by_door not found'; end if;
    execute d2;
  end if;
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'save_item';
  if position('fit_by_door' in d) = 0 then
    d2 := replace(d, $s$color_required = case when p ? 'color_required' then coalesce((p->>'color_required')::boolean, q.color_required) else q.color_required end,$s$,
      $s$color_required = case when p ? 'color_required' then coalesce((p->>'color_required')::boolean, q.color_required) else q.color_required end,
         fit_by_door = case when p ? 'fit_by_door' then coalesce((p->>'fit_by_door')::boolean, q.fit_by_door) else q.fit_by_door end,$s$);
    if d2 = d then raise exception 'save_item: place for fit_by_door not found'; end if;
    execute d2;
  end if;

  -- ---------- pick_variant: the other-door piece of an item sized to the door ----------
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'pick_variant';
  if position('fit_by_door' in d) = 0 then
    d2 := replace(d, 'v_status text;', 'r_std jsonb; v_fit bigint; v_status text;');
    if d2 = d then raise exception 'pick_variant: declare place not found'; end if;
    d := d2;
    d2 := replace(d, $s$    return jsonb_build_object('status', 'unresolved', 'reason', 'size not offered', 'size', v_size);
  end if;$s$, $s$    return jsonb_build_object('status', 'unresolved', 'reason', 'size not offered', 'size', v_size);
  end if;

  -- an item sized to the enclosure's door (products.fit_by_door) is made in every door that size of enclosure comes with:
  -- the pick is worked out as the plain (latch) piece, then handed over as its other-door version, made on the spot when asked to
  if v_opt <> 'standard' and pr.fit_by_door
     and exists (select 1 from hq.variants e where e.product_id = 'enclosure' and e.size_code = v_size and e.option_code = v_opt and not e.archived) then
    r_std := hq.pick_variant(p || jsonb_build_object('size_code', v_size, 'option_code', 'standard'), p_by);
    if r_std->>'status' = 'variant' then
      select f.* into v_var from hq.variants b
        join hq.variants f on f.product_id = b.product_id and f.size_code = b.size_code and f.color_scheme_id = b.color_scheme_id
                          and f.option_code = v_opt and not f.archived
       where b.id = (r_std->>'variant_id')::bigint;
      if v_var.id is not null then
        return jsonb_build_object('status', 'variant', 'variant_id', v_var.id, 'notion_inventory_id', v_var.notion_inventory_id, 'sku', v_var.sku, 'name', coalesce(v_var.inventory_name, v_var.sku));
      end if;
      if not v_make then
        return jsonb_build_object('status', 'creatable', 'name',
          (select hq.variant_name(b.product_id, b.size_code, b.color_scheme_id, v_opt) from hq.variants b where b.id = (r_std->>'variant_id')::bigint));
      end if;
      begin
        v_fit := hq.fit_variant((r_std->>'variant_id')::bigint, v_opt, p_by);   -- its own statement: the new row is not visible to the query that makes it
      exception when others then
        insert into hq.app_log (op_id, kind, data, by_user)
        values ('auto-' || replace(gen_random_uuid()::text, '-', ''), 'variant_auto_failed', jsonb_build_object('pick', p, 'error', sqlerrm), p_by);
        return jsonb_build_object('status', 'unresolved', 'reason', 'create failed', 'error', sqlerrm);
      end;
      select * into v_var from hq.variants where id = v_fit;
      return jsonb_build_object('status', 'variant', 'variant_id', v_var.id, 'notion_inventory_id', v_var.notion_inventory_id, 'sku', v_var.sku, 'name', coalesce(v_var.inventory_name, v_var.sku), 'created', true);
    elsif r_std->>'status' = 'creatable' then
      return r_std || jsonb_build_object('name', case when right(r_std->>'name', 1) = ')'
        then left(r_std->>'name', -1) || ', ' || initcap(replace(v_opt, '-', ' ')) || ')'
        else (r_std->>'name') || ' (' || initcap(replace(v_opt, '-', ' ')) || ')' end);
    end if;
    return r_std;
  end if;$s$);
    if d2 = d then raise exception 'pick_variant: place for the fit block not found'; end if;
    execute d2;
  end if;

  -- ---------- order_json: the door flag, worked out at read ----------
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'order_json';
  if position('fit_check' in d) = 0 then
    d2 := replace(d, $s$'conflict', l.conflict,$s$, $s$'conflict', coalesce(l.conflict, hq.fit_check(l.order_id, l.variant_id)),$s$);
    if d2 = d then raise exception 'order_json: place for the door flag not found'; end if;
    execute d2;
  end if;

  -- ---------- the 18 floors, wraps and background inserts ----------
  if (select count(*) from hq.products where id = any(array[
        'celestial-bat-floor-insert','floor-insert-checkered','floor-insert-wavy-checkered','floor-insert-heart-web','floor-insert-moon-star',
        'floor-insert-sandy-floor','floor-insert-snow','floor-insert-starburst','floor-insert-yeti-snow-floor-wrap',
        'bigfoot-background-insert','bigfoot-wrap-insert','celestial-bat-back-panel-insert','celestial-bat-cloud-wrap-insert',
        'celestial-bat-cloud-wrap-substrate-small','cosmic-background-insert','space-rock-wrap-floor','space-rock-wrap-substrate',
        'yeti-background-insert']) and not archived) <> 18 then
    raise exception 'fit_by_door: the 18 items are not all in the catalog';
  end if;
  update hq.products set fit_by_door = true where not fit_by_door and id = any(array[
        'celestial-bat-floor-insert','floor-insert-checkered','floor-insert-wavy-checkered','floor-insert-heart-web','floor-insert-moon-star',
        'floor-insert-sandy-floor','floor-insert-snow','floor-insert-starburst','floor-insert-yeti-snow-floor-wrap',
        'bigfoot-background-insert','bigfoot-wrap-insert','celestial-bat-back-panel-insert','celestial-bat-cloud-wrap-insert',
        'celestial-bat-cloud-wrap-substrate-small','cosmic-background-insert','space-rock-wrap-floor','space-rock-wrap-substrate',
        'yeti-background-insert']);
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('fit-by-door-20261130', 'product_fit_by_door',
          jsonb_build_object('rule', 'Floors, wraps and background inserts are sized to the enclosure door (Frankie, Nov 30 2026)',
                             'items', (select jsonb_agg(id order by id) from hq.products where fit_by_door)), 'migration')
  on conflict do nothing;
end $mig$;

-- ====================================================================================================================
-- 6. Counted apart from the start (same day, later)
-- ====================================================================================================================
-- The latch piece and the magnetic piece are counted apart from the start (Frankie, Nov 30 2026: "the magnetic vs non needs to split
-- the inventory too so that the count isnt off").
--
-- Until now the other-door piece was only made the first time one was ordered, so Inventory had nowhere to count a magnetic-size
-- floor printed ahead, and a shelf count could only be kept on the latch row.
--
-- Rule: every latch piece of an item sized to the door (products.fit_by_door) has its other-door twin, for each door the catalog
-- has an enclosure in at that size. The twin is its own Inventory row and starts at 0. No existing count is touched.
-- 1. hq.fit_twins(product, by): makes the twins that are missing. A twin that was archived on purpose is left archived.
-- 2. Kept true by two triggers: a latch piece is added (new color, new size) or shown again; an item is switched to "Fit follows door".
-- 3. Run once for everything already in the catalog.
create or replace function hq.fit_twins(p_product text default null, p_by text default null)
returns integer language plpgsql set search_path to '' as $fn$
declare r record; n integer := 0;
begin
  for r in
    select distinct b.id, e.option_code as opt
    from hq.variants b
    join hq.products p on p.id = b.product_id and p.fit_by_door and not p.archived
    join hq.variants e on e.product_id = 'enclosure' and e.size_code = b.size_code and e.option_code <> 'standard' and not e.archived
    where b.option_code = 'standard' and not b.archived and b.notion_inventory_id is not null and b.product_id <> 'enclosure'
      and (p_product is null or b.product_id = p_product)
      and not exists (select 1 from hq.variants t where t.product_id = b.product_id and t.size_code = b.size_code
                        and t.color_scheme_id = b.color_scheme_id and t.option_code = e.option_code)
    order by b.id
  loop
    perform hq.fit_variant(r.id, r.opt, p_by); n := n + 1;
  end loop;
  return n;
end $fn$;
revoke all on function hq.fit_twins(text, text) from public, anon, authenticated;

create or replace function hq.fit_twin_of_variant() returns trigger language plpgsql security definer set search_path to '' as $fn$
begin
  if new.option_code = 'standard' and not new.archived and new.notion_inventory_id is not null then perform hq.fit_twins(new.product_id, 'auto'); end if;
  return null;
end $fn$;
create or replace function hq.fit_twin_of_product() returns trigger language plpgsql security definer set search_path to '' as $fn$
begin
  if new.fit_by_door and not old.fit_by_door then perform hq.fit_twins(new.id, 'auto'); end if;
  return null;
end $fn$;
revoke all on function hq.fit_twin_of_variant() from public, anon, authenticated;
revoke all on function hq.fit_twin_of_product() from public, anon, authenticated;

drop trigger if exists fit_twin on hq.variants;
create trigger fit_twin after insert or update of notion_inventory_id, archived on hq.variants
  for each row execute function hq.fit_twin_of_variant();
drop trigger if exists fit_twin on hq.products;
create trigger fit_twin after update of fit_by_door on hq.products
  for each row execute function hq.fit_twin_of_product();

do $mig$
declare n integer;
begin
  n := hq.fit_twins(null, 'migration');
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('fit-twins-20261130', 'fit_twins', jsonb_build_object('made', n,
          'rule', 'Latch and magnetic pieces are counted apart from the start (Frankie, Nov 30 2026)'), 'migration')
  on conflict do nothing;
end $mig$;
