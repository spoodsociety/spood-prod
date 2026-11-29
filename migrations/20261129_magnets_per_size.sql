-- Nov 29, 2026: each item size records the magnet it takes (size in mm, e.g. 12x3) and how many per piece.
-- Shown and edited in Inventory > Items. First step of tracking magnets used and magnet supply.
alter table hq.product_sizes
  add column if not exists magnet_size text,
  add column if not exists magnet_qty integer;
alter table hq.product_sizes drop constraint if exists product_sizes_magnets_ck;
alter table hq.product_sizes add constraint product_sizes_magnets_ck
  check ((magnet_size is null and magnet_qty is null)
      or (magnet_size ~ '^[0-9]+(\.[0-9]+)?x[0-9]+(\.[0-9]+)?$' and magnet_qty > 0));

do $mig$
declare d text; a text; b text;
begin
  -- read_item: sizes carry the magnet fields
  select pg_get_functiondef('hq.read_item(text)'::regprocedure) into d;
  if position('magnet_size' in d) = 0 then
    a := $$'print_profile', s.print_profile, 'archived', s.archived,$$;
    b := $$'print_profile', s.print_profile, 'magnet_size', s.magnet_size, 'magnet_qty', s.magnet_qty, 'archived', s.archived,$$;
    if position(a in d) = 0 then raise exception 'read_item: anchor not found'; end if;
    execute replace(d, a, b);
  end if;
  -- save_item: saves them, after the size row itself is written
  select pg_get_functiondef('hq.save_item(jsonb,text)'::regprocedure) into d;
  if position('magnet_size' in d) = 0 then
    a := E'    end loop;\n    select max(s.name) into v_other from product_sizes s where s.product_id = v_id and not s.archived group by hq.name_key(s.name)';
    b := $$      if v_x ? 'magnet_size' or v_x ? 'magnet_qty' then
        declare
          m_size text := nullif(regexp_replace(lower(coalesce(v_x->>'magnet_size', '')), '\s|mm', '', 'g'), '');
          m_qty integer := nullif(round(nullif(trim(coalesce(v_x->>'magnet_qty', '')), '')::numeric)::integer, 0);
        begin
          m_size := replace(m_size, '×', 'x');
          if m_qty < 0 then raise exception '%: magnets can''t be below 0', v_sname; end if;
          if m_size is not null and m_size !~ '^[0-9]+(\.[0-9]+)?x[0-9]+(\.[0-9]+)?$' then raise exception '%: write the magnet as width x thickness, like 12x3', v_sname; end if;
          if m_size is not null and m_qty is null then raise exception '%: how many % magnets?', v_sname, m_size; end if;
          if m_size is null and m_qty is not null then raise exception '%: which magnet size?', v_sname; end if;
          update product_sizes s set magnet_size = m_size, magnet_qty = m_qty where s.product_id = v_id and s.code = v_code;
        end;
      end if;
$$ || a;
    if position(a in d) = 0 then raise exception 'save_item: anchor not found'; end if;
    execute replace(d, a, b);
  end if;
end $mig$;
