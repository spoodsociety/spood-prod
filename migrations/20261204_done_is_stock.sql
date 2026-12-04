-- Dec 4, 2026. Frankie: "a done goes to stock. and then gets removed when it is packed."
-- A piece on a Done line is stock held in that order's bin (Inventory adds those lines up). Packing is the only thing
-- that takes it out of stock. So when a Done line stops being Done without being packed (a person sets it back, the
-- item is changed, the line is removed, the order is deleted), the piece is still stock: it goes onto the shelf count.
-- Three cases move nothing:
--   the plan takes its own print back (Undo, reopen a batch): the piece was not finished after all
--   Take from another order: the piece moved to the other order's bin
--   a Done pressed by hand and taken back within ten minutes: a correction

create or replace function hq.line_bin_follow()
 returns trigger
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare v_n integer := 0; v_ctx text := coalesce(current_setting('hq.line_ctx', true), ''); v_status text; v_del timestamptz; v_cust text;
begin
  if not (old.print_state = 'printed' and not old.packed and old.variant_id is not null) then return null; end if;   -- nothing was in the bin
  if tg_op = 'DELETE' then v_n := old.qty;
  elsif new.packed then return null;                                    -- packed: out of stock, as it should be
  elsif new.print_state <> 'printed' then v_n := old.qty;               -- no longer Done
  elsif new.qty < old.qty then v_n := old.qty - new.qty;                -- still Done, for fewer pieces
  end if;
  if v_n <= 0 or v_ctx in ('plan', 'take') then return null; end if;
  select o.status, o.deleted_at, o.customer into v_status, v_del, v_cust from hq.orders o where o.id = old.order_id;
  if not found or v_status = 'Done' then return null; end if;           -- a shipped order corrected afterwards: the piece left with it
  if tg_op = 'UPDATE' and v_del is null and old.print_src = 'bin' and old.print_at > now() - interval '10 minutes' then return null; end if;
  if not exists (select 1 from hq.variants v join hq.products p on p.id = v.product_id
                 where v.id = old.variant_id and p.tracked and v.notion_inventory_id is not null and v.size_code <> 'custom') then return null; end if;
  insert into hq.inventory_movements (op_id, variant_id, kind, qty_change, ref, reason, by_user, source)
  values ('bin:' || old.uid || ':' || to_char(clock_timestamp(), 'YYYYMMDDHH24MISSUS') || ':' || substr(md5(random()::text), 1, 4), old.variant_id,
          'return', v_n, old.order_id, 'Left a bin, not packed: ' || coalesce(v_cust, ''),
          case when tg_op = 'DELETE' then old.state_by else new.state_by end, 'hq');
  return null;
end $function$;
revoke all on function hq.line_bin_follow() from public, anon, authenticated;

create or replace trigger line_bin_follow after delete or update on hq.order_lines for each row execute function hq.line_bin_follow();

-- a deleted order: what it had packed from the shelf goes back (as before), and what sat Done in its bin goes to the shelf
create or replace function hq.order_deleted_returns_shelf()
 returns trigger
 language plpgsql
 set search_path to ''
as $function$
begin
  if new.deleted_at is not null and old.deleted_at is null and old.status <> 'Done' then
    update hq.order_lines set shelf_taken = 0 where order_id = new.id and shelf_taken > 0;
    update hq.order_lines set print_state = '', print_src = null where order_id = new.id and print_state = 'printed' and not packed;
  end if;
  return null;
end $function$;

do $do$
declare d text; i integer; v_old text; v_new text;
begin
  -- plan_apply: its own changes to a line are the plan's, not a person's
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'plan_apply';
  if position('hq.line_ctx' in d) = 0 then
    for i in 1..2 loop
      v_old := case i when 1 then $s$update hq.order_lines set print_state = v_want, print_src = 'plan', print_at = now(), state_by = p_by where uid = r.uid; n := n + 1;$s$
                      else $s$update hq.order_lines set print_state = '', print_src = null, print_at = now(), state_by = p_by where uid = r.uid; n := n + 1;$s$ end;
      v_new := $s$perform set_config('hq.line_ctx', 'plan', true); $s$ || replace(v_old, $s$ n := n + 1;$s$, $s$ perform set_config('hq.line_ctx', '', true); n := n + 1;$s$);
      if position(v_old in d) = 0 then raise exception 'plan_apply: expected text % not found; nothing changed', i; end if;
      d := replace(d, v_old, v_new);
    end loop;
    execute d;
  end if;

  -- set_line_state: the giving line of a Take is not a piece going back to the shelf
  select pg_get_functiondef(p.oid) into d from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'set_line_state';
  if position('hq.line_ctx' in d) = 0 then
    for i in 1..4 loop
      if i = 1 then v_old := $s$ v_moved uuid[] := '{}';$s$; v_new := $s$ v_moved uuid[] := '{}'; v_given uuid[] := '{}';$s$;
      elsif i = 2 then v_old := $s$      if hq.plan_move_piece((l->>'take_from')::uuid, (l->>'uid')::uuid, v_op, p_by) > 0 then$s$; v_new := $s$      v_given := v_given || (l->>'take_from')::uuid;$s$ || E'\n' || v_old;
      elsif i = 3 then v_old := $s$      update hq.order_lines set print_state = v_ps, print_at = now(),$s$; v_new := $s$      perform set_config('hq.line_ctx', case when v_row.uid = any(v_given) then 'take' else '' end, true);$s$ || E'\n' || v_old;
      else v_old := $s$  return v_res;$s$; v_new := $s$  perform set_config('hq.line_ctx', '', true);$s$ || E'\n' || v_old;
      end if;
      if position(v_old in d) = 0 then raise exception 'set_line_state: expected text % not found; nothing changed', i; end if;
      d := replace(d, v_old, v_new);
    end loop;
    execute d;
  end if;
end $do$;
