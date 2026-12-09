-- Dec 8, 2026. Frankie, with a Large Enclosure order whose Yeti Background Insert and Yeti Snow Floor Wrap read (Latch, Small):
-- "these should be mapped as large because the enclosure is large".
-- Both pieces were made in Small and Small Magnetic only, so a Large enclosure had no Large piece to take.
-- Adds Large to both through the catalog's own add_variant (same pattern as 20261125_bigfoot_large.sql). Each new item starts at 0.
do $mig$
declare r record; x record; made jsonb := '[]';
begin
  for r in select p.id, p.name from hq.products p
            where p.id in ('yeti-background-insert','floor-insert-yeti-snow-floor-wrap')
              and not exists (select 1 from hq.product_sizes s where s.product_id = p.id and s.code = 'large')
            order by p.name loop
    select * into x from hq.add_variant(jsonb_build_object('product', r.name, 'size', 'Large', 'inventory_name', r.name || ' (Large)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', r.name || ' (Large)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end loop;
  if jsonb_array_length(made) > 0 then
    insert into hq.app_log (op_id, kind, data, by_user) values ('yeti-large-20261208', 'size_added', jsonb_build_object('made', made), 'lorino.frankie');
  end if;
end $mig$;
