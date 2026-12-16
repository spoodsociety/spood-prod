-- Dec 16, 2026 (Frankie): Bin View gets a thin divider between the pieces of each purchased item, "like how the order is grouped".
-- A line read in from a sale remembers which purchased item of that sale it came from: order_lines.item_no (1, 2, 3 ...).
-- A line typed by hand has none. group_uid keeps its meaning (the pieces of one enclosure line).
--   hq.order_json  returns item_no on every line
--   hq.save_order  stores item_no when the line carries the key, and keeps the stored one when it does not
--                  (the order form does not send it, so a form save never blanks it)
-- Each function is changed by swapping exact text, and the run stops if a text is not found exactly once.

alter table hq.order_lines add column if not exists item_no integer;
comment on column hq.order_lines.item_no is 'Which purchased item of the sale this line came from (1, 2, 3 ...). Null on a line typed by hand.';

do $mig$
declare
  d text;
  a text; b text;
begin
  -- order_json
  d := pg_get_functiondef((select p.oid from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'order_json'));
  if position('''item_no''' in d) = 0 then
    a := $t$'uid', l.uid, 'group_uid', l.group_uid,$t$;
    b := $t$'uid', l.uid, 'group_uid', l.group_uid, 'item_no', l.item_no,$t$;
    if (length(d) - length(replace(d, a, ''))) / length(a) <> 1 then raise exception 'order_json: text not found exactly once'; end if;
    execute replace(d, a, b);
  end if;

  -- save_order
  d := pg_get_functiondef((select p.oid from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'hq' and p.proname = 'save_order'));
  if position('item_no' in d) = 0 then
    -- a kept line
    a := $t$size_basis = case when l ? 'size_basis' then coalesce(nullif(l->>'size_basis', ''), 'piece') else size_basis end$t$;
    b := a || $t$,
          item_no = case when l ? 'item_no' then nullif(l->>'item_no', '')::integer else item_no end$t$;
    if (length(d) - length(replace(d, a, ''))) / length(a) <> 1 then raise exception 'save_order: kept-line text not found exactly once'; end if;
    d := replace(d, a, b);
    -- a new line: the column list, then the value
    a := $t$size_1, size_2, size_3, size_unit, size_basis)$t$;
    b := $t$size_1, size_2, size_3, size_unit, size_basis, item_no)$t$;
    if (length(d) - length(replace(d, a, ''))) / length(a) <> 1 then raise exception 'save_order: column list not found exactly once'; end if;
    d := replace(d, a, b);
    a := $t$coalesce(nullif(l->>'size_basis', ''), 'piece'))$t$;
    b := $t$coalesce(nullif(l->>'size_basis', ''), 'piece'), nullif(l->>'item_no', '')::integer)$t$;
    if (length(d) - length(replace(d, a, ''))) / length(a) <> 1 then raise exception 'save_order: value list not found exactly once'; end if;
    d := replace(d, a, b);
    execute d;
  end if;
end $mig$;
