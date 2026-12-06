-- Dec 5, 2026 (late). Frankie: "it should follow the enclosure. if the enclosure is magnetic then these parts need to be sized for magnetic"
-- The order form now sizes a saved line for the order's enclosure. A line can have a piece of its old item in the print plan,
-- and until now a changed item kept that piece: the line went on reading Printing, and the latch-size print was later
-- marked Done for the magnetic line. This is true of any item change on the form (a color too).
-- From here: when a saved line's item changes, the plan lets go of its pieces.
--   queued, not started:   the piece comes off the batch (nothing was printed); an emptied batch is removed
--   printing or in review: the piece is real, so it stays on the batch as a stock print of the old item and goes to that item's shelf at finalize
--   finalized:             left as it is
-- The line itself is reset by save_order as before (automatic state: the shelf or Needs printing, under the new item).

create or replace function hq.plan_release_pieces(p_uids uuid[], p_op text, p_by text default null)
 returns integer
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare v jsonb; v_lanes jsonb := '{}'::jsonb; lane record; b jsonb; it jsonb; v_out jsonb; v_items jsonb; v_seq integer; v_what jsonb := '[]'::jsonb; v_hit boolean;
begin
  if p_uids is null or cardinality(p_uids) = 0 then return 0; end if;
  select value into v from hq.app_state where key = 'printplan2/main' for update;
  if not found or jsonb_typeof(v->'lanes') is distinct from 'object' then return 0; end if;
  v_seq := coalesce((v->>'seq')::integer, 0);

  for lane in select key, value from jsonb_each(v->'lanes') loop
    if jsonb_typeof(lane.value) <> 'array' then v_lanes := v_lanes || jsonb_build_object(lane.key, lane.value); continue; end if;
    v_out := '[]'::jsonb;
    for b in select e.value from jsonb_array_elements(lane.value) with ordinality e(value, ord) order by e.ord loop
      if b->>'state' in ('queued', 'printing', 'review') and jsonb_typeof(b->'items') = 'array' then
        v_items := '[]'::jsonb; v_hit := false;
        for it in select i.value from jsonb_array_elements(b->'items') with ordinality i(value, ord) order by i.ord loop
          if split_part(coalesce(it->>'pieceId', ''), '#', 1) = any (select u::text from unnest(p_uids) u) then
            v_hit := true;
            v_what := v_what || jsonb_build_object('batch', b->>'name', 'printer', lane.key, 'state', b->>'state', 'pieceId', it->>'pieceId',
                                                   'name', it->'spec'->>'name', 'size', it->'spec'->>'size', 'color', it->'spec'->>'color',
                                                   'now', case when b->>'state' = 'queued' then 'removed' else 'stock' end);
            if b->>'state' = 'queued' then continue; end if;
            v_seq := v_seq + 1;
            it := (it - 'dest') || jsonb_build_object('uid', 's' || v_seq, 'pieceId', null)
                  || case when b->>'state' = 'review' then jsonb_build_object('dest', 'stock') else '{}'::jsonb end;
          end if;
          v_items := v_items || jsonb_build_array(it);
        end loop;
        if v_hit then
          if jsonb_array_length(v_items) = 0 then continue; end if;
          b := jsonb_set(b, '{items}', v_items);
        end if;
      end if;
      v_out := v_out || jsonb_build_array(b);
    end loop;
    v_lanes := v_lanes || jsonb_build_object(lane.key, v_out);
  end loop;

  if jsonb_array_length(v_what) = 0 then return 0; end if;
  update hq.app_state set value = jsonb_set(jsonb_set(v, '{lanes}', v_lanes), '{seq}', to_jsonb(v_seq)), version = version + 1, updated_at = now(), updated_by = p_by
   where key = 'printplan2/main';
  insert into hq.app_log (op_id, kind, data, by_user)
  values (coalesce(p_op, replace(gen_random_uuid()::text, '-', '')) || ':release', 'plan_piece_released',
          jsonb_build_object('why', 'the line''s item was changed on the order form', 'pieces', v_what), p_by);
  perform hq.plan_apply_current(p_by);   -- the lines read their state from the plan as it is now
  return jsonb_array_length(v_what);
end $function$;

revoke all on function hq.plan_release_pieces(uuid[], text, text) from public, anon, authenticated;
grant execute on function hq.plan_release_pieces(uuid[], text, text) to service_role;   -- the same as plan_drop_pieces and plan_move_piece

-- save_order: note the saved lines whose item changes, and release their pieces once the lines are written.
do $do$
declare d text; n text;
  a1 text := 'v_text text; v_said text; v_chk text; r record;';
  b1 text := 'v_text text; v_said text; v_chk text; r record; v_changed uuid[] := ''{}'';';
  a2 text := E'      if v_uid is not null then\n        update hq.order_lines set line_no = n, text = v_text,';
  b2 text := E'      if v_uid is not null then\n        if exists (select 1 from hq.order_lines x where x.order_id = v_id and x.uid = v_uid and x.variant_id is not null and x.variant_id is distinct from v_var) then v_changed := v_changed || v_uid; end if;\n        update hq.order_lines set line_no = n, text = v_text,';
  a3 text := E'    delete from hq.order_lines where order_id = v_id and line_no >= 1000000;\n';
  b3 text := E'    delete from hq.order_lines where order_id = v_id and line_no >= 1000000;\n    -- a line whose item changed lets go of its pieces in the print plan (the old item is what was queued or printed)\n    perform hq.plan_release_pieces(v_changed, v_op, p_by);\n';
begin
  select pg_get_functiondef(p.oid) into d from pg_proc p where p.pronamespace = 'hq'::regnamespace and p.proname = 'save_order';
  if position('plan_release_pieces' in d) > 0 then return; end if;
  if (length(d) - length(replace(d, a1, ''))) / length(a1) <> 1 or (length(d) - length(replace(d, a2, ''))) / length(a2) <> 1
     or (length(d) - length(replace(d, a3, ''))) / length(a3) <> 1 then raise exception 'save_order: text not found exactly once'; end if;
  n := replace(replace(replace(d, a1, b1), a2, b2), a3, b3);
  execute n;
end $do$;
