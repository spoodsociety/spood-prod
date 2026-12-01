-- A line a person set to Needs printing stays Needs printing while a stock piece of the same item prints.
--
-- What broke (Dec 1, 2026): an open order's Yeti Snow Floor Wrap (Small) showed Printing because Batch 406 was printing
-- two stock pieces of that item. Needs printing was pressed six times in Bin View (17:55 to 18:33 UTC, two people).
-- Each save worked (print_state 'print', off_plan 0: the line had no piece of its own in a batch), then the statement
-- trigger ran hq.plan_apply, which handed a printing stock piece to the line again and put it back to Printing, with
-- no message.
--
-- Root cause: plan_apply gave stock pieces to lines in '', 'print' and 'nostock'. '' is the automatic state. 'print'
-- and 'nostock' are a person saying "print this one"; the shelf already leaves those lines alone (hq.shelf_alloc), the
-- plan did not.
--
-- Now: a printing or printed stock piece covers only a line in the automatic state, or one the plan itself set. A line
-- a person set to Needs printing waits for its own print. "Reset (shelf if in stock)" puts a line back to automatic,
-- where a stock piece covers it again. A piece queued for the line itself (pieceId) still turns it to Printing.
-- Only the one condition marked below changed.
create or replace function hq.plan_apply(p_plan jsonb, p_by text default null)
 returns integer language plpgsql security definer set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare b jsonb; it jsonb; d text; v_uid uuid; v_state text; r record; n integer := 0; v_cur text; v_src text; v_want text;
        v_pc integer; v_pd integer; v_inv text; v_need integer; k integer;
begin
  perform set_config('hq.applying', '1', true);
  create temp table if not exists _want (uid uuid primary key, printing integer default 0, printed integer default 0) on commit drop;
  create temp table if not exists _stock (inv text primary key, printing integer default 0, printed integer default 0) on commit drop;
  create temp table if not exists _inbatch (uid uuid primary key) on commit drop;
  delete from _want where true; delete from _stock where true; delete from _inbatch where true;  -- pg_safeupdate (API roles) refuses a DELETE without WHERE

  for b in select x from jsonb_path_query(coalesce(p_plan, '{}'::jsonb), '$.lanes.*[*]') x loop
    v_state := b->>'state';
    for it in select value from jsonb_array_elements(coalesce(b->'items', '[]'::jsonb)) loop
      if nullif(it->>'pieceId', '') is not null then
        -- a piece for an order line: printing while its batch prints, printed once the batch is in review / done and it goes to that order
        begin v_uid := split_part(it->>'pieceId', '#', 1)::uuid; exception when others then continue; end;
        insert into _inbatch values (v_uid) on conflict do nothing;
        if v_state = 'printing' then
          insert into _want (uid, printing) values (v_uid, 1) on conflict (uid) do update set printing = _want.printing + 1;
        elsif v_state = 'review' then
          d := coalesce(it->>'dest', 'piece:' || (it->>'pieceId'));
          if d like 'piece:%' then
            begin v_uid := split_part(substr(d, 7), '#', 1)::uuid; exception when others then continue; end;
            insert into _inbatch values (v_uid) on conflict do nothing;
            insert into _want (uid, printed) values (v_uid, 1) on conflict (uid) do update set printed = _want.printed + 1;
          end if;
        elsif v_state = 'done' and it->'outcome'->>'to' = 'piece' then
          begin v_uid := split_part(it->'outcome'->>'pieceId', '#', 1)::uuid; exception when others then continue; end;
          insert into _inbatch values (v_uid) on conflict do nothing;
          insert into _want (uid, printed) values (v_uid, 1) on conflict (uid) do update set printed = _want.printed + 1;
        end if;
      else
        -- a stock piece: while it prints (or sits printed, awaiting finalize) it counts for the open lines that still need that item
        v_inv := lower(replace(coalesce(it->'spec'->>'inv', ''), '-', ''));
        if v_inv = '' then continue; end if;
        if v_state = 'printing' then
          insert into _stock (inv, printing) values (v_inv, 1) on conflict (inv) do update set printing = _stock.printing + 1;
        elsif v_state = 'review' and coalesce(it->>'dest', 'stock') = 'stock' then
          insert into _stock (inv, printed) values (v_inv, 1) on conflict (inv) do update set printed = _stock.printed + 1;
        end if;
      end if;
    end loop;
  end loop;

  -- stock pieces -> lines needing that item, soonest ship date first, skipping pieces the shelf already covers
  if exists (select 1 from _stock) then
    for r in
      select a.uid, a.alloc, l.qty, l.print_state, l.print_src, a.notion_id
      from hq.shelf_alloc() a join hq.order_lines l on l.uid = a.uid
      join _stock s on s.inv = a.notion_id
      where a.kind = 'print' and not l.packed and not exists (select 1 from _inbatch i where i.uid = a.uid)
        and (l.print_state = '' or l.print_src = 'plan')   -- Dec 1: not 'print' or 'nostock', a person asked for a print
      order by a.seq   -- ship order: soonest first, express first on a tie, then first listed
    loop
      v_need := r.qty - r.alloc;
      for k in 1..greatest(v_need, 0) loop
        select printing, printed into v_pc, v_pd from _stock where inv = r.notion_id;
        if coalesce(v_pd, 0) > 0 then
          update _stock set printed = printed - 1 where inv = r.notion_id;
          insert into _want (uid, printed) values (r.uid, 1) on conflict (uid) do update set printed = _want.printed + 1;
        elsif coalesce(v_pc, 0) > 0 then
          update _stock set printing = printing - 1 where inv = r.notion_id;
          insert into _want (uid, printing) values (r.uid, 1) on conflict (uid) do update set printing = _want.printing + 1;
        else exit; end if;
      end loop;
    end loop;
  end if;

  -- apply: never downgrade a state a person set in Bin View; a state the plan set follows the plan; no plan -> automatic
  for r in
    select l.uid, l.qty, l.print_state, l.print_src, w.printing, w.printed
    from hq.orders o join hq.order_lines l on l.order_id = o.id left join _want w on w.uid = l.uid
    where o.status <> 'Done' and o.deleted_at is null and not l.packed
      and (w.uid is not null or (l.print_src = 'plan' and l.print_state in ('printing', 'printed')))
  loop
    v_want := case when coalesce(r.printed, 0) >= r.qty then 'printed' when coalesce(r.printed, 0) + coalesce(r.printing, 0) > 0 then 'printing' end;
    v_cur := r.print_state; v_src := r.print_src;
    if v_want is not null then
      if v_cur <> v_want and ((case v_cur when 'printing' then 1 when 'printed' then 2 else 0 end) < (case v_want when 'printing' then 1 else 2 end) or v_src = 'plan') then
        update hq.order_lines set print_state = v_want, print_src = 'plan', print_at = now(), state_by = p_by where uid = r.uid; n := n + 1;
      end if;
    elsif v_src = 'plan' and v_cur in ('printing', 'printed') then
      update hq.order_lines set print_state = '', print_src = null, print_at = now(), state_by = p_by where uid = r.uid; n := n + 1;
    end if;
  end loop;
  perform set_config('hq.applying', '0', true);
  return n;
end $function$;
