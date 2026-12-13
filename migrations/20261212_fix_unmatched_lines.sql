-- Dec 12, 2026. Frankie: "ok lets fix the not in catalog and color missmatches".
-- 19 lines on 7 open orders were unmatched. Data and catalog only; no function changed. Run on live with execute_sql,
-- each block first as a rolled-back trial. Logged in hq.app_log as kind `relink`, op ids fix-unmatched-20261212-9f3a7c21
-- and fix-unmatched-20261212-b2d4e86a; every changed order has an order_history row. Not applied to the test copy.
-- The uids and order ids are live's: this file is a record, not something to run again.

-- Block 1: sizes and colors the catalog lacked, the re-match, and the lines whose words carry no color.
do $fix$
declare
  v_by text := 'lorino.frankie'; x record; j jsonb; r record; o record;
  made jsonb := '[]'; rm jsonb; done jsonb := '[]'; v_prev jsonb; v_lines jsonb;
begin
  -- 1. Large for the three Cosmic pieces a Large enclosure needs (same call as 20261209_celestial_large.sql)
  if not exists (select 1 from hq.product_sizes where product_id = 'cosmic-background-insert' and code = 'large') then
    select * into x from hq.add_variant(jsonb_build_object('product', 'Cosmic Background Insert', 'size', 'Large', 'inventory_name', 'Cosmic Background Insert (Large)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', 'Cosmic Background Insert (Large)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end if;
  if not exists (select 1 from hq.product_sizes where product_id = 'space-rock-wrap-floor' and code = 'large') then
    select * into x from hq.add_variant(jsonb_build_object('product', 'Space Rock Wrap (for Floor)', 'size', 'Large', 'color_1', 'Space Grey', 'inventory_name', 'Space Rock Wrap (for Floor) (Large, Space Grey)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', 'Space Rock Wrap (for Floor) (Large, Space Grey)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end if;
  if not exists (select 1 from hq.product_sizes where product_id = 'space-rock-wrap-substrate' and code = 'large') then
    select * into x from hq.add_variant(jsonb_build_object('product', 'Space Rock Wrap (for Substrate)', 'size', 'Large', 'color_1', 'Space Grey', 'inventory_name', 'Space Rock Wrap (for Substrate) (Large, Space Grey)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', 'Space Rock Wrap (for Substrate) (Large, Space Grey)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end if;

  -- 2. The Yeti background and wrap in the Yeti's color (Frankie, Dec 1 and Dec 9): the same call the order form makes when a person picks the color
  for r in select * from (values ('yeti-background-insert', 'small', 'ice-blue'), ('yeti-background-insert', 'small', 'taro-purple'), ('yeti-background-insert', 'large', 'ice-blue'), ('floor-insert-yeti-snow-floor-wrap', 'small', 'taro-purple')) t(prod, size, color) loop
    j := hq.pick_variant(jsonb_build_object('product_id', r.prod, 'size_code', r.size, 'color_1', r.color, 'offer', true, 'make', true), v_by);
    made := made || jsonb_build_object('item', j->>'name', 'status', j->>'status', 'sku', j->>'sku', 'variant_id', j->'variant_id', 'created', j->'created', 'reason', j->>'reason');
  end loop;

  -- 3. Lines whose words now name a catalog item are matched the way a save would match them
  rm := hq.rematch_open_lines(v_by);

  -- 4. Lines whose words carry no color: the color the shop's rules give them
  create temp table _picks (uid uuid primary key, vid bigint, why text) on commit drop;
  insert into _picks values
    ('df8b253a-28f5-4125-a408-b36f83778b23', 296, 'Bowl Feeder on a Cosmic enclosure: Taro Purple'),
    ('26b1c8b9-3a31-4e18-a959-a20d98030773', 89,  'Bowl Feeder on a Christmas enclosure: White'),
    ('15ee5075-0ab6-44f0-b7d3-eca4f17c938f', 296, 'Bowl Feeder on a Cosmic enclosure: Taro Purple'),
    ('be364615-c8b1-4622-b05c-79ec95c90be0', 296, 'Bowl Feeder on a Cosmic enclosure: Taro Purple'),
    ('be07362b-867b-4365-9d64-794c673ebcff', 250, 'Bowl Feeder on a Bigfoot enclosure: Sage Green'),
    ('6be91cd1-cb77-48d1-8e13-c73bcd1b8ea5', 7,   'UFO Glow enclosure: the cosmic climb is GITD Green'),
    ('6034a7cd-190c-4520-aac8-cb2da58e07cd', 314, 'Woodland set: the Branch Climb is Coffee Brown');
  insert into _picks select '2280022d-c720-4c2a-a4a8-250b8428b340', v.id, 'UFO Glow enclosure with Substrate: the Space Grey wrap, Large' from hq.variants v
    where v.product_id = 'space-rock-wrap-substrate' and v.size_code = 'large' and v.color_scheme_id = 'space-grey' and not v.archived;
  
  for o in select distinct l.order_id from hq.order_lines l join _picks p on p.uid = l.uid where l.variant_id is distinct from p.vid order by 1 loop
    perform 1 from hq.orders where id = o.order_id for update;
    v_prev := hq.order_json(o.order_id);
    select jsonb_agg(jsonb_build_object('uid', l.uid, 'text', l.text, 'was', l.variant_id, 'variant_id', p.vid, 'why', p.why) order by l.line_no) into v_lines
      from hq.order_lines l join _picks p on p.uid = l.uid where l.order_id = o.order_id and l.variant_id is distinct from p.vid;
    update hq.order_lines l set variant_id = p.vid, match = 'item', conflict = hq.line_check(l.text, p.vid) from _picks p where p.uid = l.uid and l.order_id = o.order_id and l.variant_id is distinct from p.vid;
    update hq.orders set version = version + 1 where id = o.order_id;
    insert into hq.order_history (order_id, op_id, source, before, after, by_user) values (o.order_id, 'relink-' || replace(gen_random_uuid()::text, '-', ''), 'hq', v_prev, hq.order_json(o.order_id), v_by);
    done := done || jsonb_build_object('order_id', o.order_id, 'lines', v_lines);
  end loop;
  insert into hq.app_log (op_id, kind, data, by_user) values ('fix-unmatched-20261212-9f3a7c21', 'relink', jsonb_build_object('why', 'Frankie, Dec 12: fix the not in catalog and color mismatches', 'made', made, 'rematched', rm, 'picked', done), v_by);

end
 $fix$;


-- Block 2: the two lines Frankie decided. Christmas floor: "White + Red". Coffin Hide (White/Black): "this should be oreo marble".
do $fix$
declare v_by text := 'lorino.frankie'; x record; v_floor bigint; v_prev jsonb; done jsonb := '[]'; made jsonb := '[]'; v_name text;
begin
  perform hq.offer_color('floor-insert-checkered', 2::smallint, 'red', v_by);
  select * into x from hq.add_variant(jsonb_build_object('product', 'Checkered Floor', 'size', 'Large', 'color_1', 'White', 'color_2', 'Red', 'inventory_name', 'Checkered Floor (Large, White + Red)'));
  v_floor := x.variant_id; made := made || jsonb_build_object('item', 'Checkered Floor (Large, White + Red)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);

  v_prev := hq.order_json('09b235c7416b41fb9c23f1a14fdfae85'); perform 1 from hq.orders where id = '09b235c7416b41fb9c23f1a14fdfae85' for update;
  update hq.order_lines l set variant_id = v_floor, match = 'item', conflict = hq.line_check(l.text, v_floor) where l.uid = 'bed62222-d1ec-422d-b5cc-149a97216512' and l.match = 'unmatched';
  update hq.orders set version = version + 1 where id = '09b235c7416b41fb9c23f1a14fdfae85';
  insert into hq.order_history (order_id, op_id, source, before, after, by_user) values ('09b235c7416b41fb9c23f1a14fdfae85', 'relink-' || replace(gen_random_uuid()::text, '-', ''), 'hq', v_prev, hq.order_json('09b235c7416b41fb9c23f1a14fdfae85'), v_by);
  done := done || jsonb_build_object('order_id', '09b235c7416b41fb9c23f1a14fdfae85', 'uid', 'bed62222-d1ec-422d-b5cc-149a97216512', 'variant_id', v_floor, 'why', 'Christmas floor: Checkered Floor, White + Red');

  -- the pick is right, so the order's words move to the line note, as Keep pick does on the order form
  select inventory_name into v_name from hq.variants where id = 10;
  v_prev := hq.order_json('17241051f8854477bcb091e549cdea66'); perform 1 from hq.orders where id = '17241051f8854477bcb091e549cdea66' for update;
  update hq.order_lines l set variant_id = 10, match = 'item', note = concat_ws(' · ', nullif(trim(l.note), ''), 'Order said: ' || l.text), text = v_name, conflict = null where l.uid = 'b1a23548-adfc-4cef-aa83-ca4ad40c36ec' and l.match = 'unmatched';
  update hq.orders set version = version + 1 where id = '17241051f8854477bcb091e549cdea66';
  insert into hq.order_history (order_id, op_id, source, before, after, by_user) values ('17241051f8854477bcb091e549cdea66', 'relink-' || replace(gen_random_uuid()::text, '-', ''), 'hq', v_prev, hq.order_json('17241051f8854477bcb091e549cdea66'), v_by);
  done := done || jsonb_build_object('order_id', '17241051f8854477bcb091e549cdea66', 'uid', 'b1a23548-adfc-4cef-aa83-ca4ad40c36ec', 'variant_id', 10, 'why', 'Coffin Hide (White/Black) is the Oreo Marble coffin');

  insert into hq.app_log (op_id, kind, data, by_user) values ('fix-unmatched-20261212-b2d4e86a', 'relink', jsonb_build_object('why', 'Frankie, Dec 12: Christmas floor is White + Red; the White/Black coffin is Oreo Marble', 'made', made, 'picked', done), v_by);
end $fix$;
