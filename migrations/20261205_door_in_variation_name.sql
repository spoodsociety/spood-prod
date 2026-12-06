-- Dec 5, 2026. Frankie: "can you make the variations something like this. big foot wrap magentic, small. big foot wrap latch small"
-- A piece made in a size for one door of the enclosure (small-magnetic) is named by the door, then the enclosure's size:
--   Bigfoot Wrap Insert (Magnetic, Small)      was  Bigfoot Wrap Insert (Small Magnetic)
--   Bigfoot Wrap Insert (Latch, Small)         was  Bigfoot Wrap Insert (Small)
-- Only the name changes. The size stays "Small Magnetic" (code small-magnetic); no count, line match or flag moves.
-- An item with no door size keeps its name: Bigfoot Hide (Small), Bigfoot Wrap Insert (Large).

create or replace function hq.variant_name(p_product text, p_size text, p_scheme text, p_option text)
 returns text
 language sql
 stable
 set search_path to ''
as $function$
  select p.name || coalesce(' (' || nullif(concat_ws(', ',
           case when d.door is not null then initcap(replace(d.door, '-', ' ')) || ', ' || d.base   -- made for one door: the door, then the enclosure's size
                when l.yes then 'Latch, ' || s.name                                                 -- the same item is also made for another door, so this one is the latch one
                else nullif(s.name, 'Standard') end,
           case when cs.id in ('standard', 'shop-choice') then null else cs.name end,
           case when coalesce(p_option, 'standard') <> 'standard' then initcap(replace(p_option, '-', ' ')) end), '') || ')', '')
  from hq.products p
  left join hq.product_sizes s on s.product_id = p.id and s.code = p_size
  left join hq.color_schemes cs on cs.id = p_scheme
  -- the enclosure's doors other than the latch (the same link hq.fit_check reads: size code = enclosure size, a dash, the door)
  left join lateral (
    select x.option_code as door, b.name as base
    from hq.product_sizes b
    join hq.variants x on x.product_id = 'enclosure' and x.option_code <> 'standard' and not x.archived
    where b.product_id = p.id and p.id <> 'enclosure' and p_size = b.code || '-' || x.option_code
    limit 1) d on true
  left join lateral (
    select true as yes
    from hq.product_sizes m
    join hq.variants x on x.product_id = 'enclosure' and x.option_code <> 'standard' and not x.archived
    where m.product_id = p.id and p.id <> 'enclosure' and not m.archived and m.code = p_size || '-' || x.option_code
    limit 1) l on true
  where p.id = p_product
$function$;

-- Giving an item a door size, or taking it away, renames its other sizes too (Small <-> Latch, Small).
create or replace function hq.variants_rename_product()
 returns trigger
 language plpgsql
 security definer
 set search_path to ''
as $function$
begin
  update hq.variants v set inventory_name = v.inventory_name
   where v.product_id = coalesce(new.product_id, old.product_id);
  return null;
end $function$;

create or replace trigger variant_names_sizes
  after insert or delete or update of code, archived on hq.product_sizes
  for each row execute function hq.variants_rename_product();

-- Apply to what is there: every item that has a door size. Every old name is kept in app_log.
with old as (
  select v.id, v.inventory_name from hq.variants v
   where v.product_id in (select s.product_id from hq.product_sizes s
                           join hq.variants x on x.product_id = 'enclosure' and x.option_code <> 'standard'
                          where s.code like '%-' || x.option_code)),
logged as (
  insert into hq.app_log (op_id, kind, data, by_user)
  select 'door-in-name-20261205', 'label_normalized',
         jsonb_build_object('rule', 'door, then size', 'old', jsonb_object_agg(old.id, old.inventory_name)), 'lorino.frankie'
  from old having count(*) > 0
  returning 1)
update hq.variants v set inventory_name = v.inventory_name
 where v.id in (select old.id from old);
