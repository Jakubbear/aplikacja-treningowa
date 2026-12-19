begin;

alter table training.performed_set
    add column reps_in_reserve smallint check (reps_in_reserve between 0 and 3),
    add column to_failure boolean;

comment on column training.performed_set.reps_in_reserve is
    'Zapas powtórzeń w tej serii: 0, 1, 2 lub 3 (3+); NULL oznacza brak oceny. Nie mapuje starej skali training.performed_item_feedback.effort 1–5, która mieszała odległość od upadku i odczucie palenia.';
comment on column training.performed_set.to_failure is
    'Czy seria była wykonana do upadku; NULL oznacza brak oceny. Stara skala 1–5 pozostaje w training.performed_item_feedback.effort i nie jest mapowana, bo łączyła dwa różne pytania: zapas do upadku i palenie mięśni.';

-- Widok rozwija ps.* w chwili tworzenia; nowe kolumny dopisuja sie na koncu.
create or replace view training.performed_set_current as
select ps.*
  from training.performed_set ps
 where not exists (
       select 1
         from training.performed_set nastepnik
        where nastepnik.supersedes = ps.id
 );

commit;
