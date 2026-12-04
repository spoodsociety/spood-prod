-- Dec 3, 2026. "Take from another order" on a piece that is on a printer.
-- Before: the giving line went back to Needs printing, which took its piece off the batch (an only piece removed the
-- whole batch), so the Print Plan showed nothing on a printer that was printing, and nothing ever turned the taking
-- line to Done. Now the print itself changes hands: the piece in the printing or in-review batch is re-pointed to the
-- taking line, so Finish and Finalize mark that line Done the normal way.
-- The app sends take_from on the taking line; a call without it behaves exactly as before.

create or replace function hq.plan_move_piece(p_from uuid, p_to uuid, p_op text, p_by text default null)
 returns integer
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare v jsonb; v_lanes jsonb := '{}'::jsonb; lane record; b jsonb; it jsonb; v_out jsonb; v_items jsonb; v_done boolean := false;
        v_qty integer; v_new text; v_old text; v_what jsonb; k integer;
begin
  if p_from is null or p_to is null or p_from = p_to then return 0; end if;
  select value into v from hq.app_state where key = 'printplan2/main' for update;
  if not found or jsonb_typeof(v->'lanes') is distinct from 'object' then return 0; end if;
  select qty into v_qty from hq.order_lines where uid = p_to;
  if not found then return 0; end if;

  -- the taker's piece id, written the way the Print Plan writes it: the line's uid, or uid#n (n from 0) for a line of
  -- more than one piece, taking the first n that no batch already holds
  if coalesce(v_qty, 1) <= 1 then
    v_new := p_to::text;
  else
    for k in 0..v_qty - 1 loop
      if not exists (select 1 from jsonb_path_query(v, '$.lanes.*[*].items[*]') i
                     where i->>'pieceId' = p_to::text || '#' || k
                        or (i->'outcome'->>'to' = 'piece' and i->'outcome'->>'pieceId' = p_to::text || '#' || k)) then
        v_new := p_to::text || '#' || k; exit;
      end if;
    end loop;
    if v_new is null then return 0; end if;
  end if;

  for lane in select key, value from jsonb_each(v->'lanes') loop
    if jsonb_typeof(lane.value) <> 'array' then v_lanes := v_lanes || jsonb_build_object(lane.key, lane.value); continue; end if;
    v_out := '[]'::jsonb;
    for b in select e.value from jsonb_array_elements(lane.value) with ordinality e(value, ord) order by e.ord loop
      if not v_done and b->>'state' in ('printing', 'review') and jsonb_typeof(b->'items') = 'array' then
        v_items := '[]'::jsonb;
        for it in select i.value from jsonb_array_elements(b->'items') with ordinality i(value, ord) order by i.ord loop
          if not v_done and split_part(coalesce(it->>'pieceId', ''), '#', 1) = p_from::text then
            v_old := it->>'pieceId';
            if it->>'dest' = 'piece:' || v_old then it := it || jsonb_build_object('dest', 'piece:' || v_new); end if;
            it := it || jsonb_build_object('pieceId', v_new, 'uid', v_new);
            v_what := jsonb_build_object('batch', b->>'name', 'printer', lane.key, 'state', b->>'state', 'from', v_old, 'to', v_new, 'name', it->'spec'->>'name');
            v_done := true;
          end if;
          v_items := v_items || jsonb_build_array(it);
        end loop;
        b := jsonb_set(b, '{items}', v_items);
      end if;
      v_out := v_out || jsonb_build_array(b);
    end loop;
    v_lanes := v_lanes || jsonb_build_object(lane.key, v_out);
  end loop;

  if not v_done then return 0; end if;
  update hq.app_state set value = jsonb_set(v, '{lanes}', v_lanes), version = version + 1, updated_at = now(), updated_by = p_by where key = 'printplan2/main';
  insert into hq.app_log (op_id, kind, data, by_user) values (p_op || ':take:' || left(p_to::text, 8), 'plan_piece_moved', v_what, p_by);
  return 1;
end $function$;

revoke all on function hq.plan_move_piece(uuid, uuid, text, text) from public, anon, authenticated;

-- set_line_state: move the print before the giving line's pieces are dropped. A line that received a print is held by
-- the plan from then on (print_src 'plan'), exactly like a line whose piece was queued for it.
do $do$
declare v_def text; v_old text; v_new text; i integer; u text := '''^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$''';
begin
  select pg_get_functiondef(p.oid) into v_def from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'set_line_state';
  if position('plan_move_piece' in v_def) > 0 then raise notice 'set_line_state already moves the print'; return; end if;
  for i in 1..3 loop
    if i = 1 then
      v_old := ' v_a integer; v_taken integer := 0;';
      v_new := ' v_a integer; v_taken integer := 0; v_moved uuid[] := ''{}'';';
    elsif i = 2 then
      v_old := E'  v_off := hq.plan_drop_pieces(v_back, v_op, p_by);\n';
      v_new := E'  -- a piece taken from another order while it is on a printer: the print now belongs to the taking line (Dec 3)\n'
            || E'  for l in select value from jsonb_array_elements(v_list) loop\n'
            || E'    if coalesce(l->>''take_from'', '''') ~* ' || u || E'\n'
            || E'       and coalesce(l->>''uid'', '''') ~* ' || u || E'\n'
            || E'       and coalesce(l->>''print_state'', '''') in (''printing'', ''printed'') then\n'
            || E'      if hq.plan_move_piece((l->>''take_from'')::uuid, (l->>''uid'')::uuid, v_op, p_by) > 0 then v_moved := v_moved || (l->>''uid'')::uuid; end if;\n'
            || E'    end if;\n'
            || E'  end loop;\n'
            || v_old;
    else
      v_old := 'print_src = case when v_ps = '''' then null else nullif(l->>''print_src'', '''') end, state_by = p_by';
      v_new := 'print_src = case when v_ps = '''' then null when v_row.uid = any(v_moved) then ''plan'' else nullif(l->>''print_src'', '''') end, state_by = p_by';
    end if;
    if position(v_old in v_def) = 0 then raise exception 'set_line_state: expected text % was not found; nothing changed', i; end if;
    v_def := replace(v_def, v_old, v_new);
  end loop;
  execute v_def;
end $do$;
