-- Dec 16, 2026 (Frankie): "we do not need to save the address or email"; "remove stree address, city, zip, and emails".
-- The Etsy raw copy keeps the buyer's name and state only. New pulls drop the same fields before they are stored.
-- Applied to live Dec 16 (migration etsy_receipts_no_address_or_email). The raw copy exists on live only.
create or replace function hq.etsy_receipts_put(p jsonb)
 returns integer
 language sql
 security definer
 set search_path to ''
as $function$
  with ins as (
    insert into hq_private.etsy_receipts as r (receipt_id, created_at, data, fetched_at)
    select (x->>'receipt_id')::bigint, to_timestamp((x->>'created_timestamp')::bigint),
           x - array['first_line','second_line','city','zip','formatted_address','buyer_email','payment_email'], now()
    from jsonb_array_elements(p) x
    on conflict (receipt_id) do update set data = excluded.data, created_at = excluded.created_at, fetched_at = now()
    returning 1)
  select count(*)::int from ins;
$function$;

update hq_private.etsy_receipts
   set data = data - array['first_line','second_line','city','zip','formatted_address','buyer_email','payment_email']
 where data ?| array['first_line','second_line','city','zip','formatted_address','buyer_email','payment_email'];
