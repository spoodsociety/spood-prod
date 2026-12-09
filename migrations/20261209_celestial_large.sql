-- Celestial Floor Insert and Celestial Cloud Wrap (Floor): Large added (Dec 9, 2026).
-- Frankie, with a screenshot of two "Not in catalog" lines: "can you add large type to these".
-- Applied to the test copy and to live as `celestial_large`.
-- Same shape as 20261208_yeti_large.sql, plus the re-match of open lines, so the
-- four open lines that already said (Large) tie to the new items in the same step.
do $mig$
declare r record; x record; made jsonb := '[]'; rm jsonb;
begin
  for r in select p.id, p.name from hq.products p
            where p.id in ('celestial-bat-floor-insert','celestial-bat-cloud-wrap-insert')
              and not exists (select 1 from hq.product_sizes s where s.product_id = p.id and s.code = 'large')
            order by p.name loop
    select * into x from hq.add_variant(jsonb_build_object('product', r.name, 'size', 'Large', 'inventory_name', r.name || ' (Large)', 'new', jsonb_build_array('size')));
    made := made || jsonb_build_object('item', r.name || ' (Large)', 'status', x.status, 'sku', x.sku, 'variant_id', x.variant_id);
  end loop;
  if jsonb_array_length(made) > 0 then
    rm := hq.rematch_open_lines('lorino.frankie');
    insert into hq.app_log (op_id, kind, data, by_user) values ('celestial-large-20261209', 'size_added', jsonb_build_object('made', made, 'rematched_orders', rm->'orders'), 'lorino.frankie');
  end if;
end $mig$;
