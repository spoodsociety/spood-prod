-- Whimsical Woodland: the new version of the Woodland set, as its own collection (Dec 9, 2026).
-- Frankie: "the woodland enclosures with the acorn hide and a note that say new are a new version of the
-- woodland set and the branch climb and log ledges with these should be mocha and the squirrel figures
-- should be added to this collection as dove grey. the new woodland set has a woodland background,
-- 2x mushroom ledges, woodland floor wrap, and woodland tree climb." Name: "whimsicle woodland works".
-- Asked the same evening: the acorn hide is "different. its a hanging acorn hide"; and
-- "keep the woodland wrap and bigfoot wrap seperate", so the Woodland Floor Wrap is its own item.
-- Applied as `whimsical_woodland`. Safe to run twice: every step checks what is already there.
--
-- Pieces that the Woodland collection also lists (Mushroom Ledge, Branch Climb) are listed
-- here as enclosure-only. The app takes an item's collection from the first collection that lists it
-- outside "enclosure only" (catalog_options.products.collections, hq.catalog.collection), so a second
-- plain listing would move those items' Inventory group and the collection read off an order's lines.
do $mig$
declare
  v_by text := 'lorino.frankie';
  x record; r record; l jsonb; o jsonb; p jsonb; res jsonb;
  made jsonb := '[]'; items jsonb := '[]'; orders jsonb := '[]'; rm jsonb; coll jsonb;
  v_hang bigint; v_old bigint; v_lines jsonb; v_keep jsonb; v_touch boolean;
begin
  -- 1) new items and variations ------------------------------------------------------------------
  for r in select * from (values
      (1, 'Hanging Acorn Hide',         'Hide',   null,             null),
      (2, 'Woodland Background Insert', 'Insert', 'Small',          null),
      (3, 'Woodland Background Insert', 'Insert', 'Small Magnetic', null),
      (4, 'Woodland Background Insert', 'Insert', 'Large',          null),
      (5, 'Woodland Tree Climb',        'Climb',  'Small',          null),
      (6, 'Woodland Tree Climb',        'Climb',  'Large',          null),
      (7, 'Squirrel Figures',           'Figure', null,             'Dove Grey'),
      (8, 'Log Ledge Set',              null,     'Small',          'Mocha'),
      (9, 'Woodland Floor Wrap',        'Insert', 'Small',          null),
      (10, 'Woodland Floor Wrap',       'Insert', 'Small Magnetic', null),
      (11, 'Woodland Floor Wrap',       'Insert', 'Large',          null)
    ) as t(n, product, category, size, color) order by n loop
    continue when exists (
      select 1 from hq.variants v join hq.products pr on pr.id = v.product_id
        left join hq.product_sizes s on s.product_id = v.product_id and s.code = v.size_code
        left join hq.color_schemes cs on cs.id = v.color_scheme_id
       where hq.name_key(pr.name) = hq.name_key(r.product) and not pr.archived
         and (r.size is null or hq.name_key(s.name) = hq.name_key(r.size))
         and (case when r.color is null then v.color_scheme_id = 'standard' else hq.name_key(cs.name) = hq.name_key(r.color) end));
    select * into x from hq.add_variant(jsonb_strip_nulls(jsonb_build_object(
      'product', r.product, 'category', r.category, 'size', r.size, 'color_1', r.color,
      'new', jsonb_build_array('product', 'size'))));
    made := made || jsonb_build_object('product', r.product, 'size', r.size, 'color', r.color, 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end loop;

  -- 2) other names seen on orders, and the squirrels' color --------------------------------------
  for r in select * from (values
      ('hanging-acorn-hide',         array['New Acorn Hide'],                           null),
      ('woodland-background-insert', array['New Woodland Background'],                  null),
      ('woodland-tree-climb',        array['Woodland Tree Tower', 'New Woodland Tree'], null),
      ('squirrel-figures',           array['Squirrels', 'Squrriel Figures'],            'dove-grey')
    ) as t(id, add, scheme) loop
    select * into x from hq.products pr where pr.id = r.id;
    if not found then raise exception 'whimsical_woodland: item % is not in the catalog', r.id; end if;
    continue when r.add <@ x.aliases and (r.scheme is null or x.default_color_scheme_id = r.scheme);
    p := jsonb_build_object('id', r.id, 'aliases', to_jsonb(x.aliases || array(select a from unnest(r.add) a where not (a = any (x.aliases)))));
    if r.scheme is not null then p := p || jsonb_build_object('default_scheme', r.scheme); end if;
    res := hq.save_item(p, v_by);
    items := items || jsonb_build_object('id', r.id, 'aliases', res->'aliases', 'warnings', res->'warnings');
  end loop;

  -- 3) colors that follow the order's collection: Log Ledge Set is Mocha with this set; the Bowl Feeder
  --    keeps the Woodland default (Sage Green)
  update hq.products set color_by_collection = coalesce(color_by_collection, '{}'::jsonb) || '{"whimsical-woodland":"mocha"}'
   where id = 'woodland-log-ledge-set' and coalesce(color_by_collection->>'whimsical-woodland', '') <> 'mocha';
  update hq.products set color_by_collection = color_by_collection || '{"whimsical-woodland":"sage-green"}'
   where id = 'bowl-feeder' and color_by_collection is not null and not (color_by_collection ? 'whimsical-woodland');

  -- 4) the collection ----------------------------------------------------------------------------
  if not exists (select 1 from hq.collections where id = 'whimsical-woodland') then
    coll := hq.save_collection(jsonb_build_object(
      'op_id', 'whimsical-woodland-20261209-coll', 'name', 'Whimsical Woodland',
      'sells_accessory_set', false, 'sells_enclosure', true,
      'pieces', jsonb_build_array(
        jsonb_build_object('product_id', 'hanging-acorn-hide'),
        jsonb_build_object('product_id', 'woodland-tree-climb'),
        jsonb_build_object('product_id', 'woodland-background-insert'),
        jsonb_build_object('product_id', 'woodland-floor-wrap'),
        jsonb_build_object('product_id', 'squirrel-figures'),   -- Dove Grey is the item's default color
        jsonb_build_object('product_id', 'woodland-mushroom-ledge', 'qty', 2, 'enclosure_only', true),
        jsonb_build_object('product_id', 'woodland-branch-climb', 'color_scheme_id', 'mocha', 'enclosure_only', true),
        jsonb_build_object('product_id', 'enclosure', 'enclosure_only', true, 'choice', 'Door', 'choice_option', 'Latch', 'default_option', true),
        jsonb_build_object('product_id', 'enclosure', 'enclosure_only', true, 'choice', 'Door', 'choice_option', 'Magnet', 'option_code', 'magnetic'))), v_by);
  end if;

  -- 5) open lines that already say these words tie to the items --------------------------------------
  rm := hq.rematch_open_lines(v_by);

  -- 6) open orders of the new set: the acorn hide is the Hanging Acorn Hide, the collection is Whimsical Woodland.
  --    A Bigfoot Wrap Insert line entered under the same enclosure as that acorn hide, not printed and not packed,
  --    was standing in for the Woodland Floor Wrap: it becomes the Woodland Floor Wrap in the same size.
  --    An order is the new set when its Acorn Hide line carries the note NEW or it has a Squirrel Figures,
  --    Woodland Tree Climb or Woodland Background Insert line.
  select v.id into v_hang from hq.variants v where v.product_id = 'hanging-acorn-hide' and not v.archived order by v.id limit 1;
  select v.id into v_old from hq.variants v where v.product_id = 'woodland-acorn-hide' and v.size_code = 'standard' and v.color_scheme_id = 'standard' and not v.archived;
  for r in select od.id from hq.orders od
            where od.status <> 'Done' and od.deleted_at is null
              and exists (select 1 from hq.order_lines a where a.order_id = od.id and a.variant_id = v_old)
              and (exists (select 1 from hq.order_lines a where a.order_id = od.id and a.variant_id = v_old and upper(trim(coalesce(a.note, ''))) = 'NEW')
                   or exists (select 1 from hq.order_lines a join hq.variants v on v.id = a.variant_id
                               where a.order_id = od.id and v.product_id in ('squirrel-figures', 'woodland-tree-climb', 'woodland-background-insert')))
            order by od.ship_by, od.id for update of od loop
    o := hq.order_json(r.id);
    -- a print or pack mark a person or the plan put on the acorn line belongs to the piece in the bin: it stays
    select coalesce(jsonb_agg(jsonb_build_object('uid', a.uid, 'print_state', a.print_state, 'print_at', a.print_at, 'print_src', a.print_src, 'state_by', a.state_by,
                                                 'packed', a.packed, 'packed_at', a.packed_at, 'packed_from', a.packed_from)), '[]')
      into v_keep from hq.order_lines a where a.order_id = r.id and a.variant_id = v_old and (a.print_state <> '' or a.packed);
    select jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
             'uid', e->>'uid', 'qty', (e->>'qty')::int, 'group_uid', e->>'group_uid', 'note', e->>'note', 'tag', nullif(e->>'tag', ''),
             'text', case when (e->>'variant_id')::bigint = v_old then 'Hanging Acorn Hide' when w.id is not null then w.inventory_name else e->>'text' end,
             'variant_id', case when (e->>'variant_id')::bigint = v_old then v_hang when w.id is not null then w.id else (e->>'variant_id')::bigint end,
             'untracked', case when e->>'match' = 'untracked' then true end)) order by (e->>'line_no')::int)
      into v_lines from jsonb_array_elements(o->'lines') e
      left join hq.variants bw on bw.id = (e->>'variant_id')::bigint and bw.product_id = 'bigfoot-wrap-insert'
           and e->>'print_state' = '' and not (e->>'packed')::boolean and e->>'group_uid' is not null
           and e->>'group_uid' in (select a->>'group_uid' from jsonb_array_elements(o->'lines') a where (a->>'variant_id')::bigint = v_old)
      left join hq.variants w on w.product_id = 'woodland-floor-wrap' and w.size_code = bw.size_code and w.color_scheme_id = 'standard' and w.option_code = 'standard' and not w.archived;
    p := jsonb_build_object(
      'op_id', 'whimsical-woodland-20261209-order-' || left(r.id, 8), 'id', r.id, 'version', (o->>'version')::int,
      'customer', o->>'customer', 'repeat_customer', (o->>'repeat_customer')::boolean, 'handle', o->'handle', 'platform', o->'platform',
      'order_number', o->'order_number', 'shipping_number', o->'shipping_number', 'order_date', o->'order_date', 'ship_by', o->'ship_by',
      'ship_type', o->'ship_type', 'status', o->'status', 'notes', o->'notes', 'important', o->'important', 'summary', o->'summary',
      'freebie', o->'freebie', 'items', o->'items', 'order_type', o->'order_type', 'state', o->'state',
      'collections', (select coalesce(jsonb_agg(distinct_c.c order by distinct_c.ord), '[]') from (
                        select min(t.ord) as ord, case when t.c = 'Woodland' then 'Whimsical Woodland' else t.c end as c
                          from jsonb_array_elements_text(o->'collections') with ordinality t(c, ord) group by 2) distinct_c),
      'lines', v_lines);
    res := hq.save_order(p, v_by, 'hq');
    for l in select * from jsonb_array_elements(v_keep) loop
      update hq.order_lines a set print_state = l->>'print_state', print_at = (l->>'print_at')::timestamptz, print_src = l->>'print_src', state_by = l->>'state_by',
             packed = (l->>'packed')::boolean, packed_at = (l->>'packed_at')::timestamptz, packed_from = l->>'packed_from'
       where a.uid = (l->>'uid')::uuid;
    end loop;
    orders := orders || jsonb_build_object('order_id', r.id, 'customer', o->>'customer', 'version', res->'version', 'unmatched', res->'unmatched', 'marks_kept', jsonb_array_length(v_keep));
  end loop;

  if jsonb_array_length(made) > 0 or coll is not null or jsonb_array_length(orders) > 0 then
    insert into hq.app_log (op_id, kind, data, by_user)
    values ('whimsical-woodland-20261209-' || substr(md5(clock_timestamp()::text), 1, 6), 'collection_added',
            jsonb_build_object('collection', 'whimsical-woodland', 'made', made, 'items', items, 'rematched_orders', rm->'orders', 'orders', orders), v_by);
  end if;
end $mig$;
