-- Dec 12, 2026. Frankie: "the clearing of statuses is critical and this needs to be fixed".
--
-- Before: hq.save_order cleared a line's print state (Done, Needs printing, Printing) and its packed tick whenever the
-- line's item changed on the order form (a color or a size), without saying so. Ten lines lost a mark that way in 21 days.
--
-- Now: an item change never clears a mark. The line keeps Done, Needs printing, Printing and packed, and is flagged with
-- the item it was ("Was Checkered Floor (Latch, Small, Black + Light Pink)") in the same place the screens already show
-- "Text says ..." and "Enclosure is Magnetic". The flag goes when a person or the plan next sets that line's state or
-- tick, or when the item is changed back.
--   * A print still in the plan (queued, printing, in review) is let go as before (Dec 5, plan_release_pieces): that
--     piece is the old item.
--   * A packed line: shelf pieces it held for the old item go back on the shelf (line_shelf_follow, unchanged) and the
--     new item's are handed out by the shared rule (hq.shelf_alloc), exactly as unticking and ticking would.
--     A Done order being corrected afterwards moves no stock, as before.
--
-- Each function is patched in place: the exact old text must be found the expected number of times, or nothing changes.

alter table hq.order_lines add column if not exists mark_variant_id bigint references hq.variants(id) on delete set null;
comment on column hq.order_lines.mark_variant_id is
  'The item this line was when its print state or packed tick was made, when the item has been changed since. Null otherwise.';

do $mig$
declare
  f text;
  n integer;

  -- hq.save_order ------------------------------------------------------------------------------------------------
  so_decl_old text := $a$v_changed uuid[] := '{}';$a$;
  so_decl_new text := $a$v_changed uuid[] := '{}'; v_repack uuid[] := '{}';$a$;

  so_mark_old text := $a$then v_changed := v_changed || v_uid; end if;
$a$;
  so_mark_new text := $a$then v_changed := v_changed || v_uid; end if;
        -- packed, on an order that has not shipped: the shelf is asked again for the new item, after the lines are saved
        if v_var is not null and exists (select 1 from hq.order_lines x where x.order_id = v_id and x.uid = v_uid and x.variant_id is not null and x.variant_id is distinct from v_var and x.packed)
           and (select o.status from hq.orders o where o.id = v_id) <> 'Done' then v_repack := v_repack || v_uid; end if;
$a$;

  so_set_old text := $a$          -- a different catalog item: the old piece's print/pack status doesn't carry over
          print_state = case when variant_id is not null and variant_id is distinct from v_var then '' else print_state end,
          print_at    = case when variant_id is not null and variant_id is distinct from v_var then null else print_at end,
          print_src   = case when variant_id is not null and variant_id is distinct from v_var then null else print_src end,
          packed      = case when variant_id is not null and variant_id is distinct from v_var then false else packed end,
          packed_at   = case when variant_id is not null and variant_id is distinct from v_var then null else packed_at end,
          packed_from = case when variant_id is not null and variant_id is distinct from v_var then null else packed_from end,
$a$;
  so_set_new text := $a$          -- a different catalog item: the marks stay (Done, Needs printing, Printing, packed) and the line is flagged with the
          -- item it was (Dec 12). A print still in the plan is let go below; a packed shelf piece is handed out again below.
          mark_variant_id = case when variant_id is not null and variant_id is distinct from v_var
                                 then case when (print_state <> '' or packed) and coalesce(mark_variant_id, variant_id) is distinct from v_var
                                           then coalesce(mark_variant_id, variant_id) end
                                 else mark_variant_id end,
          packed_from = case when variant_id is not null and variant_id is distinct from v_var and packed_from = 'shelf' then null else packed_from end,
$a$;

  so_after_old text := $a$    perform hq.plan_release_pieces(v_changed, v_op, p_by);
$a$;
  so_after_new text := $a$    perform hq.plan_release_pieces(v_changed, v_op, p_by);
    -- a packed line whose item changed: any shelf pieces it held went back with the old item (line_shelf_follow); the new
    -- item's are handed out by the shared rule, as a fresh tick would. The plan is not asked while the line is unticked for a moment.
    if cardinality(v_repack) > 0 then
      perform set_config('hq.applying', '1', true);
      for r in select x.uid, x.packed_at from hq.order_lines x where x.order_id = v_id and x.uid = any(v_repack) and x.packed loop
        update hq.order_lines set packed = false where uid = r.uid;
        update hq.order_lines set packed = true, packed_at = r.packed_at,
               shelf_taken = coalesce((select a.alloc from hq.shelf_alloc() a where a.uid = r.uid), 0)
         where uid = r.uid;
        update hq.order_lines set packed_from = 'shelf' where uid = r.uid and shelf_taken > 0;
      end loop;
      perform set_config('hq.applying', '0', true);
    end if;
    -- the flag only means something while the line still carries a mark
    update hq.order_lines set mark_variant_id = null where order_id = v_id and mark_variant_id is not null and print_state = '' and not packed;
$a$;

  -- hq.set_line_state, hq.plan_apply: whoever sets a line's state or tick next has dealt with the flag ----------------
  sl_old text := $a$state_by = p_by
      where uid = v_row.uid;$a$;
  sl_new text := $a$state_by = p_by, mark_variant_id = null
      where uid = v_row.uid;$a$;
  -- (plan_apply gets a statement after each of its two updates, not a change inside them: migrations/20261204_done_is_stock.sql,
  --  which is not on live yet, looks for those two updates word for word)
  pa_old text := $a$print_at = now(), state_by = p_by where uid = r.uid; n := n + 1;$a$;
  pa_new text := $a$print_at = now(), state_by = p_by where uid = r.uid; n := n + 1; update hq.order_lines set mark_variant_id = null where uid = r.uid and mark_variant_id is not null;$a$;

  -- hq.order_json: the flag rides the line's existing flag text -------------------------------------------------------
  oj_c_old text := $a$'conflict', coalesce(l.conflict, hq.fit_check(l.order_id, l.variant_id)),$a$;
  oj_c_new text := $a$'conflict', coalesce(nullif(concat_ws(' · ', case when l.mark_variant_id is not null and (l.print_state <> '' or l.packed) then 'Was ' || coalesce(mv.inventory_name, 'another item') end, l.conflict), ''), hq.fit_check(l.order_id, l.variant_id)),$a$;
  oj_j_old text := $a$from hq.order_lines l left join hq.variants v on v.id = l.variant_id left join hq.products p on p.id = v.product_id$a$;
  oj_j_new text := $a$from hq.order_lines l left join hq.variants v on v.id = l.variant_id left join hq.products p on p.id = v.product_id left join hq.variants mv on mv.id = l.mark_variant_id$a$;

  step record;
begin
  if pg_get_functiondef('hq.save_order(jsonb,text,text)'::regprocedure) like '%v_repack%' then
    raise notice 'item_change_keeps_marks: already applied, nothing changed'; return;
  end if;
  for step in
    select * from (values
      ('hq.save_order(jsonb,text,text)',  so_decl_old,  so_decl_new,  1),
      ('hq.save_order(jsonb,text,text)',  so_mark_old,  so_mark_new,  1),
      ('hq.save_order(jsonb,text,text)',  so_set_old,   so_set_new,   1),
      ('hq.save_order(jsonb,text,text)',  so_after_old, so_after_new, 1),
      ('hq.set_line_state(jsonb,text)',   sl_old,       sl_new,       2),
      ('hq.plan_apply(jsonb,text)',       pa_old,       pa_new,       2),
      ('hq.order_json(text,jsonb)',       oj_j_old,     oj_j_new,     1),   -- the join first: each step must leave a valid function
      ('hq.order_json(text,jsonb)',       oj_c_old,     oj_c_new,     1)
    ) t(fn, old, new, expect)
  loop
    f := pg_get_functiondef(step.fn::regprocedure);
    n := (length(f) - length(replace(f, step.old, ''))) / length(step.old);
    if n <> step.expect then
      raise exception 'item_change_keeps_marks: % has the text to replace % time(s), expected %: %', step.fn, n, step.expect, left(step.old, 60);
    end if;
    execute replace(f, step.old, step.new);
  end loop;
end
$mig$;
