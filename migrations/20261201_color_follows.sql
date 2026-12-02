-- Dec 1, 2026. A piece whose color follows another piece on the same order.
-- Frankie: "i need to be able to add a color to the yeti background and the yeti wrap. in general, the color will match the yeti color"
-- products.color_follows names the piece whose color this one takes by default (the order form fills it in; a person can change it).
-- Yeti Background Insert and Yeti Snow Floor Wrap follow the Yeti Hide. No item, variation, line or count is changed.
-- A line with no color is still the plain item (hq.pick_variant), so nothing saved before this changes.
alter table hq.products add column if not exists color_follows text references hq.products(id);
comment on column hq.products.color_follows is 'Product id whose color this piece takes by default on an order (order form: fillColorDefaults). Also makes the form show a color box for this piece.';

do $$
declare d text; old text := $o$'color_by_collection', p.color_by_collection,$o$; n int;
  pold text := E'    v_scheme := pr.default_color_scheme_id;\n';
  padd text := E'    -- a piece whose color follows another piece (products.color_follows): with no color it is still the plain item\n    if v_scheme is null and pr.color_follows is not null and exists (select 1 from hq.variants v where v.product_id = pr.id and v.size_code = v_size and v.option_code = v_opt and v.color_scheme_id = ''standard'' and not v.archived) then\n      v_scheme := ''standard'';\n    end if;\n';
begin
  if not exists (select 1 from hq.products where id = 'yeti-yeti-hide' and not archived) then raise exception 'Yeti Hide not found'; end if;
  update hq.products set color_follows = 'yeti-yeti-hide', updated_at = now()
   where id in ('yeti-background-insert', 'floor-insert-yeti-snow-floor-wrap') and color_follows is distinct from 'yeti-yeti-hide';
  select count(*) into n from hq.products where id in ('yeti-background-insert', 'floor-insert-yeti-snow-floor-wrap') and color_follows = 'yeti-yeti-hide';
  if n <> 2 then raise exception 'expected 2 Yeti pieces, found %', n; end if;
  d := pg_get_functiondef('hq.catalog_options()'::regprocedure);
  if position($n$'color_follows', p.color_follows$n$ in d) = 0 then
    if position(old in d) = 0 then raise exception 'catalog_options: text not found'; end if;
    execute replace(d, old, old || $n$ 'color_follows', p.color_follows,$n$);
  end if;
  -- hq.pick_variant: an uncolored pick of such a piece stays the plain item once colored ones exist (the order form's pickState mirrors this)
  d := pg_get_functiondef('hq.pick_variant(jsonb,text)'::regprocedure);
  if position('pr.color_follows' in d) = 0 then
    if (length(d) - length(replace(d, pold, ''))) / length(pold) <> 1 then raise exception 'pick_variant: text not found once'; end if;
    execute replace(d, pold, pold || padd);
  end if;
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('color-follows-20261201', 'color_follows_set', jsonb_build_object('follows', 'yeti-yeti-hide', 'products', jsonb_build_array('yeti-background-insert', 'floor-insert-yeti-snow-floor-wrap')), 'claude')
  on conflict do nothing;
end $$;
