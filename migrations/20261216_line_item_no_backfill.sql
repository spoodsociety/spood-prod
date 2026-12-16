-- Dec 16, 2026: the six open orders that hold more than one purchased item get their item numbers, so Bin View can divide them.
-- Each order's lines were entered in the sale's order; the ranges below were read against the Etsy receipt / Shopify order
-- by hand (claude/bin-view-item-divider.md). Only item_no is written: no version, mark, count or plan value changes.
-- An order whose line count or first line is no longer what was read is skipped and named in the log row.
do $fill$
declare
  m jsonb := '[
    {"id":"d25b5ac75b8348609861268478b27f3c","who":"Jesse Mentzer","n":2,"first":"Silk Cocoon Hide - Set of 3, Back Mount","r":[[1,1,1],[2,2,2]]},
    {"id":"b39a5ff168794c8f9dd888a59cecf5a0","who":"Isabela Urioste","n":3,"first":"Haunted Web Climb (Small)","r":[[1,1,1],[2,2,2],[3,3,3]]},
    {"id":"89e44b3f69db41b0b517c791d54d6422","who":"Karyn Camarillo","n":5,"first":"Ghost Hide","r":[[1,1,1],[2,2,2],[3,3,3],[4,4,4],[5,5,5]]},
    {"id":"287d4c7ae0e3418ca72b5e98bd4046ca","who":"Heather Crook","n":24,"first":"Acorn Hide","r":[[1,4,1],[5,7,2],[8,19,3],[20,24,4]]},
    {"id":"09b235c7416b41fb9c23f1a14fdfae85","who":"Lauren Kroesen","n":20,"first":"Enclosure (Large)","r":[[1,10,1],[19,19,2],[11,18,3],[20,20,4]]},
    {"id":"1472adcfb1b044148516a94f640e11be","who":"Fatima Mateos","n":6,"first":"Acorn Hide","r":[[1,4,1],[5,6,2]]}
  ]'::jsonb;
  o jsonb; r jsonb; v_n integer; v_first text; done jsonb := '[]'::jsonb; skipped jsonb := '[]'::jsonb;
begin
  for o in select value from jsonb_array_elements(m) loop
    select count(*), min(text) filter (where line_no = 1) into v_n, v_first from hq.order_lines where order_id = o->>'id';
    if v_n <> (o->>'n')::integer or v_first is distinct from o->>'first'
       or not exists (select 1 from hq.orders x where x.id = o->>'id' and x.deleted_at is null and x.status <> 'Done') then
      skipped := skipped || jsonb_build_object('order_id', o->>'id', 'customer', o->>'who', 'lines_now', v_n, 'first_now', v_first);
      continue;
    end if;
    for r in select value from jsonb_array_elements(o->'r') loop
      update hq.order_lines set item_no = (r->>2)::integer
       where order_id = o->>'id' and line_no between (r->>0)::integer and (r->>1)::integer and item_no is distinct from (r->>2)::integer;
    end loop;
    done := done || jsonb_build_object('order_id', o->>'id', 'customer', o->>'who');
  end loop;
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('item-no-backfill-' || replace(gen_random_uuid()::text, '-', ''), 'line_item_no_backfill', jsonb_build_object('done', done, 'skipped', skipped), 'lorino.frankie (by Claude)');
  raise notice 'item_no backfill: done %, skipped %', done, skipped;
end $fill$;
