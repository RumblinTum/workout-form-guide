-- Workout Form Guide: cross-device sync schema for Supabase.
-- Run this once in your project: Supabase dashboard -> SQL Editor -> New query -> paste -> Run.
-- It's safe to re-run: every statement is idempotent.
--
-- The app keeps localStorage as its source of truth and mirrors it here:
--   wfg_kv      : one row per localStorage key (wfg:mode, wfg:w:home, wfg:session:..., ...),
--                 last-writer-wins by the client's write time (updated_at).
--   wfg_history : the completed-workout log (wfg:history), append-only, merged by id.
-- Row Level Security means every signed-in user can only read and write their own rows.
-- This file contains no secrets and is fine to publish.

-- ---------------------------------------------------------------------------
-- 1. Tables
-- ---------------------------------------------------------------------------

create table if not exists public.wfg_kv (
  user_id    uuid        not null default auth.uid() references auth.users(id) on delete cascade,
  key        text        not null check (key like 'wfg:%' and length(key) <= 200),
  -- The exact JSON string the app keeps in localStorage (text, not jsonb, so it round-trips
  -- byte for byte). NULL together with deleted = true is a tombstone: the key was removed
  -- on some device (e.g. a finished or restarted workout) and should be removed elsewhere too.
  value      text            check (value is null or length(value) <= 200000),
  deleted    boolean     not null default false,
  -- Time of the local write on the device that made it (not the upload time), so an edit
  -- made offline earlier doesn't beat a newer edit from another device.
  updated_at timestamptz not null,
  primary key (user_id, key),
  check (deleted or value is not null)
);

create table if not exists public.wfg_history (
  user_id    uuid        not null default auth.uid() references auth.users(id) on delete cascade,
  id         text        not null check (id ~ '^[A-Za-z0-9_-]{1,64}$'),  -- client-generated id
  -- The whole history entry as the app stores it, e.g.
  -- {"id":"...","day":"A","mode":"home","date":"2026-11-29","done":18,"total":18}
  -- Kept as jsonb so fields added by future app versions aren't lost.
  entry      jsonb       not null check (jsonb_typeof(entry) = 'object'),
  created_at timestamptz not null default now(),
  primary key (user_id, id)
);

-- ---------------------------------------------------------------------------
-- 2. Last-writer-wins guard: an upload carrying an OLDER write time than the row
--    already stored is silently ignored (the row is left as it is), so a slow or
--    stale device can never clobber a newer value.
-- ---------------------------------------------------------------------------

create or replace function public.wfg_kv_keep_newest()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.updated_at < old.updated_at then
    return null;  -- skip this update, keep the newer row
  end if;
  return new;
end;
$$;

drop trigger if exists wfg_kv_keep_newest on public.wfg_kv;
create trigger wfg_kv_keep_newest
  before update on public.wfg_kv
  for each row execute function public.wfg_kv_keep_newest();

-- ---------------------------------------------------------------------------
-- 3. Row Level Security: each user sees and writes only rows where user_id = their id.
-- ---------------------------------------------------------------------------

alter table public.wfg_kv      enable row level security;
alter table public.wfg_history enable row level security;

drop policy if exists "kv: owner read"   on public.wfg_kv;
drop policy if exists "kv: owner insert" on public.wfg_kv;
drop policy if exists "kv: owner update" on public.wfg_kv;
drop policy if exists "kv: owner delete" on public.wfg_kv;
create policy "kv: owner read"   on public.wfg_kv for select to authenticated using ((select auth.uid()) = user_id);
create policy "kv: owner insert" on public.wfg_kv for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "kv: owner update" on public.wfg_kv for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
-- The app never deletes rows (removals are tombstones), but letting a user delete their
-- own rows keeps "wipe my synced data" possible later. Remove this policy if you'd rather not.
create policy "kv: owner delete" on public.wfg_kv for delete to authenticated using ((select auth.uid()) = user_id);

drop policy if exists "history: owner read"   on public.wfg_history;
drop policy if exists "history: owner insert" on public.wfg_history;
create policy "history: owner read"   on public.wfg_history for select to authenticated using ((select auth.uid()) = user_id);
create policy "history: owner insert" on public.wfg_history for insert to authenticated with check ((select auth.uid()) = user_id);
-- Deliberately NO update or delete policy on wfg_history: it is append-only, enforced by the
-- database. (The app uploads with INSERT ... ON CONFLICT DO NOTHING, which needs only insert.)

-- Belt and braces: the anonymous (signed-out) role gets no table access at all.
revoke all on public.wfg_kv      from anon;
revoke all on public.wfg_history from anon;
grant select, insert, update, delete on public.wfg_kv      to authenticated;
grant select, insert                 on public.wfg_history to authenticated;

-- ---------------------------------------------------------------------------
-- 4. Verification (run after the above; read the results)
-- ---------------------------------------------------------------------------

-- a) RLS must be ON for both tables: expect two rows, rowsecurity = true.
select tablename, rowsecurity
from pg_tables
where schemaname = 'public' and tablename in ('wfg_kv', 'wfg_history');

-- b) Expect exactly 6 policies: kv read/insert/update/delete, history read/insert.
select tablename, policyname, cmd, roles
from pg_policies
where schemaname = 'public' and tablename in ('wfg_kv', 'wfg_history')
order by tablename, policyname;

-- c) Signed-out visitors see nothing. Run these three lines together; expect an error
--    ("permission denied for table wfg_kv"), which is the correct result. Then the
--    `reset role` puts you back to normal.
-- set role anon;
-- select count(*) from public.wfg_kv;
-- reset role;

-- d) A signed-in user can't see someone else's rows, even with a forged filter.
--    Replace the uuid with any random uuid (or another user's id from Authentication -> Users):
--    expect count = 0 rows from other users.
-- begin;
-- set local role authenticated;
-- set local request.jwt.claims = '{"sub":"00000000-0000-0000-0000-000000000001","role":"authenticated"}';
-- select count(*) from public.wfg_kv where user_id <> '00000000-0000-0000-0000-000000000001';
-- rollback;
