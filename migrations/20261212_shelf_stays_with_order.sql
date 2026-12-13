-- Dec 12, 2026. Frankie: "ok keep it with the order but flag it on the newer due soonest items"
-- Until now hq.shelf_alloc dealt every shelf piece again on every read, soonest ship date first, so a line's
-- "Pull from shelf" moved to another order whenever a count, a pack, a press or a new order changed the deal.
-- Now the hand-out is stored on the line (shelf_held). A piece that reaches the shelf still goes to the order
-- shipping soonest that needs it, and then it stays with that line until the line is packed, a person takes the
-- line off the shelf (Done, Needs printing, Change to print), the line's item changes, the line or its order goes,
-- or a count leaves fewer pieces than were handed out (then the latest-shipping holders lose theirs first).

alter table hq.order_lines add column if not exists shelf_held integer not null default 0;

create or replace function hq.shelf_alloc()
 returns table(seq integer, uid uuid, order_id text, line_no integer, kind text, alloc integer, needs integer, variant_id bigint, notion_id text)
 language plpgsql
 stable
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare r record; v_left integer; v_take integer; v_shelf jsonb; v_key text; v_keep jsonb := '{}'::jsonb; v_asks boolean;
begin
  select coalesce(jsonb_object_agg(s.variant_id::text, greatest(coalesce(s.on_hand, 0), 0)), '{}'::jsonb) into v_shelf from hq.stock_on_hand s where not s.archived;
  -- 1. pieces already handed out stay with their line
  for r in
    select l.uid, l.qty, l.text, l.print_state, l.packed, l.variant_id, l.shelf_held,
           hq.line_kind(l.text, l.match, v.product_id, p.category) kind, (s.variant_id is not null) tracked
    from hq.orders o
    join hq.order_lines l on l.order_id = o.id
    left join hq.variants v on v.id = l.variant_id
    left join hq.products p on p.id = v.product_id
    left join hq.stock_on_hand s on s.variant_id = v.id
    where o.status <> 'Done' and o.deleted_at is null and l.shelf_held > 0
    order by o.ship_by nulls last, (o.ship_type = 'Express') desc, o.created_at, o.id, l.line_no
  loop
    if r.tracked and not r.packed and not (r.kind = 'print' and (r.print_state <> '' or hq.is_custom(r.text))) then
      v_key := r.variant_id::text;
      v_left := coalesce((v_shelf->>v_key)::integer, 0);
      v_take := least(v_left, r.qty, r.shelf_held);
      if v_take > 0 then v_keep := v_keep || jsonb_build_object(r.uid::text, v_take); v_shelf := jsonb_set(v_shelf, array[v_key], to_jsonb(v_left - v_take)); end if;
    end if;
  end loop;
  -- 2. what is left goes to the order shipping soonest that still needs it
  seq := 0;
  for r in
    select l.uid, l.order_id, l.line_no, l.qty, l.text, l.match, l.print_state, l.packed, l.packed_from, l.variant_id, v.notion_inventory_id,
           hq.line_kind(l.text, l.match, v.product_id, p.category) kind, (s.variant_id is not null) tracked
    from hq.orders o
    join hq.order_lines l on l.order_id = o.id
    left join hq.variants v on v.id = l.variant_id
    left join hq.products p on p.id = v.product_id
    left join hq.stock_on_hand s on s.variant_id = v.id
    where o.status <> 'Done' and o.deleted_at is null
    order by o.ship_by nulls last, (o.ship_type = 'Express') desc, o.created_at, o.id, l.line_no
  loop
    seq := seq + 1; uid := r.uid; order_id := r.order_id; line_no := r.line_no; kind := r.kind; alloc := 0; needs := 0; variant_id := r.variant_id; notion_id := r.notion_inventory_id;
    -- a packed line holds its pieces in the box, not on the shelf: it asks the shelf for nothing
    v_asks := r.tracked and not r.packed and not (r.kind = 'print' and (r.print_state <> '' or hq.is_custom(r.text)));
    if v_asks then
      needs := r.qty; v_key := r.variant_id::text;
      alloc := coalesce((v_keep->>(r.uid::text))::integer, 0);
      if alloc < r.qty then
        v_left := coalesce((v_shelf->>v_key)::integer, 0);
        v_take := least(v_left, r.qty - alloc);
        if v_take > 0 then alloc := alloc + v_take; v_shelf := jsonb_set(v_shelf, array[v_key], to_jsonb(v_left - v_take)); end if;
      end if;
    end if;
    return next;
  end loop;
end $function$;

-- store the hand-out as it stands now, so it stays. It runs once, at the end of any save that touched a line, an order
-- or the shelf ledger (a statement marks the save; a deferred trigger settles it at commit). It never blocks a save:
-- if it fails, the hand-out is simply worked out again on the next read, as before, and the failure is logged.
create or replace function hq.shelf_settle()
 returns integer
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare n integer := 0; v_app text := coalesce(current_setting('hq.applying', true), '0'); v_err text;
begin
  if coalesce(current_setting('hq.settling', true), '0') = '1' then return 0; end if;
  perform set_config('hq.settling', '1', true);
  perform set_config('hq.applying', '1', true);   -- storing a hand-out changes no status: the plan has nothing to follow
  begin
    update hq.order_lines l set shelf_held = x.alloc
    from (select l2.uid, coalesce(a.alloc, 0) alloc
          from hq.order_lines l2 left join hq.shelf_alloc() a on a.uid = l2.uid
          where l2.shelf_held > 0 or coalesce(a.alloc, 0) > 0) x
    where x.uid = l.uid and l.shelf_held is distinct from x.alloc;
    get diagnostics n = row_count;
  exception when others then
    v_err := sqlerrm; n := -1;
  end;
  perform set_config('hq.applying', v_app, true);
  perform set_config('hq.settling', '0', true);
  if v_err is not null then
    begin
      insert into hq.app_log (op_id, kind, data, by_user) values ('settle-' || md5(random()::text || clock_timestamp()::text), 'shelf_settle_failed', jsonb_build_object('error', v_err), 'system');
    exception when others then null; end;
  end if;
  return n;
end $function$;
revoke all on function hq.shelf_settle() from public, anon, authenticated;

create or replace function hq.shelf_dirty_trg()
 returns trigger
 language plpgsql
 set search_path to ''
as $function$
begin
  if coalesce(current_setting('hq.settling', true), '0') <> '1' then perform set_config('hq.shelf_dirty', '1', true); end if;
  return null;
end $function$;

create or replace function hq.shelf_settle_trg()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
begin
  if coalesce(current_setting('hq.shelf_dirty', true), '0') = '1' then
    perform set_config('hq.shelf_dirty', '0', true);
    perform hq.shelf_settle();
  end if;
  return null;
end $function$;
revoke all on function hq.shelf_settle_trg() from public, anon, authenticated;

-- a line whose item changes lets go of the piece it held: that piece was the old item
create or replace function hq.line_hold_follow()
 returns trigger
 language plpgsql
 set search_path to ''
as $function$
begin
  if new.variant_id is distinct from old.variant_id then new.shelf_held := 0; end if;
  return new;
end $function$;

create or replace trigger line_hold_follow before update of variant_id on hq.order_lines for each row execute function hq.line_hold_follow();
create or replace trigger shelf_dirty_lines after insert or update or delete on hq.order_lines for each statement execute function hq.shelf_dirty_trg();
create or replace trigger shelf_dirty_orders after update or delete on hq.orders for each statement execute function hq.shelf_dirty_trg();
create or replace trigger shelf_dirty_moves after insert on hq.inventory_movements for each statement execute function hq.shelf_dirty_trg();
drop trigger if exists shelf_settle_lines on hq.order_lines;
drop trigger if exists shelf_settle_orders on hq.orders;
drop trigger if exists shelf_settle_moves on hq.inventory_movements;
create constraint trigger shelf_settle_lines after insert or update or delete on hq.order_lines deferrable initially deferred for each row execute function hq.shelf_settle_trg();
create constraint trigger shelf_settle_orders after update or delete on hq.orders deferrable initially deferred for each row execute function hq.shelf_settle_trg();
create constraint trigger shelf_settle_moves after insert on hq.inventory_movements deferrable initially deferred for each row execute function hq.shelf_settle_trg();

-- today's hand-out becomes the stored one: no line changes what it shows at the switch
select hq.shelf_settle();
