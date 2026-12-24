-- 001_candidacies.sql : candidate-centred tables. Drops nothing.
begin;

create table parties (
  party_id       serial primary key,
  name           text not null unique,
  abbreviation   text,
  is_independent boolean not null default false
);
insert into parties (name, abbreviation, is_independent)
values ('Independent', 'IND', true);

create table people (
  person_id     serial primary key,
  full_name     text not null,
  gender        text,
  date_of_birth date,
  photo_url     text
);

create table contests (
  contest_id       serial primary key,
  constituency_id  integer not null references constituencies(constituency_id),
  lok_sabha_number integer not null,
  election_type    text not null check (election_type in ('general', 'bye')),
  poll_date        date not null,
  electors         integer check (electors >= 0),
  nota_votes       integer check (nota_votes >= 0),
  source_url       text,
  fetched_on       date,
  unique (constituency_id, election_type, poll_date)
);

create table candidacies (
  candidacy_id      serial primary key,
  contest_id        integer not null references contests(contest_id),
  person_id         integer not null references people(person_id),
  party_id          integer not null references parties(party_id),
  ballot_serial     integer check (ballot_serial > 0),
  evm_votes         integer check (evm_votes >= 0),
  postal_votes      integer check (postal_votes >= 0),
  total_votes       integer check (total_votes >= 0),
  result            text check (result in ('won', 'lost')),
  age_at_nomination integer check (age_at_nomination between 25 and 120),
  myneta_url        text,
  source_url        text,
  fetched_on        date,
  unique (contest_id, person_id),
  unique (contest_id, ballot_serial),
  check (total_votes is null or evm_votes is null or postal_votes is null
         or total_votes = evm_votes + postal_votes)
);

alter table terms      add column candidacy_id integer unique references candidacies(candidacy_id);
alter table affidavits add column candidacy_id integer unique references candidacies(candidacy_id);
alter table affidavits alter column term_id drop not null;

alter table criminal_cases drop constraint criminal_cases_status_check;
alter table criminal_cases add constraint criminal_cases_status_check
  check (status in ('pending', 'convicted', 'acquitted', 'discharged'));

alter table parties     enable row level security;
alter table people      enable row level security;
alter table contests    enable row level security;
alter table candidacies enable row level security;
create policy "public read" on parties     for select to anon using (true);
create policy "public read" on people      for select to anon using (true);
create policy "public read" on contests    for select to anon using (true);
create policy "public read" on candidacies for select to anon using (true);

create index idx_candidacies_person on candidacies(person_id);
create index idx_candidacies_party  on candidacies(party_id);

commit;