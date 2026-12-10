-- Branch Climb: a color is required, and it follows the order's collection (Dec 9, 2026, night).
-- Frankie: "the woodland collection has the coffee and the whimsicle uses the mocha. and 'no color' going
-- forward needs to be flagged for needs color". The Branch Climb is one item for both collections; each
-- color has one count, whichever collection the order is.
-- Same shape as 20261125_bowl_feeder_color_required.sql. Applied as `branch_climb_color_required`.
--
-- 1. Branch Climb: color required, no default color; Coffee Brown on a Woodland order, Mocha on a
--    Whimsical Woodland order (products.color_by_collection, filled by the order form).
-- 2. Open order lines on a no-color Branch Climb go back to "needs a color" (their words are kept).
--    Done and deleted orders are left alone.
-- 3. The no-color variations are retired (archived, not deleted). Each must be at 0 on the shelf.
-- 4. Wording that meant "a branch climb, no color" is forgotten, so it asks for a color instead of matching by itself.
do $mig$
declare
  r record; v_prev jsonb; v_orders jsonb := '[]'; v_forgot jsonb; v_retired jsonb := '[]';
  v_ids bigint[];
begin
  if (select color_required from hq.products where id = 'woodland-branch-climb') then return; end if;

  -- (this update runs the usual re-match of open lines once, while the lines are still linked; nothing about them changes yet)
  update hq.products set color_required = true, default_color_scheme_id = null,
         color_by_collection = '{"woodland":"coffee-brown","whimsical-woodland":"mocha"}'::jsonb
   where id = 'woodland-branch-climb';
  -- the rest of this change must not be re-matched half way through
  perform set_config('hq.rematch_done', txid_current()::text, true);

  v_ids := array(select v.id from hq.variants v where v.product_id = 'woodland-branch-climb' and v.color_scheme_id = 'standard' and not v.archived);

  for r in select distinct o.id, o.customer from hq.orders o join hq.order_lines l on l.order_id = o.id
            where l.variant_id = any (v_ids) and o.status <> 'Done' and o.deleted_at is null order by o.id loop
    if exists (select 1 from hq.order_lines l where l.order_id = r.id and l.variant_id = any (v_ids) and (l.print_state <> '' or l.packed)) then
      raise exception 'branch_climb_color_required: % has a no-color Branch Climb that is printing, printed or packed', r.customer;
    end if;
    v_prev := hq.order_json(r.id);
    update hq.order_lines set variant_id = null, match = 'unmatched', conflict = null where order_id = r.id and variant_id = any (v_ids);
    update hq.orders set version = version + 1 where id = r.id;
    insert into hq.order_history (order_id, op_id, source, before, after, by_user)
    values (r.id, 'branchcolor-' || replace(gen_random_uuid()::text, '-', ''), 'hq', v_prev, hq.order_json(r.id), 'branch climb color required');
    v_orders := v_orders || jsonb_build_object('order_id', r.id, 'customer', r.customer);
  end loop;

  for r in select v.id, v.notion_inventory_id, v.inventory_name from hq.variants v where v.id = any (v_ids) order by v.id loop
    perform hq.archive_variant(r.notion_inventory_id);
    v_retired := v_retired || jsonb_build_object('variant_id', r.id, 'item', r.inventory_name);
  end loop;

  with gone as (
    delete from hq.line_aliases a
     where a.variant_id in (select v.id from hq.variants v where v.product_id = 'woodland-branch-climb')
       and (a.variant_id = any (v_ids) or cardinality(hq.text_colors(regexp_replace(a.sample_text, '\(matte\)', ' Matte', 'gi'))) = 0)
    returning a.alias_key, a.sample_text, a.variant_id)
  select coalesce(jsonb_agg(to_jsonb(gone)), '[]') into v_forgot from gone;

  insert into hq.app_log (op_id, kind, data, by_user)
  values ('branch-climb-color-required-20261209', 'color_required',
          jsonb_build_object('product', 'woodland-branch-climb', 'orders', v_orders, 'retired', v_retired, 'forgotten', v_forgot), 'lorino.frankie');
end $mig$;
