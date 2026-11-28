-- B3 CTM, sprint 8: portfolios (délégations and designations of elected members) and the Presidents' orders.
-- Additive only: nothing used by `main` changes (the widened check accepts every existing row).
-- Public read, no write for anon/authenticated (loaded with the secret key by scripts/core/load_supabase.py --domain ctm).

-- Délégations and designations read by hand from the Presidents' orders (data/ctm/portfolios.yaml; B3-MAPPING.md §K).
-- person_id + seat_id rather than mandates.id: the build cannot know the identity column; check R11 matches them.
create table public.ctm_portfolios (
  id               text primary key,                                     -- '<order number>:<person_id>'
  person_id        text not null references public.persons(id),
  seat_id          text not null references public.seats(id),
  kind             text not null check (kind in ('delegation_fonction', 'interim', 'presidence_seance', 'designation')),
  label_fr         text not null,                                        -- the order's own words
  competence_tags  text[] not null default '{}',                         -- M57 function codes '0'-'8'
  start_date       date not null,                                        -- date signed
  end_date         date,                                                 -- as stated in the order; null = open
  act_number       text not null,                                        -- '25-PCE-325', '2025-PAM-05'
  source_url       text not null,                                        -- the CTM's download page
  source_id        text not null references public.sources(id),          -- archived PDF
  checked          boolean not null default false,                       -- PDF opened by JM
  check (end_date is null or end_date >= start_date),
  check (competence_tags <@ array['0','1','2','3','4','5','6','7','8'])
);
create index on public.ctm_portfolios (person_id);

alter table public.ctm_portfolios enable row level security;
create policy "public read" on public.ctm_portfolios for select to anon, authenticated using (true);
revoke insert, update, delete, truncate on public.ctm_portfolios from anon, authenticated;

-- The Presidents' orders join the acts index (body president_ce: Président du Conseil exécutif, 'YY-PCE-N';
-- president_assemblee: Président de l'Assemblée, 'YYYY-PAM-NN').
alter table public.ctm_acts drop constraint ctm_acts_body_check;
alter table public.ctm_acts add constraint ctm_acts_body_check
  check (body in ('assemblee', 'conseil_executif', 'president_ce', 'president_assemblee'));
