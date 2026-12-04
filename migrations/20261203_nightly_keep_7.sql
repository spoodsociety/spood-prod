-- Nightly copy inside the database: keep the newest 7 instead of 14 (Frankie, Dec 3, 2026: "remove aged backups after 7 days").
-- Why: each copy carries all of hq.app_ops (every plan save), so 14 of them were most of the database (104 of 161 MB on Dec 3)
-- on a 500 MB plan. The off-site copy (spood-hq db-backup.yml, kept 30 days) still holds the older days.
-- Applied to the test copy (function only), then live (function, then the one-time removal below).

-- 1. hq_nightly.take(): default keep 14 -> 7. Exact-text swap; stops if the text is not what is expected.
do $m$
declare v text; n text;
begin
  select pg_get_functiondef(p.oid) into v
  from pg_proc p join pg_namespace s on s.oid = p.pronamespace
  where s.nspname = 'hq_nightly' and p.proname = 'take';
  if v is null then raise exception 'hq_nightly.take not found'; end if;
  if position('p_keep integer DEFAULT 14' in v) = 0 or position('coalesce(p_keep, 14)' in v) = 0 then
    raise exception 'expected text not found in hq_nightly.take';
  end if;
  n := replace(replace(v, 'p_keep integer DEFAULT 14', 'p_keep integer DEFAULT 7'), 'coalesce(p_keep, 14)', 'coalesce(p_keep, 7)');
  execute n;
end $m$;

-- 2. Live only, once: remove the copies older than the newest 7 now (the job would do the same at its next verified run).
with gone as (
  delete from hq_nightly.snapshots
  where id in (select id from hq_nightly.snapshots order by id desc offset 7)
  returning id, taken_at
)
insert into hq.app_log (op_id, kind, data, by_user)
select 'nightly-keep7-' || gen_random_uuid(), 'backup_nightly_pruned',
       jsonb_build_object('keep', 7, 'why', 'Frankie, Dec 3: remove aged backups after 7 days',
                          'removed', coalesce(jsonb_agg(jsonb_build_object('id', id, 'taken_at', taken_at) order by id), '[]'::jsonb)),
       'claude'
from gone;
