-- Dec 3, 2026 (night). Done means a piece is in this order's bin, attributed to it (Frankie, Dec 3).
-- Before: a stock piece that was printed and waiting for review was counted as "printed" for the soonest open line
-- that needed that item, so the line read Done with no piece of its own. On Finalize the piece went to the shelf, the
-- line fell back to automatic, and the shelf allocation could hand that piece to a sooner order: a Done line turned
-- back to Needs printing. Now a stock piece only ever makes a waiting line read Printing. After Finalize it is on the
-- shelf and the line that gets it shows the tick box.
do $do$
declare v_def text; v_old text; v_new text;
begin
  select pg_get_functiondef(p.oid) into v_def from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'plan_apply';
  v_old := 'insert into _want (uid, printed) values (r.uid, 1) on conflict (uid) do update set printed = _want.printed + 1;';
  v_new := 'insert into _want (uid, printing) values (r.uid, 1) on conflict (uid) do update set printing = _want.printing + 1; -- a stock piece in review is not in this order''s bin: Printing, never Done (Dec 3)';
  if position(v_new in v_def) > 0 then raise notice 'plan_apply already changed'; return; end if;
  if position(v_old in v_def) = 0 then raise exception 'plan_apply: the expected text was not found; nothing changed'; end if;
  execute replace(v_def, v_old, v_new);
end $do$;
