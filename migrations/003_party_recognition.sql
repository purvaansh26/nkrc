-- 003_party_recognition.sql : each party's ECI recognition status in Punjab, for the 2024 election.
-- Source: ECI Notifications No. 56/25/2024/PPS-II (NP) and (SP), dated 23 March 2024
-- (the lists in force for the 2024 Lok Sabha election).
-- All or nothing: if any check fails, nothing is saved.
begin;

alter table parties add column recognition_punjab text
  check (recognition_punjab in ('national', 'state', 'other', 'independent'));
alter table parties add column recognition_source text;

-- National parties (6 in the NP notification; NPP had no candidate in Punjab, so it matches no row)
update parties
set recognition_punjab = 'national',
    recognition_source = 'ECI Notification No. 56/25/2024/PPS-II (NP), 23 March 2024'
where abbreviation in ('AAAP', 'BSP', 'BJP', 'CPI(M)', 'INC', 'NPP');

-- State party recognised in Punjab (the only Punjab row in the SP notification)
update parties
set recognition_punjab = 'state',
    recognition_source = 'ECI Notification No. 56/25/2024/PPS-II (SP), 23 March 2024'
where abbreviation = 'SAD';

update parties
set recognition_punjab = 'independent'
where is_independent;

-- Everyone else: registered, but neither national nor recognised in Punjab
-- (includes CPI, which is recognised in some other states but not in Punjab)
update parties
set recognition_punjab = 'other',
    recognition_source = 'Not a National Party and not a State Party in Punjab per ECI Notifications 56/25/2024/PPS-II (NP)/(SP), 23 March 2024'
where recognition_punjab is null;

do $$ begin
  if (select count(*) from parties where recognition_punjab = 'national') <> 5 then
    raise exception 'expected 5 national parties with Punjab candidates (AAAP, BSP, BJP, CPI(M), INC)'; end if;
  if (select count(*) from parties where recognition_punjab = 'state') <> 1 then
    raise exception 'expected 1 state party (SAD)'; end if;
  if exists (select 1 from parties where recognition_punjab is null) then
    raise exception 'party without recognition'; end if;
end $$;

alter table parties alter column recognition_punjab set not null;

commit;