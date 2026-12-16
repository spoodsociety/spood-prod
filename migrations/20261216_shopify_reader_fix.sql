-- Dec 16, 2026: the Shopify reader, corrected after the intake test run (claude/intake-test-run-dec16.md). Frankie: "ok".
--   options: only keys starting _tpo_ are dropped; the site's own options (_Enclosure Size, _Floor Type, _Select Add-On ...)
--            are kept, with the leading underscore removed
--   ship-by: order date plus 7 days (Central)
--   an order whose source is tiktok is skipped (TikTok Shop orders are entered by hand)
--   the buyer's name comes from the shipping name first (Shopify masks the customer name on some orders)
--   kept: the buyer's name and state, and the raw order without street address, city, zip, email or phone
--         (Frankie: "we do not need to save the address or email"; "i think we should still probably store the whole raw order")

create or replace function hq.strip_contact(j jsonb)
 returns jsonb language plpgsql immutable set search_path to ''
as $f$
begin
  if jsonb_typeof(j) = 'object' then
    return coalesce((select jsonb_object_agg(e.key, hq.strip_contact(e.value)) from jsonb_each(j) e
                     where e.key !~* '(email|phone|^address_?[12]$|^city$|^zip$|^latitude$|^longitude$|^formatted|^browser_?ip$|^client_?details$)'), '{}'::jsonb);
  elsif jsonb_typeof(j) = 'array' then
    return coalesce((select jsonb_agg(hq.strip_contact(a.v) order by a.o) from jsonb_array_elements(j) with ordinality a(v, o)), '[]'::jsonb);
  end if;
  return j;
end $f$;

create or replace function hq.ingest_shopify_order(p jsonb, p_by text default 'feed'::text)
 returns jsonb
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare
  v_num text := nullif(regexp_replace(coalesce(p ->> 'name', ''), '^#', ''), '');
  v_known boolean;
  v_items jsonb;
  v_buyer text := coalesce(nullif(btrim(p #>> '{shippingAddress,name}'), ''), nullif(btrim(p #>> '{customer,displayName}'), ''));
  v_date date := ((p ->> 'createdAt')::timestamptz at time zone 'America/Chicago')::date;
  v_problems jsonb := '[]'::jsonb;
  v jsonb;
  r jsonb;
begin
  if v_num is null then raise exception 'ingest_shopify_order: the order has no name'; end if;
  select exists (select 1 from hq.source_orders where platform = 'Shopify' and number = v_num) into v_known;
  -- only sales that still need work are wanted: a cancelled or already shipped order that was never read in is left out
  if not v_known and (p ->> 'cancelledAt') is not null then return jsonb_build_object('ok', true, 'number', v_num, 'skipped', 'cancelled'); end if;
  if not v_known and (p ->> 'displayFulfillmentStatus') = 'FULFILLED' then return jsonb_build_object('ok', true, 'number', v_num, 'skipped', 'already shipped'); end if;
  -- TikTok Shop orders also land in Shopify; they are entered by hand
  if not v_known and lower(coalesce(p ->> 'sourceName', '')) = 'tiktok' then return jsonb_build_object('ok', true, 'number', v_num, 'skipped', 'tiktok'); end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'title', li ->> 'title',
           'qty', coalesce((li ->> 'currentQuantity')::integer, (li ->> 'quantity')::integer),
           'variations',
             (case when coalesce(li ->> 'variantTitle', '') in ('', 'Default Title') then '[]'::jsonb
                   else jsonb_build_array(jsonb_build_array('Variant', li ->> 'variantTitle')) end)
             || coalesce((select jsonb_agg(jsonb_build_array(regexp_replace(a ->> 'key', '^_', ''), a ->> 'value')) from jsonb_array_elements(coalesce(li -> 'customAttributes', '[]'::jsonb)) a
                          where coalesce(a ->> 'key', '') !~ '^_tpo_'), '[]'::jsonb)
         ) order by ord), '[]'::jsonb)
    into v_items
  from jsonb_array_elements(coalesce(p #> '{lineItems,nodes}', '[]'::jsonb)) with ordinality as t(li, ord)
  where coalesce((li ->> 'currentQuantity')::integer, (li ->> 'quantity')::integer, 0) > 0;

  if jsonb_array_length(v_items) = 0 then v_problems := v_problems || to_jsonb('no items found'::text); end if;
  if v_buyer is null then v_problems := v_problems || to_jsonb('no buyer name'::text); end if;
  if (p ->> 'cancelledAt') is not null then v_problems := v_problems || to_jsonb('cancelled on Shopify'::text); end if;

  -- the raw order is kept, without street address, city, zip, email or phone
  v := jsonb_build_object(
    'platform', 'Shopify', 'number', v_num, 'buyer', v_buyer, 'state', p #>> '{shippingAddress,provinceCode}',
    'order_date', v_date, 'ship_by', v_date + 7,
    'total', p #>> '{currentTotalPriceSet,shopMoney,amount}', 'note', p ->> 'note', 'items', v_items, 'raw', hq.strip_contact(p)::text, 'message_id', p ->> 'id');
  r := hq.ingest_source(v, p_by);
  update hq.source_orders set shipping = coalesce(nullif(btrim(p #>> '{shippingLine,title}'), ''), shipping), problems = v_problems where id = (r ->> 'source_id')::bigint;
  if (r ->> 'new')::boolean or jsonb_array_length(v_problems) > 0 then
    insert into hq.app_log (op_id, kind, data, by_user)
    values ('ingest-shopify-' || v_num || '-' || extract(epoch from clock_timestamp())::bigint, 'source_ingested',
            r || jsonb_build_object('platform', 'Shopify', 'number', v_num, 'items', jsonb_array_length(v_items), 'problems', v_problems), p_by);
  end if;
  return r || jsonb_build_object('ok', true, 'platform', 'Shopify', 'number', v_num, 'buyer', v_buyer, 'items', jsonb_array_length(v_items), 'problems', v_problems);
end
$function$;

-- the helper is only for the readers
revoke execute on function hq.strip_contact(jsonb) from public;
