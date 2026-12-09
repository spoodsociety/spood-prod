-- Celestial Back Panel Insert and Celestial Cloud Wrap (Substrate): Large added (Dec 9, 2026).
-- Frankie: "yes teh back panel and the cloud wrap need to match the large size".
-- Applied to the test copy and to live as `celestial_large_panel`.
-- Also moves the open Back Panel lines that carried the note "LARGE" on a Large enclosure
-- order to the new Large item, through hq.save_order (the note is dropped: the item says it).
do $mig$
declare r record; x record; made jsonb := '[]'; v_bp bigint; oj jsonb; pl jsonb; res jsonb; saves jsonb := '[]';
begin
  for r in select p.id, p.name from hq.products p
            where p.id in ('celestial-bat-back-panel-insert','celestial-bat-cloud-wrap-substrate-small')
              and not exists (select 1 from hq.product_sizes s where s.product_id = p.id and s.code = 'large')
            order by p.name loop
    select * into x from hq.add_variant(jsonb_build_object('product', r.name, 'size', 'Large', 'inventory_name', r.name || ' (Large)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', r.name || ' (Large)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end loop;
  if jsonb_array_length(made) > 0 then
    insert into hq.app_log (op_id, kind, data, by_user) values ('celestial-large-20261209-panel', 'size_added', jsonb_build_object('made', made), 'lorino.frankie');
  end if;

  select v.id into v_bp from hq.variants v where v.product_id = 'celestial-bat-back-panel-insert' and v.size_code = 'large' and not v.archived;
  for r in select o.id from hq.orders o
            where o.id in ('5900ff7d26974ded9ec06f9e423d6cde','e4f78c5fa3ed484c96882e536742dbe4')
              and o.status <> 'Done' and o.deleted_at is null
              and exists (select 1 from hq.order_lines l where l.order_id = o.id and l.variant_id = 104 and l.note = 'LARGE' and not l.packed)
            order by o.id loop
    oj := hq.order_json(r.id);
    pl := (oj - array['lines','review','source','sources','review_at','review_by','created_at','deleted_at','deleted_by','updated_at'])
      || jsonb_build_object('op_id', 'celestial-large-20261209-order-' || left(r.id, 8),
         'lines', (select jsonb_agg(
             case when (e->>'variant_id')::bigint = 104 and e->>'note' = 'LARGE' and not (e->>'packed')::boolean
               then jsonb_strip_nulls(jsonb_build_object('uid', e->'uid', 'qty', e->'qty', 'group_uid', e->'group_uid')) || jsonb_build_object('text', 'Celestial Back Panel Insert (Large)', 'variant_id', v_bp)
               else jsonb_strip_nulls(jsonb_build_object('uid', e->'uid', 'qty', e->'qty', 'text', e->'text', 'variant_id', e->'variant_id', 'group_uid', e->'group_uid', 'note', e->'note')) end
             order by (e->>'line_no')::int) from jsonb_array_elements(oj->'lines') e));
    res := hq.save_order(pl, 'lorino.frankie');
    saves := saves || jsonb_build_object('order', r.id, 'save', res - 'uids');
  end loop;
  if jsonb_array_length(saves) > 0 then
    insert into hq.app_log (op_id, kind, data, by_user) values ('celestial-large-20261209-lines', 'lines_resized', jsonb_build_object('from', 104, 'to', v_bp, 'note_removed', 'LARGE', 'saves', saves), 'lorino.frankie');
  end if;
end $mig$;
