-- Dec 14, 2026. A line set to Needs printing ('print') still asks the shelf for a piece.
-- Before: hq.shelf_alloc skipped every print line whose print_state was not ''. 'print' is saved when a person
-- presses Needs printing on a line that holds no shelf piece (a Done or Printing line set back). Nobody refused a
-- shelf piece there, so a piece that reached the shelf afterwards (the line's own Done piece, by done_is_stock)
-- sat free while the line waited for a print. 'nostock' (Change to print) is the refusal and is still skipped.
-- Apply AFTER the app release that reads alloc on 'print' lines (orders.js eff, printplan.js).
do $m$
declare v_def text; v_old text := $s$(r.print_state <> '' or hq.is_custom(r.text))$s$; v_new text := $s$(r.print_state not in ('', 'print') or hq.is_custom(r.text))$s$; n int;
begin
  select pg_get_functiondef(p.oid) into v_def from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace where ns.nspname = 'hq' and p.proname = 'shelf_alloc';
  n := (length(v_def) - length(replace(v_def, v_old, ''))) / length(v_old);
  if n <> 2 then raise exception 'shelf_alloc: expected the condition in 2 places, found %', n; end if;
  execute replace(v_def, v_old, v_new);
end $m$;
