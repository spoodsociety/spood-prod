-- "+ Add Color" at the bottom of the color dropdowns (Frankie, Dec 10 2026): "on item color selection in order
-- edit and anywhere else i need the ability to add a color."
-- hq.add_color(name): adds a color to the catalog and hands back {id, name, existed}. A name the catalog already
-- knows (by name or other spelling) hands back that color; a retired one is brought back. Applied as `add_color`.
create or replace function hq.add_color(p_name text, p_by text default null)
 returns jsonb
 language plpgsql
 security definer
 set search_path to 'pg_catalog', 'hq', 'pg_temp'
as $function$
declare
  v_name text := regexp_replace(trim(coalesce(p_name, '')), '\s+', ' ', 'g');
  v_key text := hq.name_key(regexp_replace(v_name, '\(matte\)', ' Matte', 'gi'));
  c hq.colors;
begin
  if v_name = '' or v_key is null then raise exception 'Give the color a name'; end if;
  if length(v_name) > 40 then raise exception 'A color name is up to 40 letters'; end if;
  select * into c from hq.colors x
   where hq.name_key(x.name) = v_key or x.id = v_key or v_key = any (array(select hq.name_key(a) from unnest(x.aliases) a))
   order by (hq.name_key(x.name) = v_key) desc limit 1;
  if found then
    if c.archived then
      update hq.colors set archived = false where id = c.id;
      insert into hq.app_log (op_id, kind, data, by_user)
      values ('color-' || replace(gen_random_uuid()::text, '-', ''), 'color_added', jsonb_build_object('id', c.id, 'name', c.name, 'brought_back', true), p_by);
    end if;
    return jsonb_build_object('id', c.id, 'name', c.name, 'existed', true);
  end if;
  insert into hq.colors (id, name) values (v_key, v_name);
  insert into hq.app_log (op_id, kind, data, by_user)
  values ('color-' || replace(gen_random_uuid()::text, '-', ''), 'color_added', jsonb_build_object('id', v_key, 'name', v_name), p_by);
  return jsonb_build_object('id', v_key, 'name', v_name, 'existed', false);
end $function$;

revoke all on function hq.add_color(text, text) from public, anon;
grant execute on function hq.add_color(text, text) to authenticated;
