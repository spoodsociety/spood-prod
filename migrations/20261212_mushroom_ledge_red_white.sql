-- Mushroom Ledge: the default is Red + White, one count (Dec 12, 2026).
-- Frankie, with the Print Plan search showing Mushroom Ledge three ways (no color, Cherry + White, Red + White):
-- "all of these mushrooms should match up. all default mushroom ledges are red and white. can you make the cherry
-- to red unless someone manually adds that as a color". Applied as `mushroom_ledge_red_white`.
--
-- 1. Mushroom Ledge's default color is Red + White (it was "no color", Nov 23).
-- 2. Open lines on the no-color item and on Cherry + White become Red + White. Marks (printed, packed) are kept and
--    nothing is flagged: it is the same piece under one name. A line that said Cherry + White now says Red + White;
--    a line that said no color keeps its words. Done and deleted orders are left alone.
-- 3. The no-color item and Cherry + White are retired (archived, not deleted; both at 0 on the shelf).
--    Cherry + White can be brought back in Items (Removed) if someone wants that color.
-- 4. Wording learned for the no-color item is forgotten (it now reads the default). "Mushroom Ledge (Cherry + White)"
--    typed or read in goes to Red + White.
do $mig$
declare
  r record; v_prev jsonb; v_orders jsonb := '[]'; v_retired jsonb := '[]'; v_forgot jsonb;
  v_red bigint; v_from bigint[];
begin
  select v.id into v_red from hq.variants v
   where v.product_id = 'woodland-mushroom-ledge' and v.size_code = 'standard' and v.color_scheme_id = 'red-white' and v.option_code = 'standard' and not v.archived;
  if v_red is null then raise exception 'mushroom_ledge_red_white: Mushroom Ledge (Red + White) is not in the catalog'; end if;
  if (select default_color_scheme_id from hq.products where id = 'woodland-mushroom-ledge') = 'red-white' then return; end if;

  -- (this update runs the usual re-match of open lines once; nothing about these lines changes yet)
  update hq.products set default_color_scheme_id = 'red-white' where id = 'woodland-mushroom-ledge';
  perform set_config('hq.rematch_done', txid_current()::text, true);

  v_from := array(select v.id from hq.variants v where v.product_id = 'woodland-mushroom-ledge' and v.size_code = 'standard'
                   and v.color_scheme_id in ('standard', 'cherry-white') and v.option_code = 'standard' and not v.archived);

  for r in select distinct o.id, o.customer from hq.orders o join hq.order_lines l on l.order_id = o.id
            where l.variant_id = any (v_from) and o.status <> 'Done' and o.deleted_at is null order by o.id loop
    if exists (select 1 from hq.order_lines l where l.order_id = r.id and l.variant_id = any (v_from) and l.shelf_taken > 0) then
      raise exception 'mushroom_ledge_red_white: % holds a shelf piece on one of these lines', r.customer;
    end if;
    v_prev := hq.order_json(r.id);
    update hq.order_lines l set variant_id = v_red,
           text = case when l.text ~* 'cherry' then (select inventory_name from hq.variants where id = v_red) else l.text end
     where l.order_id = r.id and l.variant_id = any (v_from);
    update hq.order_lines l set conflict = hq.line_check(l.text, l.variant_id) where l.order_id = r.id and l.variant_id = v_red and l.conflict is distinct from hq.line_check(l.text, l.variant_id);
    update hq.orders set version = version + 1 where id = r.id;
    insert into hq.order_history (order_id, op_id, source, before, after, by_user)
    values (r.id, 'mushroomred-' || replace(gen_random_uuid()::text, '-', ''), 'hq', v_prev, hq.order_json(r.id), 'mushroom ledge red + white');
    v_orders := v_orders || jsonb_build_object('order_id', r.id, 'customer', r.customer);
  end loop;

  for r in select v.id, v.notion_inventory_id, v.inventory_name from hq.variants v where v.id = any (v_from) order by v.id loop
    perform hq.archive_variant(r.notion_inventory_id);
    v_retired := v_retired || jsonb_build_object('variant_id', r.id, 'item', r.inventory_name);
  end loop;

  with moved as (
    update hq.line_aliases a set variant_id = v_red, decided_by = 'mushroom ledge red + white', decided_at = now()
     where a.variant_id = any (v_from) and a.sample_text ~* 'cherry' returning a.alias_key),
  gone as (
    delete from hq.line_aliases a where a.variant_id = any (v_from) and a.sample_text !~* 'cherry'
    returning a.alias_key, a.sample_text)
  select jsonb_build_object('moved', (select coalesce(jsonb_agg(alias_key), '[]') from moved), 'forgotten', (select coalesce(jsonb_agg(sample_text), '[]') from gone)) into v_forgot;

  insert into hq.app_log (op_id, kind, data, by_user)
  values ('mushroom-ledge-red-white-20261212', 'default_color',
          jsonb_build_object('product', 'woodland-mushroom-ledge', 'default', 'red-white', 'to_variant', v_red, 'orders', v_orders, 'retired', v_retired, 'wording', v_forgot), 'lorino.frankie');
end $mig$;
